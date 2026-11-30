#!/usr/bin/env python3
"""generate_nquads.py: the N-Quads distribution, one statement and its graph per line, sorted.

N-Quads holds the same statements and named graphs as the TriG file, written as N-Triples with
the graph's IRI at the end of each line; the catalog's statements, in the default graph, have
none. Each line is complete on its own, so the file can be split, filtered with ``grep`` or
loaded in parts. The lines are sorted and each given once, so the same TriG file always gives
the same bytes and the release's checksum can be reproduced. The file is read back before it is
kept, and must hold exactly the TriG file's statements, graph by graph.

Usage:
  python scripts/generate_nquads.py <input.trig> <output.nq>
"""

import argparse
import sys
from pathlib import Path

from rdflib import BNode, Dataset, Graph
from rdflib.term import Node

type Graphs = dict[str, set[tuple[Node, Node, Node]]]


class NQuadsError(Exception):
    """The N-Quads file cannot be written."""


def graphs_of(dataset: Dataset) -> Graphs:
    """Each graph of the dataset that holds statements, by its name, with its statements.

    Args:
        dataset: The dataset.

    Returns:
        The statements of each graph, by the graph's name; the default graph is one of them.
    """
    return {str(g.identifier): set(g) for g in dataset.graphs() if len(g)}


def nquads_text(dataset: Dataset) -> str:
    """The dataset as N-Quads that are the same from run to run.

    Args:
        dataset: The dataset, read from the TriG file.

    Returns:
        The N-Quads text, one statement on each line, sorted.

    Raises:
        NQuadsError: A statement holds a blank node, or the text does not read back as the
            dataset.
    """
    default = dataset.default_graph.identifier
    lines: set[str] = set()
    for graph in dataset.graphs():
        if any(isinstance(node, BNode) for triple in graph for node in triple):
            raise NQuadsError(f"a blank node in the graph {graph.identifier}")
        ntriples = Graph()
        for triple in graph:
            ntriples.add(triple)
        suffix = "" if graph.identifier == default else f" {graph.identifier.n3()}"
        for line in ntriples.serialize(format="nt").splitlines():
            if line:
                lines.add(f"{line.removesuffix(' .')}{suffix} .")
    text = "\n".join(sorted(lines)) + "\n"
    found = Dataset()
    found.parse(data=text, format="nquads")
    if graphs_of(found) != graphs_of(dataset):
        raise NQuadsError("the N-Quads file does not hold the TriG file's statements")
    return text


def main(argv: list[str] | None = None) -> int:
    """Write the N-Quads distribution of the TriG file given on the command line.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 on success, 1 if the input is missing, holds a blank node, or does
        not read back; wrong arguments exit with 2, through ``SystemExit``, as ``argparse``
        does.
    """
    parser = argparse.ArgumentParser(
        description="Write the N-Quads distribution of a TriG file: one statement per line, sorted."
    )
    parser.add_argument("source", metavar="input.trig", type=Path, help="the TriG file")
    parser.add_argument("output", metavar="output.nq", type=Path, help="the file to write")
    args = parser.parse_args(argv)
    source: Path = args.source
    output: Path = args.output
    if not source.exists():
        print(f"Error: {source} not found", file=sys.stderr)
        return 1
    dataset = Dataset()
    dataset.parse(source, format="trig")
    try:
        text = nquads_text(dataset)
    except NQuadsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    output.write_text(text, encoding="utf-8")
    print(f"    Created {output.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
