#!/usr/bin/env python3
"""generate_graph_csv.py: the property graph distribution, as two CSV files and their CSVW metadata.

Converts the merged Turtle file (ontology and data) into the files most graph databases' bulk
loaders and graph analysis tools read:

  {prefix}-graph-nodes.csv          one row per node: id, labels, one column per property
  {prefix}-graph-relationships.csv  one row per relationship: start_id, end_id, type
  {prefix}-graph-metadata.json      CSV on the Web (CSVW) metadata describing both files

The column names are plain, not any database's own conventions. A cell with several values
(several labels, or a property with several values) separates them with "|", which no value in
the data contains; the CSVW metadata names the separator of every such column.

Ontology classes and data nodes are discovered from the graph: any IRI whose rdf:type is an
owl:Class or rdfs:Class is a data node. An IRI that a data node links to but that has no
ontology type of its own (for example a hand-authored phase) is written as an
ExternalReference node, so no relationship has a dangling end.

Output is deterministic: nodes are written in IRI order, columns in name order and
relationships in (start, end, type) order, so the same input always gives the same bytes.

Usage:
  python scripts/generate_graph_csv.py <input.ttl> <output_dir>
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import OWL, RDF, RDFS, XSD, BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS
from rdflib.term import Node

from dataset_helpers import JsonValue, counted, local_name

EXTERNAL_CLASSES: set[URIRef] = {
    SKOS.ConceptScheme,
}
"""Classes of another vocabulary whose instances are data nodes. Their instances are typed with
these classes, not with an ``owl:Class`` of the ontology; without them, they would be written
as ExternalReference nodes."""

PER_LANGUAGE_PROPERTIES = {"graphemes"}
"""Text properties with one value per language: each becomes ``{name}_{language}``, as a label
in another language becomes ``name_fr``."""

EXCLUDED_PREDICATES = {
    RDF.type,
    RDF.first,
    RDF.rest,
    RDFS.subClassOf,
    RDFS.subPropertyOf,
    RDFS.domain,
    RDFS.range,
    OWL.inverseOf,
    OWL.equivalentClass,
    OWL.onProperty,
    OWL.someValuesFrom,
    OWL.allValuesFrom,
    OWL.imports,
    OWL.versionIRI,
    OWL.priorVersion,
}
"""Predicates that are not written as relationships."""

OGL = "http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
"""The Open Government Licence, which the metadata names as the data's licence."""

LANGUAGE_TAG_LENGTH = 2
"""The length of the language tags that end the names of per-language columns, such as ``fr``."""

SEPARATOR = "|"
"""Separates the values of a cell with several values; no value in the data contains it."""

DESCRIPTION = "dc:description"
"""The CSVW metadata's key for what a table or column holds."""

type CellValue = str | int | float | bool | None
"""One value of a cell: a literal's value, or the language tag of an example's text."""
type Row = dict[str, Sequence[CellValue]]
"""A node's row: each column's values, by column name."""
type Triples = list[tuple[Node, Node, Node]]
"""Triples in a fixed order."""


@dataclass
class GraphNode:
    """A node of the property graph, as it is gathered from the triples."""

    labels: set[str] = field(default_factory=set)
    """The local names of the node's classes."""
    values: defaultdict[str, list[CellValue]] = field(default_factory=lambda: defaultdict(list))
    """The node's literal values, by column."""
    stub: bool = False
    """Whether it is an ExternalReference: an IRI a node links to that has no class of its own."""


type Nodes = dict[str, GraphNode]
"""Each node, by its IRI."""


def stub_namespace_label(uri: str) -> str:
    """The namespace segment of a stub IRI: its last path segment but one.

    Args:
        uri: The IRI, such as ``https://nationalcurriculum.uk/id/2028/year-1``.

    Returns:
        The segment, such as ``2028``.
    """
    s = uri.rstrip("/#")
    for sep in ("#", "/"):
        idx = s.rfind(sep)
        if idx != -1:
            s = s[:idx]
            break
    for sep in ("#", "/"):
        idx = s.rfind(sep)
        if idx != -1:
            return s[idx + 1 :]
    return s


