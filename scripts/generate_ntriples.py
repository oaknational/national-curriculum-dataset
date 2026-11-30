#!/usr/bin/env python3
"""generate_ntriples.py: the N-Triples distribution, one statement per line, sorted.

Blank nodes (the ontology's class unions) are given labels made from their content, not at
random, and the lines are sorted, so the same input always gives the same bytes and the
release's checksum can be reproduced. Sorted lines also make two releases easy to compare
with ``diff``.

Usage:
  python scripts/generate_ntriples.py <input.ttl> <output.nt>
"""

import argparse
import sys
from pathlib import Path

from rdflib import Graph

from dataset_helpers import canonical_ntriples


def main(argv: list[str] | None = None) -> int:
    """Write the N-Triples distribution of the Turtle file given on the command line.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 on success, 1 if the input is missing; wrong arguments exit with 2,
        through ``SystemExit``, as ``argparse`` does.
    """
    parser = argparse.ArgumentParser(
        description="Write the N-Triples distribution of a Turtle file: "
        "one statement per line, sorted."
    )
    parser.add_argument("source", metavar="input.ttl", type=Path, help="the Turtle file")
    parser.add_argument("output", metavar="output.nt", type=Path, help="the file to write")
    args = parser.parse_args(argv)
    source: Path = args.source
    output: Path = args.output
    if not source.exists():
        print(f"Error: {source} not found", file=sys.stderr)
        return 1
    output.write_text(canonical_ntriples(Graph().parse(source, format="turtle")), encoding="utf-8")
    print(f"    Created {output.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
