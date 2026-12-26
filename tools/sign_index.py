"""Signs the index of a release and writes the bundle for installations without internet.

    MIB_SIGNING_KEY="$(cat key.pem)" python3 -m tools.sign_index --release v1 --directory DIRECTORY

DIRECTORY is the output of tools.build_release. The key is an Ed25519 private key in PEM
format. It is only passed to openssl, on its standard input. Its public key has to be in
release-keys.json.
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from tools.build_release import measure, write_tar
from tools.library import ROOT, read_json

SCHEMA = 1
RELEASE = re.compile(r"v([1-9][0-9]{0,8})")
# What comes before the 32 bytes of an Ed25519 public key in DER format.
ED25519_PREFIX = bytes.fromhex("302a300506032b6570032100")


def sign(directory, release, keys, private_key, signed_at):
    """Writes index.json and returns the path of the bundle."""
    contents = read_json(directory / "contents.json")
    objects = {}
    for name, entry in contents["files"].items():
        expected = entry["object"]
        path = directory / "objects" / expected["sha256"]
        if measure(path) != (expected["sha256"], expected["bytes"]):
            raise ValueError(f"the object of {name} is not the one in contents.json")
        objects[f"objects/{expected['sha256']}"] = path
    payload = json.dumps(
        {
            "schema": SCHEMA,
            "release": release,
            "sequence": sequence(release),
            "generated_at": contents["generated_at"],
            "signed_at": signed_at,
            "files": contents["files"],
        },
        separators=(",", ":"),
    ).encode()
    index = directory / "index.json"
    index.write_text(json.dumps(envelope(payload, keys, private_key)) + "\n", encoding="utf-8")
    bundle = directory / f"serviceradar-mibs-{release}.tar"
    write_tar(bundle, [("index.json", index), *sorted(objects.items())])
    return bundle


def sequence(release):
    match = RELEASE.fullmatch(release)
    if not match:
        raise ValueError(f"{release!r} is not a release tag. Tags are v1, v2, v3 and so on")
    return int(match[1])


def envelope(payload, keys, private_key):
    key_id = find_key(keys, public_key(private_key))
    with tempfile.NamedTemporaryFile() as file:
        file.write(payload)
        file.flush()
        signature = openssl(
            ["pkeyutl", "-sign", "-rawin", "-inkey", "/dev/stdin", "-in", file.name], private_key
        )
    return {
        "payload": encode(payload),
        "signatures": [
            {"key_id": key_id, "algorithm": "ed25519", "signature": encode(signature)}
        ],
    }


def public_key(private_key):
    der = openssl(["pkey", "-in", "/dev/stdin", "-pubout", "-outform", "DER"], private_key)
    if len(der) != 44 or not der.startswith(ED25519_PREFIX):
        raise ValueError("the signing key is not an Ed25519 key")
    return encode(der[len(ED25519_PREFIX) :])


def find_key(keys, public):
    for key in keys.values():
        if key["public_key"] == public:
            return key["key_id"]
    raise ValueError("release-keys.json does not have the public key of the signing key")


def openssl(arguments, private_key):
    result = subprocess.run(
        ["openssl", *arguments], input=private_key.encode(), capture_output=True, check=False
    )
    if result.returncode != 0:
        # The messages of openssl are left out, because they could quote the key.
        raise ValueError(f"openssl {arguments[0]} could not use the signing key")
    return result.stdout


def encode(data):
    """Base64 for URLs, without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--release", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    arguments = parser.parse_args()
    private_key = os.environ.get("MIB_SIGNING_KEY", "")
    if not private_key:
        sys.exit("error: MIB_SIGNING_KEY is not set")
    keys = read_json(ROOT / "release-keys.json")
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        print(sign(arguments.directory, arguments.release, keys, private_key, now))
    except ValueError as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
