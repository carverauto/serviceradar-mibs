"""An invented repository for the tests."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

STANDARD = "mibs/standard/EXAMPLE-SMI.mib"
TANK = "mibs/vendor/example/EXAMPLE-TANK-MIB.mib"
OLD_TANK = "mibs/vendor/example/old/EXAMPLE-TANK-MIB.mib"
SHARED = "mibs/community/archive/EXAMPLE-PUMP-MIB.mib"


class RepositoryTest(unittest.TestCase):
    """Has a repository in self.root in which everything agrees."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.packs = [
            {"name": "standard", "class": "standard", "directory": "mibs/standard"},
            {
                "name": "example",
                "class": "vendor",
                "directory": "mibs/vendor/example",
                "enterprises": [99999],
            },
            {
                "name": "example-old",
                "class": "vendor",
                "directory": "mibs/vendor/example/old",
                "enterprises": [99999],
            },
            {"name": "archive", "class": "vendor", "directory": "mibs/community/archive"},
        ]
        self.enterprises = {"99999": "Example Pumps"}
        self.severities = [
            {"module": "EXAMPLE-TANK-MIB", "notification": "tankEmpty", "severity": "high"}
        ]
        self.rows = []
        for path in (STANDARD, TANK, OLD_TANK, SHARED):
            self.add_file(path)
        self.write()

    def add_file(self, path):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"-- {path}\n", encoding="utf-8")
        self.rows.append(
            {
                "path": path,
                "module": file.stem,
                "source": "example",
                "upstream_path": file.name,
                "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                "notice": "",
            }
        )

    def write(self):
        self.write_json("packs.json", {"packs": self.packs})
        self.write_json("enterprises.json", self.enterprises)
        self.write_json("severities.json", self.severities)
        with open(self.root / "MANIFEST.csv", "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, list(self.rows[0]))
            writer.writeheader()
            writer.writerows(self.rows)

    def write_json(self, name, value):
        (self.root / name).write_text(json.dumps(value), encoding="utf-8")
