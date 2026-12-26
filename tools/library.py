"""The files of this repository: MANIFEST.csv, packs.json and which pack a file is in."""

import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The IANA registry writes "&" for "@". The end of "GmbH&Co.KG" is not a host name.
ADDRESS = re.compile(r"[\w.+-][@&](?!co\.kg\b)[\w-]+(\.[\w-]+)+", re.IGNORECASE)
PHONE = re.compile(r"\+\d[\d() .-]{6,}")


@dataclass(frozen=True)
class Pack:
    name: str
    kind: str
    directory: str
    enterprises: tuple


def read_rows(root):
    """The rows of MANIFEST.csv, one for each file."""
    with open(root / "MANIFEST.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_packs(root):
    """The packs in order of precedence."""
    return [
        Pack(pack["name"], pack["class"], pack["directory"], tuple(pack.get("enterprises", ())))
        for pack in read_json(root / "packs.json")["packs"]
    ]


def pack_of(packs, path):
    """The pack whose directory holds the file. The deepest directory wins."""
    holders = [pack for pack in packs if path.startswith(pack.directory + "/")]
    return max(holders, key=lambda pack: len(pack.directory), default=None)


def has_contact_details(name):
    """Whether the name of an organization has an e-mail address or a phone number in it."""
    return bool(ADDRESS.search(name) or PHONE.search(name))
