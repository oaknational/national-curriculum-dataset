#!/usr/bin/env python3
r"""generate_distribution_summary.py: the checksums, metadata and summary of a release build.

Post-build: generates checksums, distribution-info.json, and the GitHub
Actions step summary for a national-curriculum distribution directory.
distribution-info.json records the commit, the ref, the build time, the number of
triples (the lines of the N-Triples file), the formats, and the version of every tool the
build used: Python, each installed Python package and Apache Jena.

Usage:
    uv run scripts/generate_distribution_summary.py \
        --dataset natcurric-2028 \
        --commit-sha abc1234 \
        --ref refs/heads/main
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import NamedTuple

from dataset_helpers import file_prefix

TURTLE = "text/turtle"
"""The media type of a Turtle file."""


class DistFile(NamedTuple):
    """A file of the release, as the build information and the summary describe it."""

    name: str
    """The file's name."""
    label: str
    """Its format, as the summary shows it, such as ``Turtle``."""
    extension: str | None
    """The extension that identifies its format; ``None`` if the file is named in full."""
    media_type: str
    """Its media type, such as ``text/turtle``."""


def _checksum(path: Path, algorithm: str) -> str:
    """The hex digest of a file, read in chunks so a large file never fills the memory."""
    h = hashlib.new(algorithm)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


_BYTES_PER_UNIT = 1024
"""The step from one unit of size to the next: bytes, kibibytes, mebibytes and so on."""


def _human_size(size_bytes: int) -> str:
    """A size in bytes as the summary shows it: whole bytes, K, M or G, else T to one place.

    The size is rounded before its unit is chosen, so a size that rounds to 1,024 of one unit
    is shown as 1 of the next.
    """
    size = float(size_bytes)
    for unit in ("B", "K", "M", "G"):
        if round(size) < _BYTES_PER_UNIT:
            return f"{round(size)}{unit}"
        size /= _BYTES_PER_UNIT
    return f"{size:.1f}T"


def _dist_files(prefix: str) -> list[DistFile]:
    """The files of a release, in the order the build information and the summary list them."""
    files = [
        (f"{prefix}.ttl", "Turtle", ".ttl", TURTLE),
        (f"{prefix}.nt", "N-Triples", ".nt", "application/n-triples"),
        (f"{prefix}.trig", "TriG", ".trig", "application/trig"),
        (f"{prefix}.nq", "N-Quads", ".nq", "application/n-quads"),
        (f"{prefix}.jsonld", "JSON-LD (compact)", ".jsonld", "application/ld+json"),
        (f"{prefix}-context.jsonld", "JSON-LD context", None, "application/ld+json"),
        (f"{prefix}-graph-nodes.csv", "Property graph nodes (CSV)", None, "text/csv"),
        (
            f"{prefix}-graph-relationships.csv",
            "Property graph relationships (CSV)",
            None,
            "text/csv",
        ),
        (
            f"{prefix}-graph-metadata.json",
            "Property graph metadata (CSVW)",
            None,
            "application/csvm+json",
        ),
        (f"{prefix}.sqlite", "SQLite", ".sqlite", "application/vnd.sqlite3"),
        (
            "national-curriculum-schema-postgres.sql",
            "SQL Schema (PostgreSQL)",
            None,
            "application/sql",
        ),
        ("national-curriculum-schema-sqlite.sql", "SQL Schema (SQLite)", None, "application/sql"),
        ("national-curriculum-ontology.ttl", "Ontology (Turtle)", None, TURTLE),
        ("national-curriculum-constraints.ttl", "SHACL shapes (Turtle)", None, TURTLE),
        (
            f"{prefix}-validation-report.nt",
            "SHACL validation report (N-Triples)",
            None,
            "application/n-triples",
        ),
        ("change-log.json", "Change log (JSON)", None, "application/json"),
        (
            "change-log.schema.json",
            "Change log structure (JSON Schema)",
            None,
            "application/schema+json",
        ),
    ]
    return [DistFile(*file) for file in files]


def jena_version() -> str | None:
    """The version of Apache Jena whose ``riot`` is on the ``PATH``, or ``None`` if there is none.

    Returns:
        The version ``riot --version`` gives, such as ``6.1.0``, or ``None``.
    """
    riot = shutil.which("riot")
    if riot is None:
        return None
    shown = subprocess.run([riot, "--version"], capture_output=True, text=True, check=False)
    found = re.search(r"version (\S+)", shown.stdout + shown.stderr)
    return found[1] if found else None


def java_version() -> str | None:
    """The version of the Java that Apache Jena runs on, or ``None`` if there is none.

    Jena uses ``$JAVA_HOME/bin/java`` when ``JAVA_HOME`` is set, and otherwise the ``java`` on
    the ``PATH``.

    Returns:
        The version ``java -version`` gives, such as ``21.0.13``, or ``None``.
    """
    home = os.environ.get("JAVA_HOME")
    java = str(Path(home) / "bin" / "java") if home else shutil.which("java")
    if java is None or not Path(java).exists():
        return None
    shown = subprocess.run([java, "-version"], capture_output=True, text=True, check=False)
    found = re.search(r'version "([^"]+)"', shown.stdout + shown.stderr)
    return found[1] if found else None


