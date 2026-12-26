"""Writes the input of the MIB compiler from packs.json and MANIFEST.csv.

    python3 -m tools.compiler_manifest compiler-manifest.json

The compiler reads the listed files relative to its manifest, so the file has to be in the
top directory of this repository. --reverse-files lists the files of each pack in the
opposite order. The compiler has to produce the same bytes for both.
"""

import argparse
import json
from pathlib import Path

from tools.library import ROOT, pack_of, read_packs, read_rows


def compiler_manifest(root, reverse_files=False):
    packs = read_packs(root)
    files = {pack.name: [] for pack in packs}
    for row in sorted(read_rows(root), key=lambda row: row["path"], reverse=reverse_files):
        pack = pack_of(packs, row["path"])
        if pack is None:
            raise ValueError(f"{row['path']} is in no pack")
        files[pack.name].append({"path": row["path"], "module": row["module"]})
    return {
        "packs": [
            {
                "name": pack.name,
                "class": pack.kind,
                "enterprises": list(pack.enterprises),
                "files": files[pack.name],
            }
            for pack in packs
        ],
        "severities": "severities.json",
        "enterprise_numbers": "enterprises.json",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path)
    parser.add_argument("--reverse-files", action="store_true")
    arguments = parser.parse_args()
    manifest = compiler_manifest(ROOT, arguments.reverse_files)
    arguments.output.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
