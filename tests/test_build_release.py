import hashlib
import io
import os
import subprocess
import tarfile

from tests.release import GENERATED_AT, ReleaseTest
from tests.repository import TANK
from tools.library import read_json


def decompress(path):
    return subprocess.run(["zstd", "-dcq", str(path)], capture_output=True, check=True).stdout


class BuildReleaseTest(ReleaseTest):
    def test_contents_describe_every_file_and_object(self):
        output = self.build("release")
        contents = read_json(output / "contents.json")
        self.assertEqual(contents["generated_at"], GENERATED_AT)
        self.assertEqual(
            sorted(contents["files"]), ["catalog.bin", "detail.jsonl", "report.json", "sources.tar"]
        )
        for name, entry in contents["files"].items():
            with self.subTest(name):
                path = output / "objects" / entry["object"]["sha256"]
                compressed = path.read_bytes()
                self.assertEqual(hashlib.sha256(compressed).hexdigest(), path.name)
                self.assertEqual(len(compressed), entry["object"]["bytes"])
                content = decompress(path)
                self.assertEqual(hashlib.sha256(content).hexdigest(), entry["content_sha256"])
                self.assertEqual(len(content), entry["content_bytes"])
                if name != "sources.tar":
                    self.assertEqual(content, (self.compiled / name).read_bytes())
        objects = {entry["object"]["sha256"] for entry in contents["files"].values()}
        self.assertEqual({path.name for path in (output / "objects").iterdir()}, objects)

    def test_objects_state_their_size_and_have_a_checksum(self):
        output = self.build("release")
        for path in (output / "objects").iterdir():
            # Bits of the frame header, RFC 8878 section 3.1.1.1.
            descriptor = path.read_bytes()[4]
            self.assertTrue(descriptor >> 6 or descriptor & 0b100000, "no size of the content")
            self.assertTrue(descriptor & 0b100, "no checksum")

    def test_same_input_gives_the_same_bytes(self):
        first = self.build("first")
        os.utime(self.root / TANK, (1, 1))
        (self.root / TANK).chmod(0o600)
        second = self.build("second")
        self.assertEqual(
            (first / "contents.json").read_bytes(), (second / "contents.json").read_bytes()
        )

    def test_sources_hold_the_listed_files(self):
        output = self.build("release")
        entry = read_json(output / "contents.json")["files"]["sources.tar"]
        content = decompress(output / "objects" / entry["object"]["sha256"])
        with tarfile.open(fileobj=io.BytesIO(content)) as tar:
            names = tar.getnames()
            self.assertEqual(tar.extractfile(TANK).read(), (self.root / TANK).read_bytes())
        lists = ["MANIFEST.csv", "README.md", "compiler-manifest.json"]
        lists += ["enterprises.json", "packs.json", "severities.json"]
        self.assertEqual(names, sorted([*lists, *(row["path"] for row in self.rows)]))