def coerce_literal(lit: Literal) -> str | int | float | bool:
    """Convert an RDF literal to the Python value of its datatype.

    Args:
        lit: The literal.

    Returns:
        A bool for a boolean literal, as rdflib reads it; a number for a numeric literal that
        parses as one; its text otherwise.
    """
    dt = lit.datatype
    if dt == XSD.boolean:
        value = lit.toPython()
        return value if isinstance(value, bool) else str(lit)
    if dt in (XSD.integer, XSD.positiveInteger, XSD.nonNegativeInteger, XSD.int):
        try:
            return int(lit)
        except (ValueError, TypeError):
            return str(lit)
    if dt in (XSD.decimal, XSD.float, XSD.double):
        try:
            return float(lit)
        except (ValueError, TypeError):
            return str(lit)
    return str(lit)


def sorted_triples(g: Graph) -> Triples:
    """The graph's triples in a fixed order, as rdflib iterates in hash order.

    Args:
        g: The graph.

    Returns:
        Its triples, sorted by subject, predicate and object.
    """
    return sorted(g, key=lambda t: (str(t[0]), str(t[1]), t[2].n3()))


def generate(input_ttl: Path, output_dir: Path) -> dict[str, int]:
    """Write the property graph files of a Turtle file.

    Args:
        input_ttl: The merged Turtle file of the ontology and the data; its name, without
            ``.ttl``, starts the name of every file written.
        output_dir: The folder to write the files in.

    Returns:
        The number of nodes, relationships and stub nodes.

    Raises:
        ValueError: Two predicates have the same local name, or a value holds the separator.
    """
    print(f"  Loading {input_ttl} ...")
    g = Graph()
    g.parse(str(input_ttl), format="turtle")
    print(f"  Graph contains {len(g):,} triples")
    triples = sorted_triples(g)
    ontology_classes, ontology_files = _ontology_terms(g)
    nodes = _data_nodes(g, ontology_classes, ontology_files)
    _add_stubs(triples, nodes, ontology_files | {str(c) for c in ontology_classes})
    column_predicates = _add_properties(triples, nodes)
    rows = _node_rows(nodes)
    columns = sorted({k for row in rows for k in row} - {"id", "labels"})
    rels, predicates = _relationships(triples, nodes)
    _write(
        input_ttl.stem,
        output_dir,
        rows,
        columns,
        rels,
        column_predicates=column_predicates,
        predicates=predicates,
    )
    stubs = sum(1 for node in nodes.values() if node.stub)
    return {"nodes": len(rows), "relationships": len(rels), "stubs": stubs}


def _ontology_terms(g: Graph) -> tuple[set[URIRef], set[str]]:
    """The ontology's classes, and the IRIs of the file headers.

    The classes are those declared ``owl:Class`` or ``rdfs:Class``, and the external classes
    whose instances are data nodes; the file headers are the ``owl:Ontology`` resources.
    """
    classes: set[URIRef] = set(EXTERNAL_CLASSES)
    for kind in (OWL.Class, RDFS.Class):
        classes |= {s for s in g.subjects(RDF.type, kind) if isinstance(s, URIRef)}
    files = {str(s) for s in g.subjects(RDF.type, OWL.Ontology) if isinstance(s, URIRef)}
    return classes, files


def _data_nodes(g: Graph, ontology_classes: set[URIRef], ontology_files: set[str]) -> Nodes:
    """Every IRI whose ``rdf:type`` is a class of the ontology.

    Each is labelled with the local names of its classes.
    """
    nodes: Nodes = {}
    for subj, _, type_obj in g.triples((None, RDF.type, None)):
        if isinstance(subj, BNode) or not isinstance(type_obj, URIRef):
            continue
        if type_obj not in ontology_classes or str(subj) in ontology_files:
            continue
        nodes.setdefault(str(subj), GraphNode()).labels.add(local_name(str(type_obj)))
    return nodes


