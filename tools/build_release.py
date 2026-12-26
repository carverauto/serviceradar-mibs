"""Packs the output of a compile into the files of a release.

    python3 -m tools.build_release --compiled DIRECTORY --generated-at TIME --output DIRECTORY

Writes one zstd frame for each file to objects/, named by its SHA-256, and contents.json with
the size and SHA-256 of every file and object. The same input gives the same bytes when the
version of zstd is the same.
"""

import argparse
import hashlib
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

from tools.library import ROOT, read_rows

COMPILED = ("catalog.bin", "detail.jsonl", "report.json")
SOURCES = "sources.tar"
# With the manifest of the compiler, the sources can be compiled again without this repository.
LISTS = (
    "MANIFEST.csv",
    "README.md",
    "compiler-manifest.json",
    "enterprises.json",
    "packs.json",
    "severities.json",
)


def build(root, compiled, output, generated_at):
    objects = output / "objects"
    objects.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        sources = Path(scratch) / SOURCES
        write_tar(sources, ((name, root / name) for name in source_names(root)))
        files = [*(compiled / name for name in COMPILED), sources]
        contents = {
            "generated_at": generated_at,
            "files": {file.name: describe(file, objects) for file in files},
        }
    (output / "contents.json").write_text(json.dumps(contents, indent=1) + "\n", encoding="utf-8")


def source_names(root):
    return sorted([*LISTS, *(row["path"] for row in read_rows(root))])


def write_tar(path, members):
    """Writes a tar of (name, file) pairs that has no time, owner or mode of this machine."""
    with tarfile.open(path, "w", format=tarfile.USTAR_FORMAT) as tar:
        for name, file in members:
            member = tarfile.TarInfo(name)
            member.size = file.stat().st_size
            with open(file, "rb") as content:
                tar.addfile(member, content)


def describe(file, objects):
    """Compresses a file into objects and returns its entry in the index."""
    compressed = objects / file.name
    # The frame holds the size and a checksum of the content. Its window is at most 128 MiB.
    options = ["-q", "-19", "--long=27", "-T0", "--check"]
    subprocess.run(["zstd", *options, str(file), "-o", str(compressed)], check=True)
    digest, size = measure(compressed)
    compressed.rename(objects / digest)
    content_digest, content_size = measure(file)
    return {
        "content_sha256": content_digest,
        "content_bytes": content_size,
        "object": {"sha256": digest, "bytes": size},
    }


def measure(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest(), path.stat().st_size


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compiled", type=Path, required=True)
    parser.add_argument("--generated-at", required=True, help="for example 2026-01-31T12:00:00Z")
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    build(ROOT, arguments.compiled, arguments.output, arguments.generated_at)


if __name__ == "__main__":
    main()
