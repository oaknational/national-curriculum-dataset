"""What the scripts share.

Where the ontology is, its namespace, the names of the release files, which data files are
current, local names, SQL names, canonical N-Triples, a read-only connection to a SQLite
database, the type of a JSON value and a count written with its noun.

The scripts take the ontology's namespace from the ontology, not from the pipeline, so they need
only the published files and keep working if the IRI base changes.
"""

import re
import sqlite3
from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.compare import to_canonical_graph

__all__ = [
    "CATALOG_FILE",
    "DATASET",
    "ONTOLOGY_FILE",
    "REPO_ROOT",
    "VANN",
    "WITHDRAWN_SUFFIX",
    "JsonValue",
    "canonical_ntriples",
    "counted",
    "current_files",
    "file_prefix",
    "local_name",
    "natcurric_namespace",
    "open_read_only",
    "snake_case",
]

REPO_ROOT = Path(__file__).resolve().parent.parent
"""The root of the repository the scripts are in."""
ONTOLOGY_FILE = REPO_ROOT / "ontology" / "national-curriculum-ontology.ttl"
"""The ontology file of the repository."""
DATASET = "natcurric-2028"
"""The name of the dataset's folder under ``data/``."""
CATALOG_FILE = "catalog.ttl"
"""The catalog, which describes the dataset's files rather than the curriculum."""
WITHDRAWN_SUFFIX = "-withdrawn"
"""The end of the name of a file of withdrawn entities, before ``.ttl``."""
VANN = Namespace("http://purl.org/vocab/vann/")

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
"""A value that JSON can hold."""


def natcurric_namespace(ontology: Path = ONTOLOGY_FILE) -> Namespace:
    """The namespace the ontology declares for its terms (``vann:preferredNamespaceUri``).

    Args:
        ontology: The ontology file.

    Returns:
        The namespace.

    Raises:
        ValueError: The ontology declares no namespace, or more than one.
    """
    declared = set(Graph().parse(ontology).objects(None, VANN.preferredNamespaceUri))
    if len(declared) != 1 or not all(isinstance(value, Literal) for value in declared):
        raise ValueError(f"{ontology} must declare one vann:preferredNamespaceUri")
    return Namespace(str(declared.pop()))


def file_prefix(dataset: str = DATASET) -> str:
    """The start of the name of every release file of a dataset.

    Args:
        dataset: The dataset's folder name, such as ``natcurric-2028``.

    Returns:
        The prefix, such as ``national-curriculum-2028``.
    """
    return dataset.replace("natcurric-", "national-curriculum-", 1)


def current_files(data: Path) -> list[Path]:
    """The dataset's current data files: every TTL file but the catalog and withdrawn files.

    Args:
        data: The dataset's folder.

    Returns:
        The files, sorted.
    """
    return [
        path
        for path in sorted(data.rglob("*.ttl"))
        if path != data / CATALOG_FILE and not path.stem.endswith(WITHDRAWN_SUFFIX)
    ]


def counted(count: int, noun: str, plural: str | None = None) -> str:
    """A count followed by the noun it counts, in the singular for one and the plural otherwise.

    Args:
        count: The number of things.
        noun: The noun in the singular, e.g. ``entry``.
        plural: The noun in the plural, e.g. ``entries``; by default the noun with an ``s``.

    Returns:
        The count, with commas between thousands, and the noun, e.g. ``1 entry`` or
        ``1,200 entries``.
    """
    return f"{count:,} {noun if count == 1 else plural or noun + 's'}"


def local_name(iri: str) -> str:
    """The part of an IRI after its last ``#`` or ``/``.

    Args:
        iri: The IRI.

    Returns:
        Its local name; empty if the IRI ends with ``#`` or ``/``.
    """
    return re.split(r"[#/]", iri)[-1]


def snake_case(name: str) -> str:
    """A name in camel case as a SQL name in snake case, as the SQL schema names its tables.

    Args:
        name: The name, such as ``SubContentDescriptor`` or ``RSHEContentGroup``.

    Returns:
        The SQL name, such as ``sub_content_descriptor`` or ``rshe_content_group``.

    Examples:
        >>> snake_case("SubContentDescriptor")
        'sub_content_descriptor'
        >>> snake_case("RSHEContentGroup")
        'rshe_content_group'
    """
    words = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", words).lower()


def open_read_only(database: Path) -> sqlite3.Connection:
    """A connection to a SQLite database that reads its data, but never changes it or creates it.

    Args:
        database: The database file.

    Returns:
        The open connection.

    Raises:
        sqlite3.OperationalError: The file does not exist or cannot be opened.
    """
    return sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)


def canonical_ntriples(graph: Graph) -> str:
    """A graph as N-Triples that are the same from run to run.

    Blank nodes are labelled from their content, not at random, and the lines are sorted and
    each given once, so the same graph always gives the same bytes.

    Args:
        graph: The graph.

    Returns:
        The N-Triples text, one statement on each line.
    """
    canonical = Graph()
    for triple in to_canonical_graph(graph):
        canonical.add(triple)
    lines = sorted({line for line in canonical.serialize(format="nt").splitlines() if line})
    return "\n".join(lines) + "\n"
