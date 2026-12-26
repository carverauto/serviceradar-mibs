import base64
import json
import tarfile

from tests.release import GENERATED_AT, ReleaseTest, openssl
from tools.library import read_json
from tools.sign_index import ED25519_PREFIX, public_key, sign

SIGNED_AT = "2026-02-01T12:00:00Z"


def decode(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class SignIndexTest(ReleaseTest):
    def setUp(self):
        super().setUp()
        self.release = self.build("release")
        self.private_key = openssl("genpkey", "-algorithm", "ed25519").decode()
        self.keys = {
            "active": {"key_id": "example-1", "public_key": public_key(self.private_key)},
            "recovery": {"key_id": "example-r1", "public_key": None},
        }

    def sign(self, release="v7"):
        return sign(self.release, release, self.keys, self.private_key, SIGNED_AT)

    def test_index_names_the_release_and_its_files(self):
        self.sign()
        envelope = read_json(self.release / "index.json")
        self.assertEqual(
            json.loads(decode(envelope["payload"])),
            {
                "schema": 1,
                "release": "v7",
                "sequence": 7,
                "generated_at": GENERATED_AT,
                "signed_at": SIGNED_AT,
                "files": read_json(self.release / "contents.json")["files"],
            },
        )

    def test_signature_verifies_with_the_public_key(self):
        self.sign()
        envelope = read_json(self.release / "index.json")
        [signature] = envelope["signatures"]
        self.assertEqual((signature["key_id"], signature["algorithm"]), ("example-1", "ed25519"))
        self.assertNotIn("=", envelope["payload"] + signature["signature"])
        files = {
            "payload": decode(envelope["payload"]),
            "signature": decode(signature["signature"]),
            "key": ED25519_PREFIX + decode(self.keys["active"]["public_key"]),
        }
        for name, content in files.items():
            (self.root / name).write_bytes(content)
        verified = openssl(
            *("pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER"),
            *("-inkey", str(self.root / "key"), "-in", str(self.root / "payload")),
            *("-sigfile", str(self.root / "signature")),
        )
        self.assertIn(b"Verified Successfully", verified)

    def test_recovery_key_signs_under_its_own_name(self):
        self.keys["recovery"]["public_key"] = self.keys["active"]["public_key"]
        self.keys["active"]["public_key"] = None
        self.sign()
        [signature] = read_json(self.release / "index.json")["signatures"]
        self.assertEqual(signature["key_id"], "example-r1")

    def test_bundle_holds_the_index_and_every_object(self):
        bundle = self.sign()
        self.assertEqual(bundle.name, "serviceradar-mibs-v7.tar")
        objects = sorted((self.release / "objects").iterdir())
        with tarfile.open(bundle) as tar:
            self.assertEqual(
                tar.getnames(), ["index.json", *(f"objects/{path.name}" for path in objects)]
            )
            self.assertTrue(all(member.isreg() for member in tar))
            index = tar.extractfile("index.json").read()
        self.assertEqual(index, (self.release / "index.json").read_bytes())

    def test_key_that_is_not_listed_is_refused(self):
        self.keys["active"]["public_key"] = None
        self.assert_refused("release-keys.json")

    def test_key_of_another_kind_is_refused(self):
        self.private_key = openssl("genpkey", "-algorithm", "x25519").decode()
        self.assert_refused("not an Ed25519 key")

    def test_message_does_not_have_the_key_in_it(self):
        self.private_key = "not a key: 99999"
        with self.assertRaises(ValueError) as refused:
            self.sign()
        self.assertNotIn("99999", str(refused.exception))

    def test_changed_object_is_refused(self):
        path = next((self.release / "objects").iterdir())
        path.write_bytes(path.read_bytes()[:-1] + b"?")
        self.assert_refused("contents.json")

    def test_tag_that_is_not_a_number_is_refused(self):
        for release in ("7", "v0", "v07", "v1.2", "v1\n", "v1234567890"):
            with self.subTest(release), self.assertRaisesRegex(ValueError, "not a release tag"):
                self.sign(release)

    def assert_refused(self, message):
        with self.assertRaisesRegex(ValueError, message):
            self.sign()
        self.assertFalse((self.release / "index.json").exists())
