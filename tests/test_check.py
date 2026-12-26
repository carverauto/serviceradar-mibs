import json

from tests.repository import OLD_TANK, SHARED, STANDARD, TANK, RepositoryTest
from tools.check import check


class CheckTest(RepositoryTest):
    def assert_problem(self, *parts, compiled=None):
        """There is exactly one problem, and it has all parts in it."""
        self.write()
        problems = check(self.root, compiled)
        self.assertEqual(len(problems), 1, problems)
        for part in parts:
            self.assertIn(part, problems[0])

    def test_agreeing_files_have_no_problem(self):
        self.assertEqual(check(self.root), [])

    def test_changed_file(self):
        (self.root / TANK).write_text("-- changed\n", encoding="utf-8")
        self.assert_problem(TANK, "SHA-256")

    def test_file_without_a_row(self):
        self.rows = [row for row in self.rows if row["path"] != SHARED]
        self.add_file("mibs/community/archive/EXAMPLE-FAN-MIB.mib")
        self.assert_problem(SHARED, "not in MANIFEST.csv")

    def test_row_without_a_file(self):
        (self.root / STANDARD).unlink()
        self.assert_problem(STANDARD, "no such file")

    def test_row_outside_mibs(self):
        self.rows[3]["path"] = f"mibs/vendor/../{SHARED.removeprefix('mibs/')}"
        self.write()
        problems = "\n".join(check(self.root))
        self.assertIn(f"{self.rows[3]['path']}: in MANIFEST.csv, but there is no such file", problems)

    def test_two_rows_for_a_file(self):
        self.rows.append(self.rows[0])
        self.assert_problem(STANDARD, "2 rows")

    def test_link(self):
        link = self.root / "mibs/standard/LINK-MIB.mib"
        link.symlink_to(self.root / STANDARD)
        self.assert_problem("mibs/standard/LINK-MIB.mib", "not a regular file")

    def test_file_not_named_after_its_module(self):
        self.rows[0]["module"] = "OTHER-SMI"
        self.assert_problem(STANDARD, "OTHER-SMI")

    def test_unknown_notice(self):
        self.rows[1]["notice"] = "secret"
        self.assert_problem(TANK, "secret")

    def test_file_in_no_pack(self):
        self.add_file("mibs/other/EXAMPLE-FAN-MIB.mib")
        self.assert_problem("mibs/other/EXAMPLE-FAN-MIB.mib", "in no pack")

    def test_module_twice_in_a_pack(self):
        self.packs = [pack for pack in self.packs if pack["name"] != "example-old"]
        self.assert_problem(OLD_TANK, TANK, "already has the module")

    def test_pack_without_a_directory(self):
        self.packs[2]["directory"] = "mibs/vendor/gone"
        self.write()
        problems = "\n".join(check(self.root))
        self.assertIn("'example-old' has no directory mibs/vendor/gone", problems)

    def test_pack_without_files(self):
        (self.root / "mibs/vendor/empty").mkdir()
        self.packs.insert(1, {"name": "empty", "class": "vendor", "directory": "mibs/vendor/empty"})
        self.assert_problem("'empty'", "has no files")

    def test_packs_with_the_same_name(self):
        self.packs[2]["name"] = "example"
        self.write()
        self.assertIn("packs.json: 2 packs have the name 'example'", check(self.root))

    def test_packs_with_the_same_directory(self):
        self.packs[2]["directory"] = "mibs/vendor/example"
        self.write()
        problems = check(self.root)
        self.assertIn("packs.json: 2 packs have the directory 'mibs/vendor/example'", problems)

    def test_unknown_class(self):
        self.packs[1]["class"] = "operator"
        self.assert_problem("'example'", "'operator'")

    def test_pack_after_a_community_pack(self):
        self.packs.append(self.packs.pop(1))
        self.assert_problem("'example'", "after a community pack")

    def test_enterprise_number_without_a_name(self):
        self.packs[1]["enterprises"].append(99998)
        self.assert_problem("99998", "'example'")

    def test_enterprise_with_contact_details(self):
        for detail in ("noc@host01.example.com", "noc&host01.example.com", "+1 555 555 0100"):
            with self.subTest(detail):
                self.enterprises["99998"] = f"Example Fans {detail}"
                self.assert_problem("enterprises.json", "99998", "e-mail address or phone number")

    def test_enterprise_with_an_empty_name(self):
        self.enterprises["99998"] = " "
        self.assert_problem("99998", "has no name")

    def test_enterprise_number_in_another_form(self):
        self.enterprises["099998"] = "Example Fans"
        self.assert_problem("'099998'")

    def test_unknown_severity(self):
        self.severities[0]["severity"] = "warning"
        self.assert_problem("EXAMPLE-TANK-MIB::tankEmpty", "'warning'")

    def test_two_severities_for_a_notification(self):
        self.severities.append(self.severities[0])
        self.assert_problem("EXAMPLE-TANK-MIB::tankEmpty", "twice")

    def test_severity_with_another_field(self):
        self.severities[0]["reason"] = "the tank is empty"
        self.assert_problem("unexpected fields", "reason")

    def test_severity_of_an_unknown_module(self):
        self.severities[0]["module"] = "EXAMPLE-FAN-MIB"
        self.assert_problem("EXAMPLE-FAN-MIB::tankEmpty", "no module")

    def write_compiled(self, findings=(), kind="notification", name="tankEmpty"):
        self.write_json("report.json", {"findings": list(findings)})
        entries = (
            {"type": "module", "module": "EXAMPLE-TANK-MIB"},
            {"type": "oid", "module": "EXAMPLE-TANK-MIB", "name": name, "kind": kind},
        )
        lines = "".join(json.dumps(entry) + "\n" for entry in entries)
        (self.root / "detail.jsonl").write_text(lines, encoding="utf-8")

    def test_catalog_that_agrees(self):
        self.write_compiled([{"kind": "parse_error", "file": SHARED, "reason": "unexpected token"}])
        self.assertEqual(check(self.root, self.root), [])

    def test_file_with_another_module(self):
        mismatch = {"kind": "module_mismatch", "file": TANK, "reason": "another module"}
        self.write_compiled([mismatch])
        self.assert_problem(TANK, "another module", compiled=self.root)

    def test_severity_that_the_compiler_did_not_use(self):
        unused = {
            "kind": "unused_severity",
            "file": "",
            "module": "EXAMPLE-TANK-MIB",
            "name": "tankEmpty",
            "reason": "no module defines this notification",
        }
        self.write_compiled([unused])
        self.assert_problem("EXAMPLE-TANK-MIB::tankEmpty", "not a notification", compiled=self.root)

    def test_severity_of_an_object(self):
        self.write_compiled(kind="scalar")
        self.assert_problem("EXAMPLE-TANK-MIB::tankEmpty", "not a notification", compiled=self.root)

    def test_severity_of_a_name_that_is_not_in_the_catalog(self):
        self.write_compiled(name="tankIsEmpty")
        self.assert_problem("EXAMPLE-TANK-MIB::tankEmpty", "not a notification", compiled=self.root)
