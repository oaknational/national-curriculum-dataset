#!/usr/bin/env python3
"""check_release_files.py: check that the release files of the 2028 dataset agree with each other.

Run after scripts/build_static_data.sh, on the folder it writes. It checks that:

- N-Triples and JSON-LD hold the same triples as Turtle, and TriG the same but the ontology's,
  which it leaves out (the JSON-LD is read with its own context, never one fetched from the
  web); N-Quads holds the same statements as TriG, in the same graphs;
- each SQLite table named after a class of the ontology has one row for each current entity of
  that class (the database leaves withdrawn entities out), and so does each value of a table's
  ``type`` column named after a subclass, such as ``word_list``; and each class in the property
  graph's nodes file one node for each entity, withdrawn or not;
- the CSV on the Web metadata names every column of every CSV file, and no column they lack;
- the SHACL validation report has no violation (warnings do not fail).

Prints one line for each check, and exits 1 if any fails.

Usage:
  python scripts/check_release_files.py --dir distributions/natcurric-2028
"""

import argparse
import csv
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from rdflib import BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import OWL, RDF
from rdflib.term import Node

from dataset_helpers import file_prefix, natcurric_namespace, open_read_only, snake_case

SH = Namespace("http://www.w3.org/ns/shacl#")
"""The SHACL vocabulary, for the validation report."""
SEPARATOR = "|"
"""Separates the values of a cell of the property graph's CSV that has several values."""
ONTOLOGY = "national-curriculum-ontology.ttl"
"""The release's ontology file."""
CLASSES_WITHOUT_ROWS = frozenset({"KnowledgeTaxonomy"})
"""Classes whose entities have no rows in the SQLite database: the knowledge taxonomy is the
concept scheme the strands belong to, and the schema has no table for it."""


def jsonld_graph(document: Path, context: Path) -> Graph:
    """The JSON-LD file as a graph.

    Args:
        document: The JSON-LD file.
        context: The local context file, read in place of any context the file gives by address.

    Returns:
        The graph of the file.
    """
    data = json.loads(document.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("@context"), str):
        data["@context"] = json.loads(context.read_text(encoding="utf-8"))["@context"]
    return Graph().parse(data=json.dumps(data), format="json-ld")


def check_triples(folder: Path, prefix: str) -> list[str]:
    """Problems with the triples of each RDF format; empty if each holds the Turtle's triples.

    The TriG leaves the ontology out, so it is compared with the ontology added. Triples with a
    blank node (the ontology's class unions) are compared as graphs, since each file labels its
    blank nodes its own way; every other triple is compared as it is. The N-Quads is compared
    with the TriG, graph by graph.

    Args:
        folder: The folder of the release files.
        prefix: The start of their file names.

    Returns:
        One problem for each format that holds other triples than the Turtle, and one if the
        N-Quads holds other statements or graphs than the TriG.
    """
    turtle = Graph().parse(folder / f"{prefix}.ttl", format="turtle")
    trig = Dataset()
    trig.parse(folder / f"{prefix}.trig", format="trig")
    with_ontology = Graph().parse(folder / ONTOLOGY, format="turtle")
    for graph in trig.graphs():
        with_ontology += graph
    formats = {
        "N-Triples": Graph().parse(folder / f"{prefix}.nt", format="nt"),
        "JSON-LD": jsonld_graph(folder / f"{prefix}.jsonld", folder / f"{prefix}-context.jsonld"),
        "TriG, with the ontology": with_ontology,
    }
    nquads = Dataset()
    nquads.parse(folder / f"{prefix}.nq", format="nquads")
    problems = [
        problem
        for name, graph in formats.items()
        if (problem := triple_difference(turtle, graph, name)) is not None
    ]
    if (problem := graph_difference(trig, nquads)) is not None:
        problems.append(problem)
    return problems


def graph_difference(trig: Dataset, nquads: Dataset) -> str | None:
    """How the N-Quads' graphs differ from the TriG's, or ``None`` if they do not.

    Args:
        trig: The TriG file's statements.
        nquads: The N-Quads file's statements.

    Returns:
        The problem, naming each graph whose statements differ.
    """
    expected = {str(g.identifier): set(g) for g in trig.graphs() if len(g)}
    found = {str(g.identifier): set(g) for g in nquads.graphs() if len(g)}
    if found == expected:
        return None
    wrong = sorted(name for name in {*expected, *found} if expected.get(name) != found.get(name))
    return f"N-Quads differs from the TriG in these graphs: {', '.join(wrong)}"


