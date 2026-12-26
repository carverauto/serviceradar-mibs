import json
import tempfile
import unittest
from pathlib import Path

from tools.update_enterprises import CONTACT_IN_ORGANIZATION, parse, update

HEAD = """PRIVATE ENTERPRISE NUMBERS

(last updated 2026-01-31)

Decimal
| Organization
| | Contact
| | | Email
| | | | 
"""


def registry(*records, end="\nEnd of Document\n"):
    lines = [
        f"{number}\n  {organization}\n    {contact}\n      {address}\n"
        for number, organization, contact, address in records
    ]
    return HEAD + "".join(lines) + end


PUMPS = (99998, "Example Pumps", "Alex Example", "alex&host01.example.com")
FANS = (99999, "Example Fans", "Sam Example", "sam&host01.example.com")


class UpdateEnterprisesTest(unittest.TestCase):
    def test_only_numbers_and_organizations_are_kept(self):
        self.assertEqual(
            parse(registry(PUMPS, FANS)), {"99998": "Example Pumps", "99999": "Example Fans"}
        )

    def test_entries_that_name_a_person_are_left_out(self):
        for organization in ("Alex Example", "alex example", "Alex Example Consulting"):
            with self.subTest(organization):
                person = (99998, organization, "Alex Example", "alex&host01.example.com")
                self.assertEqual(parse(registry(person, FANS)), {"99999": "Example Fans"})

    def test_the_words_of_a_person_can_differ(self):
        names = (
            ("Pumps di Example Alex", "Alex Example"),
            ("Alex Q. Example", "Alex Example"),
            ("Alex Example", "Alex Q. Example"),
            ("Example PumpsAlex Example", "Alex Example"),
        )
        for organization, contact in names:
            with self.subTest(organization=organization, contact=contact):
                person = (99998, organization, contact, "alex&host01.example.com")
                self.assertEqual(parse(registry(person, FANS)), {"99999": "Example Fans"})

    def test_a_company_can_be_its_own_contact(self):
        for organization, contact in (
            ("Example Pumps Corp.", "Example Pumps Corp."),
            ("Tank Example Pumps Division", "Example Pumps Division"),
        ):
            with self.subTest(organization):
                company = (99998, organization, contact, "noc&host01.example.com")
                self.assertEqual(parse(registry(company)), {"99998": organization})

    def test_records_with_shifted_columns_are_left_out(self):
        records = {
            "address as contact": ("alex&host01.example.com", "---none---"),
            "address in capitals": ("ALEX&HOST01.EXAMPLE.COM", "---none---"),
            "address with a number as host": ("alex&192.0.2.1", "---none---"),
            "two addresses": ("alex&host01.example.com", "sam&host01.example.com"),
            "no contact": ("---none---", "alex&host01.example.com"),
            "empty contact": ("", "alex&host01.example.com"),
        }
        for name, (contact, address) in records.items():
            with self.subTest(name):
                shifted = (99998, "Example Pumps, Inc.Alex Example", contact, address)
                self.assertEqual(parse(registry(shifted, FANS)), {"99999": "Example Fans"})

    def test_records_without_a_name_for_the_contact_are_kept(self):
        address = "noc&host01.example.com"
        for contact, email in ((address, address), ("---none---", "---none---")):
            with self.subTest(contact):
                company = (99998, "Example Pumps", contact, email)
                self.assertEqual(parse(registry(company)), {"99998": "Example Pumps"})

    def test_listed_numbers_are_left_out(self):
        number = min(map(int, CONTACT_IN_ORGANIZATION))
        listed = (number, "Example Pumps Alex", "Example", "alex&host01.example.com")
        self.assertEqual(parse(registry(listed, FANS)), {"99999": "Example Fans"})

    def test_entries_with_a_phone_number_are_left_out(self):
        for phone in ("+1 555 0100", "+1 (555) 555-0100"):
            with self.subTest(phone):
                entry = (99998, f"Example Pumps{phone}", "Alex Example", "---none---")
                self.assertEqual(parse(registry(entry, FANS)), {"99999": "Example Fans"})

    def test_an_ampersand_in_a_company_is_not_an_address(self):
        company = (99998, "Example Pumps GmbH&Co.KG", "Alex Example", "alex&host01.example.com")
        self.assertEqual(parse(registry(company)), {"99998": "Example Pumps GmbH&Co.KG"})

    def test_entry_whose_organization_is_the_contact_is_left_out(self):
        person = (99998, "Alex", "Alex", "alex&host01.example.com")
        self.assertEqual(parse(registry(person, FANS)), {"99999": "Example Fans"})

    def test_a_contact_of_one_word_may_be_in_the_organization(self):
        company = (99998, "Example Pumps", "Example", "noc&host01.example.com")
        self.assertEqual(parse(registry(company)), {"99998": "Example Pumps"})

    def test_entries_with_an_address_are_left_out(self):
        for address in ("noc@host01.example.com", "noc&host01.example.com", "NOC&EXAMPLE.COM"):
            with self.subTest(address):
                entry = (99998, f"Pumps {address}", "Alex Example", address)
                self.assertEqual(parse(registry(entry, FANS)), {"99999": "Example Fans"})

    def test_unused_numbers_are_left_out(self):
        for organization in ("Reserved", "Unassigned", "---none---", ""):
            with self.subTest(organization):
                entry = (99998, organization, "Alex Example", "---none---")
                self.assertEqual(parse(registry(entry, FANS)), {"99999": "Example Fans"})

    def test_invisible_characters_are_removed(self):
        entry = (99998, "Example\u200b\t Pumps ", "Alex Example", "---none---")
        self.assertEqual(parse(registry(entry)), {"99998": "Example Pumps"})

    def test_text_that_is_not_the_registry_is_refused(self):
        texts = {
            "not the registry": "<html></html>",
            "not complete": registry(PUMPS, end=""),
            "column names are missing": registry(PUMPS).replace("Decimal\n", ""),
            "columns are not": registry(PUMPS).replace("| | Contact", "| | Phone"),
            "expected a number": registry(PUMPS).replace("    Alex", "Alex"),
            "99998 comes after 99999": registry(FANS, PUMPS),
        }
        for message, text in texts.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                parse(text)

    def test_a_shorter_registry_does_not_replace_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "enterprises.json"
            update(registry(PUMPS, FANS), path)
            before = path.read_text(encoding="utf-8")
            self.assertEqual(json.loads(before)["99999"], "Example Fans")
            with self.assertRaisesRegex(ValueError, "99999"):
                update(registry(PUMPS), path)
            self.assertEqual(path.read_text(encoding="utf-8"), before)
