#!/usr/bin/env python3
"""validate_shacl.py: validate the 2028 dataset against its SHACL shapes, and write the report.

Runs the shapes (ontology/national-curriculum-constraints.ttl) over the current data files with
the ontology added, without inference, as the dataset's own checks do: sh:targetClass and
sh:class follow the ontology's rdfs:subClassOf. The catalog describes the dataset rather than
the curriculum, and withdrawn files ({name}-withdrawn.ttl) hold content that is no longer
current, so neither is validated.

Writes the SHACL validation report as sorted N-Triples, its blank nodes labelled from their
content, so the same data always gives the same report; and prints a summary. Exits 1 if there
is any violation; warnings are reported and do not fail.

Usage:
  python scripts/validate_shacl.py --data data/natcurric-2028 --report report.nt
"""

import argparse
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace

from dataset_helpers import ONTOLOGY_FILE, REPO_ROOT, canonical_ntriples, current_files

SHAPES = REPO_ROOT / "ontology" / "national-curriculum-constraints.ttl"
"""The SHACL shapes the data is validated with."""
SH = Namespace("http://www.w3.org/ns/shacl#")
"""The SHACL vocabulary, for the validation report."""


def run(
    data: Path, ontology: Path = ONTOLOGY_FILE, shapes: Path = SHAPES
) -> tuple[Graph, int, int]:
    """Validate the current data files, with the ontology added, against the shapes.

    Args:
        data: The dataset directory.
        ontology: The ontology file.
        shapes: The SHACL shapes file.

    Returns:
        The report graph, and the numbers of violations and warnings.
    """
    graph = Graph().parse(ontology)
    for path in current_files(data):
        graph.parse(path)
    _, report, _ = validate(graph, shacl_graph=Graph().parse(shapes), inference="none")
    severities = [str(s) for s in report.objects(None, SH.resultSeverity)]
    return report, severities.count(str(SH.Violation)), severities.count(str(SH.Warning))


def main(argv: list[str] | None = None) -> int:
    """Validate the dataset with its SHACL shapes, and write the report.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 if there is no violation, 1 if there is one, or if the folder holds
        no current data files.
    """
    parser = argparse.ArgumentParser(description="Validate the dataset with its SHACL shapes.")
    parser.add_argument("--data", type=Path, required=True, help="the dataset directory")
    parser.add_argument("--report", type=Path, required=True, help="the report file to write")
    args = parser.parse_args(argv)
    if not args.data.is_dir():
        print(f"Error: {args.data} is not a directory", file=sys.stderr)
        return 1
    if not current_files(args.data):
        print(f"Error: {args.data} holds no current data files to validate", file=sys.stderr)
        return 1
    report, violations, warnings = run(args.data)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(canonical_ntriples(report), encoding="utf-8")
    print(f"    SHACL: {violations} violations, {warnings} warnings; report in {args.report.name}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
