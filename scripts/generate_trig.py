#!/usr/bin/env python3
"""generate_trig.py: the TriG distribution of the 2028 dataset.

TriG holds the whole dataset in one file. Each dataset component is a named graph, named by
its stable component IRI, and the catalog is the default graph. A consumer with a quad store
can then replace one changed component as one graph.

A file's component is named after the file; a withdrawn file (``{name}-withdrawn.ttl``) belongs
to the component of the file it is named after. The component IRI is the dataset's IRI (the
``dcat:Catalog`` in ``catalog.ttl``) followed by ``/{component}``.

The file is written in a fixed order (graphs by IRI, subjects by IRI, predicates with ``a``
first, objects sorted), so the same dataset always gives the same bytes and its checksum can be
reproduced. It is read back before it is kept, and must hold exactly the triples of the TTL
files, graph by graph. It reads only the published dataset directory.

Usage:
    uv run python scripts/generate_trig.py --data data/natcurric-2028 --output out.trig
"""

import argparse
import sys
from pathlib import Path

from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, RDF, NamespaceManager
from rdflib.term import BNode, Node

from dataset_helpers import CATALOG_FILE, WITHDRAWN_SUFFIX

type Triples = set[tuple[Node, Node, Node]]


class TriGError(Exception):
    """The TriG file cannot be written."""


def component_of(data: Path, path: Path) -> str | None:
    """The component of a file of the dataset directory; ``None`` for the catalog.

    Args:
        data: The dataset directory.
        path: A Turtle file in it.

    Returns:
        The component's name: the file's name without ``.ttl`` or the withdrawn suffix.
    """
    if path.relative_to(data).as_posix() == CATALOG_FILE:
        return None
    return path.stem.removesuffix(WITHDRAWN_SUFFIX)


def dataset_of(catalog: Graph) -> tuple[str, str]:
    """The dataset's IRI and its title with its version, from the catalog.

    From the first release, the catalog also describes each release as a ``dcat:Catalog`` that
    is ``dcterms:isVersionOf`` the dataset; the dataset is the one that is a version of nothing.

    Args:
        catalog: The catalog's graph.

    Returns:
        The dataset's IRI, and its title followed by its version.

    Raises:
        TriGError: The catalog does not describe one dataset, or the dataset has no title or
            version.
    """
    datasets = [
        s
        for s in catalog.subjects(RDF.type, DCAT.Catalog)
        if isinstance(s, URIRef) and (s, DCTERMS.isVersionOf, None) not in catalog
    ]
    if len(datasets) != 1:
        raise TriGError(f"{CATALOG_FILE} must describe one dcat:Catalog, not {len(datasets)}")
    dataset = datasets[0]
    title = catalog.value(dataset, DCTERMS.title)
    version = catalog.value(dataset, URIRef(f"{DCAT}version"))
    if not isinstance(title, Literal) or not isinstance(version, Literal):
        raise TriGError(f"the dataset in {CATALOG_FILE} has no title or version")
    return str(dataset), f"{title}, version {version}"


def read(data: Path) -> tuple[Graph, dict[str, Graph], dict[str, str]]:
    """The catalog, each component's files merged, and the namespaces the files declare.

    Args:
        data: The dataset directory.

    Returns:
        The catalog's graph, each component's graph by name, and each namespace by prefix.

    Raises:
        TriGError: A file holds a blank node.
    """
    catalog = Graph(bind_namespaces="none").parse(data / CATALOG_FILE)
    components: dict[str, Graph] = {}
    namespaces: dict[str, str] = {}
    for path in sorted(data.rglob("*.ttl")):
        component = component_of(data, path)
        graph = catalog if component is None else Graph(bind_namespaces="none").parse(path)
        _add_namespaces(graph, namespaces)
        if component is not None:
            components.setdefault(component, Graph())
            components[component] += graph
    _refuse_blank_nodes([("catalog", catalog), *components.items()])
    return catalog, components, namespaces


def _add_namespaces(graph: Graph, namespaces: dict[str, str]) -> None:
    """Add each web namespace ``graph`` declares to ``namespaces``, keeping any prefix there."""
    for prefix, namespace in graph.namespaces():
        if prefix and namespace.startswith("http"):
            namespaces.setdefault(prefix, str(namespace))