def _link(subj: Node, pred: Node, obj: Node) -> tuple[str, str] | None:
    """The IRIs at the two ends of a triple that may be a relationship, or ``None``.

    A triple may be one if it links an IRI to an IRI by a predicate that is not excluded, and
    does not end an RDF list.
    """
    if isinstance(subj, BNode) or not isinstance(obj, URIRef):
        return None
    if pred in EXCLUDED_PREDICATES or obj == RDF.nil:
        return None
    return str(subj), str(obj)


def _add_stubs(triples: Triples, nodes: Nodes, non_node_uris: set[str]) -> None:
    """Add a stub node for each IRI a data node links to that is not a node itself.

    So no relationship has a dangling end.
    """
    for subj, pred, obj in triples:
        ends = _link(subj, pred, obj)
        if ends is None:
            continue
        start, end = ends
        if start in nodes and end not in nodes and end not in non_node_uris:
            nodes[end] = GraphNode(stub=True)


def _column(pred: Node, obj: Literal) -> str:
    """The nodes file's column for a literal value of ``pred``.

    A label is ``name``, or ``name_{language}`` for a label in another language; a comment or
    definition is ``description``; a value held once in each language is
    ``{property}_{language}``; any other property is its local name.
    """
    if pred in (RDFS.label, SKOS.prefLabel):
        return "name" if obj.language in (None, "en") else f"name_{obj.language}"
    if pred in (RDFS.comment, SKOS.definition):
        return "description"
    name = local_name(str(pred))
    return f"{name}_{obj.language}" if name in PER_LANGUAGE_PROPERTIES else name


def _add_properties(triples: Triples, nodes: Nodes) -> dict[str, set[str]]:
    """Add each data node's literal values, by column, and return the predicates of each column.

    An example's text also gives its ``language``.
    """
    column_predicates: dict[str, set[str]] = defaultdict(set)
    for subj, pred, obj in triples:
        if isinstance(subj, BNode) or pred == RDF.type or not isinstance(obj, Literal):
            continue
        node = nodes.get(str(subj))
        if node is None or node.stub:
            continue
        column = _column(pred, obj)
        node.values[column].append(coerce_literal(obj))
        column_predicates[column].add(str(pred))
        if pred == DCTERMS.description and "Example" in node.labels:
            node.values["language"].append(obj.language)
    return column_predicates


def _node_rows(nodes: Nodes) -> list[Row]:
    """The row of each node, in IRI order: its id, labels and values by column."""
    rows: list[Row] = []
    for uri in sorted(nodes):
        node = nodes[uri]
        if node.stub:
            row: Row = {
                "labels": ["ExternalReference"],
                "namespace": [stub_namespace_label(uri)],
            }
        else:
            row = {"labels": sorted(node.labels)}
            row |= {k: sorted(v, key=str) for k, v in node.values.items()}
        rows.append({"id": [uri], **row})
    return rows


def _relationships(
    triples: Triples, nodes: Nodes
) -> tuple[set[tuple[str, str, str]], dict[str, set[str]]]:
    """Every relationship between two nodes, and the predicate each type stands for.

    Raises:
        ValueError: Two predicates have the same local name, so one type would stand for both.
    """
    rels: set[tuple[str, str, str]] = set()
    predicates: dict[str, set[str]] = defaultdict(set)
    for subj, pred, obj in triples:
        ends = _link(subj, pred, obj)
        if ends is not None and ends[0] in nodes and ends[1] in nodes:
            rels.add((*ends, local_name(str(pred))))
            predicates[local_name(str(pred))].add(str(pred))
    if clashes := sorted(name for name, iris in predicates.items() if len(iris) > 1):
        raise ValueError(f"relationship types with more than one predicate: {clashes}")
    return rels, predicates