def triple_difference(expected: Graph, found: Graph, name: str) -> str | None:
    """How ``found`` differs from the Turtle's triples, ``expected``, or ``None`` if it does not.

    Args:
        expected: The Turtle's triples.
        found: The triples of another format.
        name: The other format's name, for the problem.

    Returns:
        The problem, with the number of triples missing and added, and one example of each.
    """
    expected_ground, expected_blank = _split(expected)
    found_ground, found_blank = _split(found)
    missing, added = expected_ground - found_ground, found_ground - expected_ground
    if not missing and not added and isomorphic(expected_blank, found_blank):
        return None
    parts = [f"{name} differs from the Turtle: {len(missing):,} missing, {len(added):,} added"]
    if missing:
        parts.append(f"missing {_shown(missing)}")
    if added:
        parts.append(f"added {_shown(added)}")
    if not missing and not added:
        parts.append("the triples with a blank node differ")
    return "; ".join(parts)


def _shown(triples: set[tuple[Node, Node, Node]]) -> str:
    """The first of ``triples``, as N-Triples."""
    return min(" ".join(node.n3() for node in triple) for triple in triples)


def _split(graph: Graph) -> tuple[set[tuple[Node, Node, Node]], Graph]:
    """The triples without a blank node, and a graph of those with one."""
    ground: set[tuple[Node, Node, Node]] = set()
    blank = Graph()
    for triple in graph:
        if any(isinstance(node, BNode) for node in triple):
            blank.add(triple)
        else:
            ground.add(triple)
    return ground, blank


def entity_counts(
    turtle: Graph, namespace: Namespace, *, current_only: bool = False
) -> Counter[str]:
    """The number of entities of each class of the ontology, by the class's local name.

    Args:
        turtle: The release's merged Turtle.
        namespace: The ontology's namespace.
        current_only: Whether to leave out withdrawn entities, those marked
            ``owl:deprecated true``.

    Returns:
        The number of entities of each class.
    """
    withdrawn = set(turtle.subjects(OWL.deprecated, Literal(True))) if current_only else set()
    return Counter(
        str(kind).removeprefix(str(namespace))
        for entity, kind in turtle.subject_objects(RDF.type)
        if isinstance(kind, URIRef)
        and str(kind).startswith(str(namespace))
        and entity not in withdrawn
    )


def typed_rows(connection: sqlite3.Connection, tables: set[str]) -> Counter[str]:
    """The number of rows of each type, in the tables that have a ``type`` column.

    A table's own name as a type is left out: its rows are counted with the table.

    Args:
        connection: The SQLite database.
        tables: Its tables.

    Returns:
        The number of rows of each type, such as ``word_list``.
    """
    counts: Counter[str] = Counter()
    for table in sorted(tables):
        columns = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
        if "type" not in columns:
            continue
        query = f'SELECT type, COUNT(*) FROM "{table}" WHERE type <> ? GROUP BY type'
        counts.update(dict(connection.execute(query, (table,)).fetchall()))
    return counts


def check_tables(
    folder: Path, prefix: str, entities: Counter[str], current: Counter[str]
) -> list[str]:
    """Problems with the rows of the SQLite tables and the property graph's nodes.

    Args:
        folder: The folder of the release files.
        prefix: The start of their file names.
        entities: The number of entities of each class, withdrawn or not, which the property
            graph holds.
        current: The number of current entities of each class, which the SQLite tables hold.

    Returns:
        One problem for each table or node label whose number of rows is not the number of
        entities, and one if the SQLite database is missing.
    """
    database = folder / f"{prefix}.sqlite"
    if database.is_file():
        problems = sqlite_problems(database, current)
    else:
        problems = [f"the SQLite database {database.name} is missing"]
    with (folder / f"{prefix}-graph-nodes.csv").open(encoding="utf-8", newline="") as file:
        labels = Counter(
            label for row in csv.DictReader(file) for label in row["labels"].split(SEPARATOR)
        )
    for name, count in sorted(entities.items()):
        if labels[name] != count:
            problems.append(
                f"the property graph has {labels[name]} {name} nodes for {count} entities"
            )
    return problems


