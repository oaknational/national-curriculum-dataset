#!/usr/bin/env python3
"""generate_jsonld.py: the JSON-LD distribution, compacted, and its context.

Writes two files from the merged Turtle file (ontology and data):

  {prefix}.jsonld          the whole dataset as compact JSON-LD, with its context embedded
  {prefix}-context.jsonld  the context on its own, to reuse in other JSON-LD

Compact JSON-LD is the same data as any other RDF format, written so that it reads as ordinary
JSON: "id" and "type" for "@id" and "@type", a short name for each property and class (its
local name, such as "prefLabel" or "Subject"), IRIs as prefixed names such as
"nat:subject-history", and English text as plain strings. Text in another language keeps its
language tag. A property with more than one value anywhere in the data is always an array.

The context is built from the data itself:

- every namespace the Turtle file declares is a prefix;
- every property and class gets a term named after its local name, unless two of them share it
  (dc:title and dcterms:title), in which case they keep their prefixed names;
- a property whose values are all IRIs is typed "@id", and one whose values all share a
  datatype is typed with it, so values need no wrapping;
- a text property with values in several languages (a word's label and its translations) is
  a language map, such as "prefLabel": {"en": "to have", "fr": "avoir"};
- English is the default language.

The context is embedded rather than referred to by address, so the file works without
fetching anything. The output is read back and must hold exactly the triples of the input.
It is written in a fixed order (nodes by id, keys and values sorted), so the same input always
gives the same bytes.

Usage:
  python scripts/generate_jsonld.py <input.ttl> <output_dir>
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from rdflib import RDF, XSD, Graph, Literal, URIRef
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.term import Node

from dataset_helpers import JsonValue, local_name

DEFAULT_LANGUAGE = "en"
"""The language of text written as a plain string, without its language tag."""

type Context = dict[str, JsonValue]
"""A JSON-LD context: each term and prefix, by name."""


def compact_iri(iri: str, prefixes: dict[str, str]) -> str:
    """An IRI as a prefixed name where a prefix fits, otherwise in full.

    Args:
        iri: The IRI.
        prefixes: The namespace of each prefix; the longest namespace that fits is used.

    Returns:
        The prefixed name, or the IRI in full.
    """
    for prefix, namespace in sorted(prefixes.items(), key=lambda item: -len(item[1])):
        if iri.startswith(namespace) and iri != namespace:
            return f"{prefix}:{iri[len(namespace) :]}"
    return iri


def build_context(graph: Graph) -> Context:
    """The JSON-LD context of the graph: its prefixes, and a term per property and class.

    A local name that two IRIs share gets no term, so each term means one IRI.

    Args:
        graph: The graph.

    Returns:
        The context.
    """
    prefixes = {p: str(n) for p, n in graph.namespaces() if p}
    predicates: set[Node] = {p for p in graph.predicates() if p != RDF.type}
    classes: set[Node] = {c for c in graph.objects(None, RDF.type) if isinstance(c, URIRef)}
    context: Context = {"@version": 1.1, "@language": DEFAULT_LANGUAGE}
    context |= {"id": "@id", "type": "@type"}
    context |= dict(sorted(prefixes.items()))
    named = _named_once(predicates | classes, reserved=set(context))
    for iri in sorted(classes & named, key=str):
        context[local_name(str(iri))] = compact_iri(str(iri), prefixes)
    for predicate in sorted(predicates & named, key=str):
        context[local_name(str(predicate))] = property_term(graph, predicate, prefixes)
    return context


def _named_once(iris: set[Node], *, reserved: set[str]) -> set[Node]:
    """The IRIs whose local name no other of ``iris`` has, and that is not ``reserved``."""
    names = Counter(local_name(str(iri)) for iri in iris)
    return {
        iri
        for iri in iris
        if names[local_name(str(iri))] == 1 and local_name(str(iri)) not in reserved
    }


def property_term(graph: Graph, predicate: Node, prefixes: dict[str, str]) -> dict[str, JsonValue]:
    """The context's term for a property: its IRI, the type of its values and its container.

    Args:
        graph: The graph.
        predicate: The property.
        prefixes: The namespace of each prefix.

    Returns:
        The term: ``@id``, then ``@type`` if all its values share one, then ``@container`` if
        its values are in several languages or any subject has more than one.
    """
    term: dict[str, JsonValue] = {"@id": compact_iri(str(predicate), prefixes)}
    values = list(graph.objects(None, predicate))
    if (value_type := _value_type(values, prefixes)) is not None:
        term["@type"] = value_type
    if (container := _container(graph, predicate, values)) is not None:
        term["@container"] = container
    return term


def _value_type(values: list[Node], prefixes: dict[str, str]) -> str | None:
    """``@id`` if all values are IRIs; their one datatype, other than a string; else ``None``."""
    if all(isinstance(v, URIRef) for v in values):
        return "@id"
    if not all(isinstance(v, Literal) for v in values):
        return None
    datatypes = {v.datatype for v in values if isinstance(v, Literal)}
    if len(datatypes) == 1 and None not in datatypes and XSD.string not in datatypes:
        return compact_iri(str(datatypes.pop()), prefixes)
    return None


def _container(graph: Graph, predicate: Node, values: list[Node]) -> str | None:
    """``@language`` for text in several languages, ``@set`` if a subject has several values."""
    languages = {v.language for v in values if isinstance(v, Literal) and v.language}
    if len(languages) > 1:
        return "@language"
    counts = Counter(s for s, _ in graph.subject_objects(predicate))
    if counts and max(counts.values()) > 1:
        return "@set"
    return None


def canonical(value: Any) -> Any:
    """``value`` with every array sorted, so the output does not depend on rdflib's order.

    RDF statements have no order, so sorting loses nothing; an RDF list (``@list``, the ontology's
    class unions) keeps its order.

    Args:
        value: A JSON value.

    Returns:
        The same value, its arrays sorted.
    """
    if isinstance(value, dict):
        return {
            k: [canonical(i) for i in v] if k == "@list" else canonical(v) for k, v in value.items()
        }
    if isinstance(value, list):
        items = [canonical(v) for v in value]
        return sorted(items, key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False))
    return value


def jsonld_text(graph: Graph, context: Context) -> str:
    """The graph as compact JSON-LD with ``context`` embedded, checked to read back as it.

    Args:
        graph: The graph.
        context: The JSON-LD context.

    Returns:
        The text of the JSON-LD file.

    Raises:
        ValueError: The JSON-LD does not read back as the graph's triples.
    """
    compact = json.loads(graph.serialize(format="json-ld", context=context, auto_compact=True))
    # A graph of one node is compacted to that node, without "@graph"
    nodes = compact.pop("@graph", None)
    if nodes is None:
        compact.pop("@context", None)
        nodes = [compact] if compact else []
    compact = {
        "@context": context,
        "@graph": sorted((canonical(n) for n in nodes), key=lambda n: str(n.get("id", ""))),
    }
    text = json.dumps(compact, indent=2, ensure_ascii=False) + "\n"
    back = Graph().parse(data=text, format="json-ld")
    if not isomorphic(back, graph):
        raise ValueError("the JSON-LD does not hold the input's triples")
    return text


def generate(input_ttl: Path, output_dir: Path) -> tuple[Path, Path]:
    """Write the compact JSON-LD file of a Turtle file, and its context file.

    Args:
        input_ttl: The merged Turtle file of the ontology and the data; its name, without
            ``.ttl``, starts the names of the files written.
        output_dir: The folder to write the files in.

    Returns:
        The JSON-LD file and the context file.
    """
    parsed = Graph(bind_namespaces="none").parse(input_ttl, format="turtle")
    # Blank nodes (the ontology's class unions) get labels from their content, not at random,
    # so the same input gives the same file.
    graph = Graph(bind_namespaces="none")
    for triple in to_canonical_graph(parsed):
        graph.add(triple)
    for prefix, namespace in parsed.namespaces():
        graph.bind(prefix, namespace, override=True, replace=True)
    context = build_context(graph)
    text = jsonld_text(graph, context)
    output_dir.mkdir(parents=True, exist_ok=True)
    data = output_dir / f"{input_ttl.stem}.jsonld"
    context_file = output_dir / f"{input_ttl.stem}-context.jsonld"
    data.write_text(text, encoding="utf-8")
    context_file.write_text(
        json.dumps({"@context": context}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return data, context_file


def main(argv: list[str] | None = None) -> int:
    """Write the JSON-LD distribution of the Turtle file given on the command line.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 on success, 1 if the input is missing or does not read back; wrong
        arguments exit with 2, through ``SystemExit``, as ``argparse`` does.
    """
    parser = argparse.ArgumentParser(
        description="Write the compact JSON-LD distribution of a Turtle file, and its context."
    )
    parser.add_argument(
        "input_ttl",
        metavar="input.ttl",
        type=Path,
        help="the merged Turtle file of the ontology and the data",
    )
    parser.add_argument("output_dir", type=Path, help="the folder to write the two files in")
    args = parser.parse_args(argv)
    input_ttl: Path = args.input_ttl
    if not input_ttl.exists():
        print(f"Error: {input_ttl} not found", file=sys.stderr)
        return 1
    try:
        data, context = generate(input_ttl, args.output_dir)
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"    Created {data.name} (compact, context embedded)")
    print(f"    Created {context.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
