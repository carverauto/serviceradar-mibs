"""An invented release for the tests."""

import subprocess

from tests.repository import RepositoryTest
from tools.build_release import COMPILED, build

GENERATED_AT = "2026-01-31T12:00:00Z"


def openssl(*arguments, stdin=b""):
    return subprocess.run(
        ["openssl", *arguments], input=stdin, capture_output=True, check=True
    ).stdout


class ReleaseTest(RepositoryTest):
    """Can build releases of the invented repository."""

    def setUp(self):
        super().setUp()
        self.compiled = self.root / "compiled"
        self.compiled.mkdir()
        for name in COMPILED:
            (self.compiled / name).write_text(f"{name} of the example\n" * 1000, encoding="utf-8")
        self.write_json("compiler-manifest.json", {"packs": []})
        (self.root / "README.md").write_text("# Example\n", encoding="utf-8")

    def build(self, name):
        output = self.root / name
        build(self.root, self.compiled, output, GENERATED_AT)
        return output
