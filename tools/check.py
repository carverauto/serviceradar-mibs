"""Checks that the files of this repository agree with each other.

    python3 -m tools.check
    python3 -m tools.check --compiled DIRECTORY

--compiled also reads what a compile wrote, to find severities of names that are not a
notification of the catalog and files that hold another module than MANIFEST.csv says.
"""

import argparse
import hashlib
import json
import re
import stat
import sys
from collections import Counter
from pathlib import Path

from tools.library import ROOT, has_contact_details, pack_of, read_json, read_packs, read_rows

CLASSES = {"standard", "vendor"}
NOTICES = {"", "restricted"}
SEVERITIES = {"informational", "low", "medium", "high", "critical", "fatal"}


def check(root, compiled=None):
    """Returns every problem as one line that names the file."""
    rows = read_rows(root)
    packs = read_packs(root)
    enterprises = read_json(root / "enterprises.json")
    severities = read_json(root / "severities.json")
    return [
        *check_files(root, rows),
        *check_packs(root, packs, enterprises),
        *check_membership(packs, rows),
        *check_enterprises(enterprises),
        *check_severities(severities, {row["module"] for row in rows}),
        *(check_compiled(compiled, severities) if compiled else []),
    ]


def check_files(root, rows):
    found = {}
    for path in sorted((root / "mibs").rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            found[path.relative_to(root).as_posix()] = path
        elif not stat.S_ISDIR(mode):
            yield f"{path.relative_to(root)}: not a regular file"
    for name, count in Counter(row["path"] for row in rows).items():
        if count > 1:
            yield f"{name}: {count} rows in MANIFEST.csv"
    for row in rows:
        name = row["path"]
        if Path(name).name != row["module"] + ".mib":
            yield f"{name}: the file is not named after its module {row['module']!r}"
        if row["notice"] not in NOTICES:
            yield f"{name}: unknown notice {row['notice']!r}"
        if name not in found:
            yield f"{name}: in MANIFEST.csv, but there is no such file in mibs/"
        elif hashlib.sha256(found[name].read_bytes()).hexdigest() != row["sha256"]:
            yield f"{name}: the SHA-256 is not the one in MANIFEST.csv"
    for name in sorted(found.keys() - {row["path"] for row in rows}):
        yield f"{name}: not in MANIFEST.csv"


def check_packs(root, packs, enterprises):
    for what in ("name", "directory"):
        for value, count in Counter(getattr(pack, what) for pack in packs).items():
            if count > 1:
                yield f"packs.json: {count} packs have the {what} {value!r}"
    community = False
    for pack in packs:
        if pack.kind not in CLASSES:
            yield f"packs.json: pack {pack.name!r} has the unknown class {pack.kind!r}"
        if not (root / pack.directory).is_dir():
            yield f"packs.json: pack {pack.name!r} has no directory {pack.directory}"
        if pack.directory.startswith("mibs/community/"):
            community = True
        elif community:
            yield f"packs.json: pack {pack.name!r} comes after a community pack"
        for number in pack.enterprises:
            if str(number) not in enterprises:
                yield f"packs.json: {number} of pack {pack.name!r} is not in enterprises.json"


def check_membership(packs, rows):
    """A file is in the pack with the deepest directory around it, so never in two."""
    modules = {pack.name: {} for pack in packs}
    for row in rows:
        pack = pack_of(packs, row["path"])
        if pack is None:
            yield f"{row['path']}: in no pack of packs.json"
            continue
        first = modules[pack.name].setdefault(row["module"], row["path"])
        if first != row["path"]:
            yield f"{row['path']}: pack {pack.name!r} already has the module in {first}"
    for name, files in modules.items():
        if not files:
            yield f"packs.json: pack {name!r} has no files"


def check_enterprises(enterprises):
    for number, name in enterprises.items():
        if not re.fullmatch(r"0|[1-9][0-9]{0,9}", number):
            yield f"enterprises.json: {number!r} is not an enterprise number"
        if not isinstance(name, str) or not name.strip():
            yield f"enterprises.json: {number} has no name"
        elif has_contact_details(name):
            yield f"enterprises.json: the name of {number} has an e-mail address or phone number"


def check_severities(severities, modules):
    seen = set()
    for entry in severities:
        if set(entry) != {"module", "notification", "severity"}:
            yield f"severities.json: unexpected fields in {entry}"
            continue
        name = f"{entry['module']}::{entry['notification']}"
        if entry["severity"] not in SEVERITIES:
            yield f"severities.json: {name} has the unknown severity {entry['severity']!r}"
        if entry["module"] not in modules:
            yield f"severities.json: there is no module for {name}"
        if name in seen:
            yield f"severities.json: {name} is listed twice"
        seen.add(name)


def check_compiled(compiled, severities):
    unused = set()
    for finding in read_json(compiled / "report.json")["findings"]:
        if finding["kind"] == "unused_severity":
            unused.add((finding["module"], finding["name"]))
        elif finding["kind"] == "module_mismatch":
            yield f"{finding['file']}: {finding['reason']}"
    # The compiler gives a severity to an object too, and to a name that lost its OID to
    # another one.
    notifications = read_notifications(compiled / "detail.jsonl")
    for entry in severities:
        name = (entry["module"], entry["notification"])
        if name in unused or name not in notifications:
            yield f"severities.json: {'::'.join(name)} is not a notification of the catalog"


def read_notifications(path):
    """The module and name of every notification. The file is too large to read as a whole."""
    with open(path, encoding="utf-8") as file:
        entries = map(json.loads, file)
        return {
            (entry["module"], entry["name"])
            for entry in entries
            if entry["type"] == "oid" and entry["kind"] == "notification"
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compiled", type=Path, metavar="DIRECTORY")
    problems = check(ROOT, parser.parse_args().compiled)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        sys.exit(f"{len(problems)} problems")
    print("no problems")


if __name__ == "__main__":
    main()
