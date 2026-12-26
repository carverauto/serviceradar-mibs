"""Updates enterprises.json from the IANA registry of Private Enterprise Numbers.

    curl -sSf https://www.iana.org/assignments/enterprise-numbers.txt |
        python3 -m tools.update_enterprises

Only the number and the name of the organization are kept. The registry also has the name
and the e-mail address of a contact. They are never written, and an entry is left out when
its organization names the contact person or has an e-mail address or phone number in it.
"""

import json
import re
import sys
import unicodedata

from tools.library import ADDRESS, ROOT, has_contact_details, read_json

COLUMNS = ["Decimal", "| Organization", "| | Contact", "| | | Email", "| | | | "]
END = "End of Document"
MISSING = {"", "---none---"}
NO_ORGANIZATION = MISSING | {"reserved", "unassigned"}
# A contact with one of these words is a company or a department, not a person.
COMPANY_WORDS = frozenset(
    "co college communications corp corporation division gmbh hochschule inc llc ltd networks "
    "security software solutions systems tech technologies technology university".split()
)
# Old records that have the contact, or a part of the contact's name, in the organization, in a
# way that no rule below finds.
CONTACT_IN_ORGANIZATION = frozenset(
    """
    69 101 866 1073 1130 1131 1258 1492 1493 1509 1630 1810 1812 1818 1819 1971 2013 2021 2031
    2039 2072 2081 2104 2125 2135 2171 2200 2252 2262 2264 2398 2470 2545 2554 2642 2654 2659
    2753 2768 2788 2834 2862 2897 2958 3250 3302 3343 3446 3520 3733 3790 4125 4129 4143 4363
    4493 4707 4936 4972 4992 5343 5509 5576 6125 6586 6624 6667 7151 7175 7404 7589 7713 7740 7964
    7980 8119 8159 8346 8581 8727 8775 8796 8855 8903 9376 9642 9703 10084 11117 13778 13796
    14269
    """.split()
)


def parse(text):
    """Returns the organization of each number, or raises ValueError."""
    lines = text.split("\n")
    if lines[0] != "PRIVATE ENTERPRISE NUMBERS":
        raise ValueError("this is not the registry of enterprise numbers")
    try:
        start = lines.index(COLUMNS[0])
    except ValueError:
        raise ValueError("the column names are missing") from None
    if lines[start : start + len(COLUMNS)] != COLUMNS:
        raise ValueError(f"line {start + 1}: the columns are not the expected ones")
    while lines and not lines[-1].strip():
        lines.pop()
    if lines.pop() != END:
        raise ValueError(f"the text does not end with {END!r}, so it is not complete")
    while not lines[-1].strip():
        lines.pop()

    organizations = {}
    last = -1
    for at in range(start + len(COLUMNS), len(lines), 4):
        number, *fields = lines[at : at + 4]
        indents = [len(field) - len(field.lstrip(" ")) for field in fields]
        if not re.fullmatch(r"0|[1-9][0-9]{0,9}", number) or indents != [2, 4, 6]:
            raise ValueError(f"line {at + 1}: expected a number, organization, contact and e-mail")
        if int(number) <= last:
            raise ValueError(f"line {at + 1}: {number} comes after {last}")
        last = int(number)
        organization, contact, address = (clean(field) for field in fields)
        if (
            organization.lower() in NO_ORGANIZATION
            or has_contact_details(organization)
            or is_shifted(contact, address)
            or names_contact(organization.lower(), contact.lower())
            or number in CONTACT_IN_ORGANIZATION
        ):
            continue
        organizations[number] = organization
    return organizations


def is_shifted(contact, address):
    """Whether the contact is missing in its own column, so that it can be in the organization.

    Some old records have the contact after the organization and the e-mail address in the
    column of the contact. Others have an e-mail address, but no contact.
    """
    if contact in MISSING:
        return address not in MISSING
    return contact != address and bool(ADDRESS.search(contact))


def names_contact(organization, contact):
    ours, theirs = (re.findall(r"\w+", text) for text in (organization, contact))
    if COMPANY_WORDS.intersection(theirs):
        return False
    if organization == contact:
        return True
    # One word in common is often a part of the name of the company.
    if len(ours) < 2 or len(theirs) < 2:
        return False
    if contact in organization or set(theirs) <= set(ours):
        return True
    # The middle names can differ.
    return (ours[0], ours[-1]) == (theirs[0], theirs[-1])


def clean(field):
    """One line without characters that cannot be seen."""
    visible = "".join(c for c in field if unicodedata.category(c) not in ("Cc", "Cf"))
    return " ".join(visible.split())


def update(text, path):
    organizations = parse(text)
    if path.exists():
        known, new = (
            max(map(int, numbers), default=0) for numbers in (read_json(path), organizations)
        )
        if new < known:
            raise ValueError(f"the highest number is {new}, but {path.name} already has {known}")
    text = json.dumps(organizations, ensure_ascii=False, indent=0)
    path.write_text(text + "\n", encoding="utf-8")
    return len(organizations)


def main():
    try:
        count = update(sys.stdin.buffer.read().decode("utf-8"), ROOT / "enterprises.json")
    except ValueError as error:
        sys.exit(f"error: {error}")
    print(f"{count} organizations")


if __name__ == "__main__":
    main()
