from tests.repository import OLD_TANK, SHARED, STANDARD, TANK, RepositoryTest
from tools.compiler_manifest import compiler_manifest


class CompilerManifestTest(RepositoryTest):
    def test_packs_keep_their_order_and_get_their_files(self):
        manifest = compiler_manifest(self.root)
        self.assertEqual(
            [(pack["name"], [file["path"] for file in pack["files"]]) for pack in manifest["packs"]],
            [
                ("standard", [STANDARD]),
                ("example", [TANK]),
                ("example-old", [OLD_TANK]),
                ("archive", [SHARED]),
            ],
        )
        self.assertEqual(
            manifest["packs"][1],
            {
                "name": "example",
                "class": "vendor",
                "enterprises": [99999],
                "files": [{"path": TANK, "module": "EXAMPLE-TANK-MIB"}],
            },
        )

    def test_reverse_files_changes_only_the_order_of_the_files(self):
        other = "mibs/vendor/example/EXAMPLE-FAN-MIB.mib"
        self.add_file(other)
        self.write()
        forward = compiler_manifest(self.root)["packs"]
        reverse = compiler_manifest(self.root, reverse_files=True)["packs"]
        self.assertEqual([file["path"] for file in forward[1]["files"]], [other, TANK])
        self.assertEqual([file["path"] for file in reverse[1]["files"]], [TANK, other])
        reverse[1]["files"].reverse()
        self.assertEqual(forward, reverse)

    def test_file_in_no_pack_is_refused(self):
        self.add_file("mibs/other/EXAMPLE-FAN-MIB.mib")
        self.write()
        with self.assertRaisesRegex(ValueError, "mibs/other/EXAMPLE-FAN-MIB.mib"):
            compiler_manifest(self.root)