def tool_versions() -> dict[str, object]:
    """The versions of the tools the build used.

    Returns:
        The version of Python, of each installed Python package by name, of Apache Jena and of
        the Java it runs on.
    """
    packages = {dist.metadata["Name"].lower(): dist.version for dist in metadata.distributions()}
    return {
        "python": platform.python_version(),
        "python_packages": dict(sorted(packages.items())),
        "apache_jena": jena_version(),
        "java": java_version(),
    }


def generate_checksums(dist_dir: Path, dist_files: list[DistFile]) -> None:
    """Write ``checksums-sha256.txt``: the SHA-256 of each release file there is, and print it.

    Args:
        dist_dir: The folder of the release files.
        dist_files: Each release file.
    """
    sha256_lines: list[str] = []
    for filename, *_ in dist_files:
        p = dist_dir / filename
        if p.exists():
            sha256_lines.append(f"{_checksum(p, 'sha256')}  {filename}")
    (dist_dir / "checksums-sha256.txt").write_text("\n".join(sha256_lines) + "\n", encoding="utf-8")
    print("Checksums generated:\n")
    print("\n".join(sha256_lines))


def count_triples(ntriples: Path) -> int:
    """The number of triples in the release: the lines of its N-Triples file.

    Args:
        ntriples: The release's N-Triples file, which holds one triple on each line, each once.

    Returns:
        The number of triples.
    """
    with ntriples.open(encoding="utf-8") as lines:
        return sum(1 for line in lines if line.strip())


def generate_metadata(
    dist_dir: Path,
    dist_files: list[DistFile],
    dataset: str,
    triple_count: int,
    *,
    commit_sha: str,
    ref: str,
) -> None:
    """Write ``distribution-info.json``, the build's metadata, and print it.

    It records the dataset, the build time, the commit and the ref, the number of triples, the
    format of each release file there is, and the version of every tool the build used.

    Args:
        dist_dir: The folder of the release files.
        dist_files: Each release file.
        dataset: The dataset's name, such as ``natcurric-2028``.
        triple_count: The number of triples in the release.
        commit_sha: The full SHA of the commit built.
        ref: The git ref built: a branch or a tag.
    """
    formats: list[dict[str, str]] = []
    for filename, label, ext, mime in dist_files:
        if not (dist_dir / filename).exists():
            continue
        entry: dict[str, str] = {"format": label, "mime_type": mime}
        if ext:
            entry["extension"] = ext
        else:
            entry["filename"] = filename
        formats.append(entry)

    metadata = {
        "dataset": dataset,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit_sha": commit_sha,
        "commit_short": commit_sha[:7],
        "ref": ref,
        "triple_count": triple_count,
        "formats": formats,
        "tools": tool_versions(),
    }
    out = dist_dir / "distribution-info.json"
    out.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print("\nDistribution metadata created:\n")
    print(out.read_text(encoding="utf-8"))


def generate_summary(
    dist_dir: Path,
    dist_files: list[DistFile],
    dataset: str,
    triple_count: int,
) -> None:
    """Add a table of the release files to the GitHub Actions step summary.

    Does nothing outside GitHub Actions, where ``GITHUB_STEP_SUMMARY`` is not set.

    Args:
        dist_dir: The folder of the release files.
        dist_files: Each release file.
        dataset: The dataset's name, such as ``natcurric-2028``.
        triple_count: The number of triples in the release.
    """
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        print("GITHUB_STEP_SUMMARY not set; skipping CI summary output")
        return

    rows = [
        f"| {label} | `{filename}` | {_human_size((dist_dir / filename).stat().st_size)} |"
        for filename, label, *_ in dist_files
        if (dist_dir / filename).exists()
    ]
    total = sum((dist_dir / fn).stat().st_size for fn, *_ in dist_files if (dist_dir / fn).exists())

    lines = [
        f"### Generated RDF Distribution Files - {dataset}",
        "",
        f"**Dataset:** {dataset}",
        f"**Triple Count:** {triple_count}",
        "",
        "| Format | File | Size |",
        "|--------|------|------|",
        *rows,
        "",
        f"**Total size:** {_human_size(total)}",
        "",
        "#### Additional Files",
        "- `checksums-sha256.txt` - SHA256 checksums for verification",
        "- `distribution-info.json` - Metadata and build information",
        "",
    ]
    with Path(summary_path).open("a", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    """Write the checksums, the distribution metadata and the summary of a release build.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 1 if the N-Triples file is missing.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Generate checksums, metadata and CI summary for national-curriculum distributions"
        )
    )
    parser.add_argument("--dataset", required=True, help="Dataset name (natcurric-2028)")
    parser.add_argument("--commit-sha", default="unknown", help="Full git commit SHA")
    parser.add_argument("--ref", default="unknown", help="Git ref (branch or tag)")
    args = parser.parse_args(argv)

    prefix = file_prefix(args.dataset)
    dist_dir = Path("distributions") / args.dataset
    dist_files = _dist_files(prefix)

    ntriples = dist_dir / f"{prefix}.nt"
    if not ntriples.exists():
        print(f"Error: {ntriples} not found; build the release files first", file=sys.stderr)
        return 1
    triple_count = count_triples(ntriples)
    generate_checksums(dist_dir, dist_files)
    generate_metadata(
        dist_dir, dist_files, args.dataset, triple_count, commit_sha=args.commit_sha, ref=args.ref
    )
    generate_summary(dist_dir, dist_files, args.dataset, triple_count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