def _refuse_blank_nodes(graphs: list[tuple[str, Graph]]) -> None:
    """Fail if any of ``graphs``, each with its name, holds a blank node.

    Raises:
        TriGError: A graph holds a blank node, which the file is written without.
    """
    for name, graph in graphs:
        for triple in graph:
            if any(isinstance(node, BNode) for node in triple):
                raise TriGError(f"a blank node in {name}: {triple}")


def trig_text(data: Path) -> str:
    """The TriG file of the dataset directory, checked to hold exactly its triples.

    Args:
        data: The dataset directory.

    Returns:
        The text of the TriG file: the catalog as the default graph, and each component as a
        named graph.

    Raises:
        TriGError: A file holds a blank node or a term that is neither an IRI nor a literal,
            the catalog does not describe one dataset with a title and a version, or the text
            does not read back as the files' triples.
    """
    catalog, components, namespaces = read(data)
    iri, title = dataset_of(catalog)
    manager = NamespaceManager(Graph(), bind_namespaces="none")
    for prefix, namespace in namespaces.items():
        manager.bind(prefix, namespace, override=True, replace=True)
    lines = [f"# {title}", ""]
    lines += [f"@prefix {p}: <{n}> ." for p, n in sorted(namespaces.items())]
    lines += ["", *blocks(catalog, manager, "")]
    expected: dict[str, Triples] = {}
    for name in sorted(components):
        graph_iri = f"{iri}/{name}"
        lines += ["", f"<{graph_iri}> {{", *blocks(components[name], manager, "    "), "}"]
        expected[graph_iri] = set(components[name])
    text = "\n".join(lines) + "\n"
    check(text, set(catalog), expected)
    return text


def term(node: Node, manager: NamespaceManager) -> str:
    """A term in TriG: a prefixed name where one fits, otherwise in full.

    Args:
        node: An IRI or a literal.
        manager: The prefixes to use.

    Returns:
        The term's text.

    Raises:
        TriGError: The node is neither an IRI nor a literal.
    """
    if isinstance(node, URIRef | Literal):
        return node.n3(manager)
    raise TriGError(f"{node!r} is neither an IRI nor a literal")


def blocks(graph: Graph, manager: NamespaceManager, indent: str) -> list[str]:
    """The graph's statements, one block per subject, in a fixed order.

    Args:
        graph: The graph.
        manager: The prefixes to use.
        indent: The text that starts each line.

    Returns:
        The lines of the blocks.
    """
    lines: list[str] = []
    for subject in sorted(set(graph.subjects()), key=str):
        predicates = sorted(set(graph.predicates(subject)), key=lambda p: (p != RDF.type, str(p)))
        parts = []
        for predicate in predicates:
            objects = sorted(term(o, manager) for o in set(graph.objects(subject, predicate)))
            name = "a" if predicate == RDF.type else term(predicate, manager)
            parts.append(f"{indent}    {name} " + f" ,\n{indent}        ".join(objects))
        lines += [f"{indent}{term(subject, manager)}", " ;\n".join(parts) + " .", ""]
    return lines[:-1]


def check(text: str, default: Triples, graphs: dict[str, Triples]) -> None:
    """Fail unless ``text`` reads back as the catalog and the components, graph by graph.

    Args:
        text: The text of the TriG file.
        default: The triples of the default graph: the catalog's.
        graphs: The triples of each named graph, by graph IRI.

    Raises:
        TriGError: The text does not hold exactly those triples.
    """
    dataset = Dataset()
    dataset.parse(data=text, format="trig")
    found = {str(g.identifier): set(g) for g in dataset.graphs() if len(g)}
    expected = {str(dataset.default_graph.identifier): default, **graphs}
    if found != expected:
        wrong = sorted(n for n in {*found, *expected} if found.get(n) != expected.get(n))
        raise TriGError(f"the TriG file does not hold the TTL files' triples: {wrong}")


def main(argv: list[str] | None = None) -> int:
    """Write the TriG distribution of the dataset directory given on the command line.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 on success, 1 on an error.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1] if __doc__ else None)
    parser.add_argument("--data", type=Path, required=True, help="the dataset directory")
    parser.add_argument("--output", type=Path, required=True, help="the TriG file to write")
    args = parser.parse_args(argv)
    if not args.data.is_dir():
        print(f"Error: {args.data} not found", file=sys.stderr)
        return 1
    try:
        text = trig_text(args.data)
    except FileNotFoundError as exc:
        print(f"Error: {exc.filename} not found", file=sys.stderr)
        return 1
    except TriGError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(f"TriG written to {args.output}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