def sqlite_problems(database: Path, current: Counter[str]) -> list[str]:
    """Problems with the rows of the SQLite tables, read without changing the database.

    Args:
        database: The release's SQLite database.
        current: The number of current entities of each class, which the tables hold.

    Returns:
        One problem for each table, or each type of row, whose number of rows is not the number
        of entities, and one for each class with entities but neither a table nor rows of its
        type, other than :data:`CLASSES_WITHOUT_ROWS`.

    Raises:
        sqlite3.DatabaseError: The file cannot be opened or is not a SQLite database.
    """
    problems = []
    connection = open_read_only(database)
    try:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        typed = typed_rows(connection, tables)
        for name, count in sorted(current.items()):
            table = snake_case(name)
            if table in tables:
                rows = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                if rows != count:
                    problems.append(f"SQLite table {table} has {rows} rows for {count} entities")
            elif table in typed:
                if typed[table] != count:
                    problems.append(
                        f"SQLite rows of type {table} are {typed[table]} for {count} entities"
                    )
            elif name not in CLASSES_WITHOUT_ROWS:
                problems.append(f"SQLite has no table or rows of type {table} for {count} entities")
    finally:
        connection.close()
    return problems


def check_csvw(folder: Path, prefix: str) -> list[str]:
    """Problems with the CSV on the Web metadata.

    Args:
        folder: The folder of the release files.
        prefix: The start of their file names.

    Returns:
        One problem for each CSV file whose columns are not those its metadata names, or that
        is missing.
    """
    metadata = json.loads((folder / f"{prefix}-graph-metadata.json").read_text(encoding="utf-8"))
    problems = []
    for table in metadata["tables"]:
        if not (folder / table["url"]).is_file():
            problems.append(f"{table['url']}: its metadata names it, but it is missing")
            continue
        with (folder / table["url"]).open(encoding="utf-8", newline="") as file:
            header = next(csv.reader(file), [])
        described = [column["name"] for column in table["tableSchema"]["columns"]]
        if header != described:
            problems.append(
                f"{table['url']}: its columns {header} are not those its metadata names {described}"
            )
    return problems


def check_report(folder: Path, prefix: str) -> list[str]:
    """Problems in the SHACL validation report: any violation.

    Args:
        folder: The folder of the release files.
        prefix: The start of their file names.

    Returns:
        One problem if the report has a violation; empty if not.
    """
    report = Graph().parse(folder / f"{prefix}-validation-report.nt", format="nt")
    violations = len(list(report.subjects(SH.resultSeverity, SH.Violation)))
    return [f"the SHACL report has {violations} violation(s)"] if violations else []


def missing_files(folder: Path, prefix: str) -> list[str]:
    """The release files the checks read that are not in the folder.

    The SQLite database, and the CSV files the metadata names other than the nodes file, are
    left out: their own checks report them missing.

    Args:
        folder: The folder of the release files.
        prefix: The start of their file names.

    Returns:
        The name of each missing file, in a fixed order.
    """
    names = [
        ONTOLOGY,
        *(f"{prefix}{end}" for end in (".ttl", ".nt", ".trig", ".nq", ".jsonld")),
        *(f"{prefix}-{end}" for end in ("context.jsonld", "validation-report.nt")),
        *(f"{prefix}-graph-{end}" for end in ("nodes.csv", "metadata.json")),
    ]
    return [name for name in names if not (folder / name).is_file()]


def main(argv: list[str] | None = None) -> int:
    """Check that the release files agree, and print each check's result.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 if every check passes, 1 if not, or if a release file is missing.
    """
    parser = argparse.ArgumentParser(description="Check that the release files agree.")
    parser.add_argument(
        "--dir",
        type=Path,
        required=True,
        help="the folder of the release files, named after the dataset, such as natcurric-2028: "
        "the files' names start with the name it stands for",
    )
    args = parser.parse_args(argv)
    folder: Path = args.dir
    if not folder.is_dir():
        print(f"Error: {folder} is not a directory", file=sys.stderr)
        return 1
    prefix = file_prefix(folder.name)
    if missing := missing_files(folder, prefix):
        print(f"Error: release files missing from {folder}: {', '.join(missing)}", file=sys.stderr)
        return 1
    namespace = natcurric_namespace(folder / ONTOLOGY)
    turtle = Graph().parse(folder / f"{prefix}.ttl", format="turtle")
    entities = entity_counts(turtle, namespace)
    current = entity_counts(turtle, namespace, current_only=True)
    checks = {
        "The RDF formats hold the same triples": check_triples(folder, prefix),
        "The tables and the property graph have one row for each entity": check_tables(
            folder, prefix, entities, current
        ),
        "The CSV on the Web metadata names every column": check_csvw(folder, prefix),
        "The SHACL report has no violation": check_report(folder, prefix),
    }
    for check, problems in checks.items():
        print(f"{'Failed' if problems else 'Passed'}: {check}.")
        for problem in problems:
            print(f"  - {problem}")
    return 1 if any(checks.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