def _write(
    prefix: str,
    output_dir: Path,
    rows: list[Row],
    columns: list[str],
    rels: set[tuple[str, str, str]],
    *,
    column_predicates: dict[str, set[str]],
    predicates: dict[str, set[str]],
) -> None:
    """Write the node and relationship files and their CSVW metadata."""
    output_dir.mkdir(parents=True, exist_ok=True)
    nodes_name = f"{prefix}-graph-nodes.csv"
    rels_name = f"{prefix}-graph-relationships.csv"
    with (output_dir / nodes_name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "labels", *columns])
        for row in rows:
            writer.writerow([cell(row.get(name, [])) for name in ["id", "labels", *columns]])
    with (output_dir / rels_name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["start_id", "end_id", "type"])
        writer.writerows(sorted(rels))
    metadata = csvw_metadata(
        prefix,
        nodes_name,
        rels_name,
        rows,
        columns,
        column_predicates=column_predicates,
        predicates=predicates,
    )
    (output_dir / f"{prefix}-graph-metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def cell(values: Sequence[CellValue]) -> str:
    """A CSV cell: its values as text, separated by ``SEPARATOR``.

    Args:
        values: The cell's values; a bool is written in lower case.

    Returns:
        The cell's text.

    Raises:
        ValueError: A value contains the separator.
    """
    texts = [str(v).lower() if isinstance(v, bool) else str(v) for v in values]
    if bad := [v for v in texts if SEPARATOR in v]:
        raise ValueError(f"a value contains the separator {SEPARATOR!r}: {bad[0][:80]}")
    return SEPARATOR.join(texts)


def datatype(values: Sequence[CellValue]) -> str:
    """The CSVW datatype of a column's values.

    Args:
        values: The column's values.

    Returns:
        ``boolean`` or ``integer`` if every value is one, ``string`` otherwise.
    """
    if values and all(isinstance(v, bool) for v in values):
        return "boolean"
    if values and all(isinstance(v, int) and not isinstance(v, bool) for v in values):
        return "integer"
    return "string"


def node_column(name: str, rows: list[Row], column_predicates: dict[str, set[str]]) -> JsonValue:
    """The CSVW description of one column of the nodes file, after ``id`` and ``labels``.

    Args:
        name: The column's name.
        rows: The nodes' rows: each column's values, by column name.
        column_predicates: The IRIs of the properties each column holds, by column name.

    Returns:
        The column's name, datatype, separator, language and the ontology term or terms it
        holds, as JSON data.
    """
    values = [v for row in rows for v in row.get(name, [])]
    column: dict[str, JsonValue] = {"name": name, "titles": name, "datatype": datatype(values)}
    if any(len(row.get(name, [])) > 1 for row in rows):
        column["separator"] = SEPARATOR
    language = name.rpartition("_")[2] if "_" in name else None
    if language is not None and len(language) == LANGUAGE_TAG_LENGTH:
        column["lang"] = language
    terms = sorted(column_predicates.get(name, ()))
    if len(terms) == 1:
        column["propertyUrl"] = terms[0]
    if (description := _column_description(name, terms)) is not None:
        column[DESCRIPTION] = description
    return column


def _column_description(name: str, terms: list[str]) -> str | None:
    """What a column of the nodes file holds: its ontology terms, else what its name means."""
    if terms:
        return "Holds " + " or ".join(terms) + "."
    return {
        "namespace": "An ExternalReference node's namespace.",
        "language": "The language tag of an example's text: en, fr, es or de.",
    }.get(name)


def csvw_metadata(
    prefix: str,
    nodes_name: str,
    rels_name: str,
    rows: list[Row],
    columns: list[str],
    *,
    column_predicates: dict[str, set[str]],
    predicates: dict[str, set[str]],
) -> dict[str, JsonValue]:
    """The CSVW metadata of the two files.

    It gives each column's datatype, separator, language and the ontology term or terms it
    holds, the nodes' key and the relationships' references to it.

    Args:
        prefix: The start of the file names.
        nodes_name: The name of the nodes file.
        rels_name: The name of the relationships file.
        rows: The nodes' rows: each column's values, by column name.
        columns: The nodes file's columns, in order.
        column_predicates: The IRIs of the properties each column holds, by column name.
        predicates: The IRIs of the properties each relationship type stands for, by type.

    Returns:
        The metadata, as JSON data.
    """
    node_columns: list[JsonValue] = [
        {
            "name": "id",
            "titles": "id",
            "datatype": "anyURI",
            "required": True,
            DESCRIPTION: "The node's IRI.",
        },
        {
            "name": "labels",
            "titles": "labels",
            "datatype": "string",
            "separator": SEPARATOR,
            "required": True,
            DESCRIPTION: "The local names of the node's classes, or ExternalReference.",
        },
    ]
    node_columns += [node_column(name, rows, column_predicates) for name in columns]
    types = ", ".join(f"{name} = {min(iris)}" for name, iris in sorted(predicates.items()))
    return {
        "@context": "http://www.w3.org/ns/csvw",
        "dc:title": f"{prefix}: property graph",
        "dc:license": {"@id": OGL},
        "tables": [
            {
                "url": nodes_name,
                DESCRIPTION: "One row per node.",
                "tableSchema": {
                    "columns": node_columns,
                    "primaryKey": "id",
                    "aboutUrl": "{+id}",
                },
            },
            {
                "url": rels_name,
                DESCRIPTION: "One row per relationship.",
                "tableSchema": {
                    "columns": [
                        {
                            "name": "start_id",
                            "titles": "start_id",
                            "datatype": "anyURI",
                            "required": True,
                            DESCRIPTION: "The IRI of the node the relationship starts at.",
                        },
                        {
                            "name": "end_id",
                            "titles": "end_id",
                            "datatype": "anyURI",
                            "required": True,
                            DESCRIPTION: "The IRI of the node the relationship ends at.",
                        },
                        {
                            "name": "type",
                            "titles": "type",
                            "datatype": "string",
                            "required": True,
                            DESCRIPTION: f"The local name of the predicate: {types}.",
                        },
                    ],
                    "foreignKeys": [
                        {
                            "columnReference": end,
                            "reference": {"resource": nodes_name, "columnReference": "id"},
                        }
                        for end in ("start_id", "end_id")
                    ],
                },
            },
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """Write the property graph files of a Turtle file.

    Args:
        argv: The input Turtle file and the output folder; ``None`` for the process's
            arguments.

    Returns:
        The exit code: 1 if the input file is missing, or its data cannot be written as a
        property graph; wrong arguments exit with 2, through ``SystemExit``, as ``argparse``
        does.
    """
    parser = argparse.ArgumentParser(
        description="Write the property graph distribution of a Turtle file: "
        "CSV files and their CSV on the Web (CSVW) metadata."
    )
    parser.add_argument(
        "input_ttl",
        metavar="input.ttl",
        type=Path,
        help="the merged Turtle file of the ontology and the data",
    )
    parser.add_argument("output_dir", type=Path, help="the folder to write the three files in")
    args = parser.parse_args(argv)
    input_ttl: Path = args.input_ttl
    output_dir: Path = args.output_dir
    if not input_ttl.exists():
        print(f"Error: {input_ttl} not found", file=sys.stderr)
        return 1
    try:
        stats = generate(input_ttl, output_dir)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    prefix = input_ttl.stem
    print(
        f"    Created {prefix}-graph-nodes.csv ({counted(stats['nodes'], 'node')}, "
        f"{counted(stats['stubs'], 'external reference')})"
    )
    print(
        f"    Created {prefix}-graph-relationships.csv "
        f"({counted(stats['relationships'], 'relationship')})"
    )
    print(f"    Created {prefix}-graph-metadata.json (CSVW)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
