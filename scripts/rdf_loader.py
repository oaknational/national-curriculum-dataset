"""Load the national curriculum's RDF data into a relational database, SQLite or PostgreSQL.

What goes into each table is set out in tables of specs, not in code:

- :data:`ENTITY_TABLES`: one row for each instance of a class, in an order that inserts every
  row a foreign key points to before the row that points to it;
- :data:`JUNCTION_TABLES`: a row for each link between two entities.

The same data always gives the same rows, inserted in the same order.
"""

from __future__ import annotations

import logging
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, assert_never

from rdflib import RDF, RDFS, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

from dataset_helpers import DATASET, ONTOLOGY_FILE, REPO_ROOT, natcurric_namespace

__all__ = [
    "CURRIC",
    "ENTITY_TABLES",
    "JUNCTION_TABLES",
    "CellValue",
    "DbAdapter",
    "DbCursor",
    "EntityTable",
    "InLanguage",
    "Integer",
    "JunctionTable",
    "Kind",
    "Language",
    "Link",
    "Owner",
    "PostgresAdapter",
    "PostgresCursor",
    "Row",
    "SQLiteAdapter",
    "Text",
    "load_data",
    "print_counts",
    "read_dataset",
]

log = logging.getLogger(__name__)

CURRIC = natcurric_namespace()
"""The namespace of the ontology's terms."""


def read_dataset(data: Path | None = None) -> Graph:
    """Read the ontology and the current data of the 2028 dataset.

    Withdrawn entities (``owl:deprecated true``) are left out: they have no structural links,
    so they have no place in the relational tables.

    Args:
        data: A Turtle file that holds the ontology and the data, such as a release's
            ``national-curriculum-2028.ttl``; ``None`` for the ontology file and the data
            folder of this repository.

    Returns:
        The ontology and the current data, in one graph.
    """
    graph = Graph()
    if data is not None:
        graph.parse(data, format="turtle")
    else:
        graph.parse(ONTOLOGY_FILE, format="turtle")
        for ttl_file in sorted((REPO_ROOT / "data" / DATASET).rglob("*.ttl")):
            graph.parse(ttl_file, format="turtle")
    for withdrawn in set(graph.subjects(OWL.deprecated, Literal(True))):
        graph.remove((withdrawn, None, None))
    log.info("Read %d triples", len(graph))
    return graph


@dataclass(frozen=True)
class Text:
    """A column of text: the English or untagged value of ``predicate``, else the first."""

    predicate: URIRef
    required: bool = False
    """Whether an absent value is written as an empty string rather than as null."""


@dataclass(frozen=True)
class Language:
    """A column holding the language of the first value of ``predicate``."""

    predicate: URIRef


@dataclass(frozen=True)
class InLanguage:
    """A column holding the value of ``predicate`` in ``language``, such as ``fr``."""

    predicate: URIRef
    language: str


@dataclass(frozen=True)
class Integer:
    """A column holding the first value of ``predicate`` as a whole number."""

    predicate: URIRef


@dataclass(frozen=True)
class Link:
    """A foreign key to the row of the entity that ``predicate`` links to.

    With ``target_class``, only a target of that class is linked; the column is null otherwise.
    """

    predicate: URIRef
    target_class: URIRef | None = None


@dataclass(frozen=True)
class Owner:
    """A foreign key to the row of the entity that links to this one by ``predicate``.

    With ``owner_class``, only an owner of that class is linked; the column is null otherwise.
    """

    predicate: URIRef
    owner_class: URIRef | None = None


@dataclass(frozen=True)
class Kind:
    """A column naming the most specific class of the entity.

    The value is that of the first of ``subtypes`` the entity is an instance of, else
    ``default``: a word list's row of ``content_descriptor`` has the type ``word_list``.
    """

    default: str
    subtypes: tuple[tuple[URIRef, str], ...]


type Value = Text | InLanguage | Language | Integer | Link | Owner | Kind

type CellValue = str | int | None
"""The value of one column of one row."""
type Row = dict[str, CellValue]
"""A row of a table: each column's value, by column name."""


@dataclass(frozen=True)
class EntityTable:
    """A table with one row for each instance of ``rdf_class``, with its IRI as ``uri``."""

    table: str
    rdf_class: URIRef
    columns: tuple[tuple[str, Value], ...]
    """Each column and where its value comes from, after ``uri``."""


@dataclass(frozen=True)
class JunctionTable:
    """A table with a row for each link ``predicate`` from an instance of ``rdf_class``."""

    table: str
    rdf_class: URIRef
    predicate: URIRef
    subject_column: str
    object_column: str


def _labelled(label: URIRef, *columns: tuple[str, Value]) -> tuple[tuple[str, Value], ...]:
    """The ``name`` column, from ``label``, then ``columns``."""
    return (("name", Text(label, required=True)), *columns)


def _in_languages(column: str, predicate: URIRef) -> tuple[tuple[str, Value], ...]:
    """A column for each language besides English, such as ``name_fr``, from ``predicate``."""
    return tuple((f"{column}_{lang}", InLanguage(predicate, lang)) for lang in ("fr", "es", "de"))


_AGES: tuple[tuple[str, Value], ...] = (
    ("lower_age_boundary", Integer(CURRIC.lowerAgeBoundary)),
    ("upper_age_boundary", Integer(CURRIC.upperAgeBoundary)),
)
_STATUTORY_STATUS: tuple[str, Value] = ("statutory_status_id", Link(CURRIC.hasStatutoryStatus))
_DESCRIPTORS = (
    ("content_descriptor_id", CURRIC.ContentDescriptor),
    ("sub_content_descriptor_id", CURRIC.SubContentDescriptor),
)


def _list_entry(
    link: URIRef,
    position: URIRef,
    position_column: str,
    owners: tuple[tuple[str, URIRef], ...],
    *,
    language: bool = False,
) -> tuple[tuple[str, Value], ...]:
    """The columns of a supporting guidance entry or an example.

    The entry is linked from its owner by ``link``; the column of each owner class holds the
    owner's row if it is of that class, and ``language`` adds the language of the text.
    """
    return (
        ("name", Text(RDFS.label, required=True)),
        ("description", Text(DCTERMS.description)),
        *((("language", Language(DCTERMS.description)),) if language else ()),
        (position_column, Integer(position)),
        _STATUTORY_STATUS,
        *((column, Owner(link, owner_class)) for column, owner_class in owners),
    )


ENTITY_TABLES: tuple[EntityTable, ...] = (
    EntityTable(
        "curriculum",
        CURRIC.Curriculum,
        _labelled(RDFS.label),
    ),
    EntityTable(
        "phase",
        CURRIC.Phase,
        _labelled(RDFS.label, ("description", Text(RDFS.comment)), *_AGES),
    ),
    EntityTable("discipline", CURRIC.Discipline, _labelled(SKOS.prefLabel)),
    EntityTable(
        "pupil_tier",
        CURRIC.PupilTier,
        _labelled(SKOS.prefLabel, ("description", Text(SKOS.definition))),
    ),
    EntityTable(
        "statutory_status",
        CURRIC.StatutoryStatus,
        _labelled(SKOS.prefLabel, ("description", Text(SKOS.definition))),
    ),
    EntityTable(
        "content_selection_guidance",
        CURRIC.ContentSelectionGuidance,
        _labelled(RDFS.label, ("description", Text(DCTERMS.description)), _STATUTORY_STATUS),
    ),
    EntityTable(
        "subject_group",
        CURRIC.SubjectGroup,
        _labelled(
            RDFS.label,
            ("discipline_id", Link(CURRIC.coversDiscipline)),
            ("curriculum_id", Link(CURRIC.isSubjectGroupOf)),
        ),
    ),
    EntityTable(
        "key_stage",
        CURRIC.KeyStage,
        _labelled(
            RDFS.label,
            ("description", Text(RDFS.comment)),
            *_AGES,
            ("phase_id", Link(CURRIC.isKeyStageOf)),
        ),
    ),
    EntityTable(
        "strand",
        CURRIC.Strand,
        _labelled(
            SKOS.prefLabel,
            ("description", Text(SKOS.definition)),
            ("descriptor_stem", Text(CURRIC.descriptorStem)),
            ("discipline_id", Link(SKOS.broader)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "subject",
        CURRIC.Subject,
        _labelled(
            RDFS.label,
            ("subject_rationale", Text(CURRIC.subjectRationale)),
            ("technological_tools_and_data_sets", Text(CURRIC.technologicalToolsAndDataSets)),
            ("subject_group_id", Link(CURRIC.isSubjectOf)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "year_group",
        CURRIC.YearGroup,
        _labelled(
            RDFS.label,
            ("description", Text(RDFS.comment)),
            *_AGES,
            ("key_stage_id", Link(CURRIC.isYearGroupOf)),
        ),
    ),
    EntityTable(
        "sub_strand",
        CURRIC.SubStrand,
        _labelled(
            SKOS.prefLabel,
            ("description", Text(SKOS.definition)),
            ("descriptor_stem", Text(CURRIC.descriptorStem)),
            ("strand_id", Link(SKOS.broader)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "scheme",
        CURRIC.Scheme,
        _labelled(
            RDFS.label,
            ("description", Text(RDFS.comment)),
            ("key_stage_id", Link(CURRIC.coversKeyStage)),
            ("subject_id", Link(CURRIC.isSchemeOf)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "aim",
        CURRIC.Aim,
        _labelled(
            RDFS.label,
            ("aim_position", Integer(CURRIC.aimPosition)),
            ("subject_id", Owner(CURRIC.hasAim)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "glossary",
        CURRIC.Glossary,
        _labelled(SKOS.prefLabel, ("subject_id", Owner(CURRIC.hasGlossary))),
    ),
    EntityTable(
        "glossary_term",
        CURRIC.GlossaryTerm,
        _labelled(
            SKOS.prefLabel,
            ("description", Text(SKOS.definition)),
            ("glossary_id", Link(SKOS.inScheme)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "subject_practice_group",
        CURRIC.SubjectPracticeGroup,
        _labelled(
            RDFS.label,
            ("description", Text(DCTERMS.description)),
            ("note", Text(SKOS.note)),
            ("subject_id", Owner(CURRIC.hasSubjectPracticeGroup)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "subject_practice",
        CURRIC.SubjectPractice,
        _labelled(
            RDFS.label,
            ("subject_practice_position", Integer(CURRIC.subjectPracticePosition)),
            ("subject_practice_group_id", Owner(CURRIC.hasSubjectPractice)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "subject_practice_statement",
        CURRIC.SubjectPracticeStatement,
        _labelled(
            RDFS.label,
            ("description", Text(DCTERMS.description)),
            (
                "subject_practice_statement_position",
                Integer(CURRIC.subjectPracticeStatementPosition),
            ),
            ("subject_practice_id", Owner(CURRIC.hasSubjectPracticeStatement)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "content_descriptor",
        CURRIC.ContentDescriptor,
        _labelled(
            SKOS.prefLabel,
            (
                "type",
                Kind(
                    "content_descriptor",
                    ((CURRIC.Phoneme, "phoneme"), (CURRIC.WordList, "word_list")),
                ),
            ),
            ("strand_id", Link(SKOS.broader, CURRIC.Strand)),
            ("sub_strand_id", Link(SKOS.broader, CURRIC.SubStrand)),
            ("descriptor_connector", Text(CURRIC.descriptorConnector)),
            ("content_selection_guidance_id", Link(CURRIC.hasContentSelectionGuidance)),
            ("pupil_tier_id", Link(CURRIC.hasPupilTier)),
            _STATUTORY_STATUS,
            *_in_languages("graphemes", CURRIC.graphemes),
        ),
    ),
    EntityTable(
        "content_group",
        CURRIC.ContentGroup,
        _labelled(
            RDFS.label,
            ("strand_id", Link(CURRIC.includesStrandOrSubStrand, CURRIC.Strand)),
            ("sub_strand_id", Link(CURRIC.includesStrandOrSubStrand, CURRIC.SubStrand)),
        ),
    ),
    EntityTable(
        "sub_content_descriptor",
        CURRIC.SubContentDescriptor,
        _labelled(
            SKOS.prefLabel,
            *_in_languages("name", SKOS.prefLabel),
            ("type", Kind("sub_content_descriptor", ((CURRIC.WordListItem, "word_list_item"),))),
            ("content_descriptor_id", Link(SKOS.broader)),
            ("descriptor_connector", Text(CURRIC.descriptorConnector)),
            ("pupil_tier_id", Link(CURRIC.hasPupilTier)),
            _STATUTORY_STATUS,
        ),
    ),
    EntityTable(
        "supporting_guidance",
        CURRIC.SupportingGuidance,
        _list_entry(
            CURRIC.hasSupportingGuidance, CURRIC.guidancePosition, "guidance_position", _DESCRIPTORS
        ),
    ),
    EntityTable(
        "example",
        CURRIC.Example,
        _list_entry(
            CURRIC.hasExample,
            CURRIC.examplePosition,
            "example_position",
            (*_DESCRIPTORS, ("glossary_term_id", CURRIC.GlossaryTerm)),
            language=True,
        ),
    ),
)
"""Every table of entities, in the order the rows are inserted."""

JUNCTION_TABLES: tuple[JunctionTable, ...] = (
    JunctionTable("subject_strand", CURRIC.Subject, CURRIC.coversStrand, "subject_id", "strand_id"),
    JunctionTable(
        "content_group_content_descriptor",
        CURRIC.ContentGroup,
        CURRIC.includesContentDescriptor,
        "content_group_id",
        "content_descriptor_id",
    ),
    JunctionTable(
        "content_group_scheme",
        CURRIC.ContentGroup,
        CURRIC.isContentGroupOf,
        "content_group_id",
        "scheme_id",
    ),
    JunctionTable(
        "content_group_year_group",
        CURRIC.ContentGroup,
        CURRIC.coversYearGroup,
        "content_group_id",
        "year_group_id",
    ),
)
"""The links between entities that have a table of their own."""


class DbCursor(Protocol):
    """What every adapter needs of a cursor: to run a statement and read one row of its result."""

    def execute(self, query: str, /) -> object:
        """Run one statement."""

    def fetchone(self) -> Sequence[object] | None:
        """The next row of the result, or ``None``."""


class PostgresCursor(DbCursor, Protocol):
    """What the loader needs of a psycopg cursor: statements, batches and their results."""

    def executemany(
        self, query: str, params_seq: Iterable[Sequence[CellValue]], /, *, returning: bool = ...
    ) -> None:
        """Run one statement for each row of values, keeping each result if ``returning``."""

    def fetchone(self) -> tuple[int | str, ...] | None:
        """The next row of the current result, or ``None``."""

    def fetchall(self) -> list[tuple[int | str, ...]]:
        """Every row left of the current result."""

    def nextset(self) -> bool | None:
        """Move to the next result; true if there is one."""


class DbAdapter[CursorT: DbCursor](ABC):
    """The SQL that differs between SQLite and PostgreSQL, on a cursor of ``CursorT``."""

    @abstractmethod
    def bulk_insert(self, cur: CursorT, table: str, rows: list[Row]) -> dict[str, int]:
        """Insert rows that each have a ``uri``, and return each row's id by its ``uri``.

        Args:
            cur: An open cursor.
            table: The table.
            rows: The rows; every row has the same columns, ``uri`` among them.

        Returns:
            Each row's id, by its ``uri``.
        """

    @abstractmethod
    def bulk_insert_ignore(
        self, cur: CursorT, table: str, col_a: str, col_b: str, pairs: list[tuple[int, int]]
    ) -> None:
        """Insert the rows of a junction table, skipping any already there.

        Args:
            cur: An open cursor.
            table: The junction table.
            col_a: Its first column.
            col_b: Its second column.
            pairs: The rows: the ids for the two columns.
        """

    @abstractmethod
    def table_names(self, cur: CursorT) -> list[str]:
        """Every table of the database, sorted.

        Args:
            cur: An open cursor.

        Returns:
            The table names, sorted.
        """

    def row_count(self, cur: CursorT, table: str) -> int:
        """The number of rows of a table, in SQL that both databases run.

        Args:
            cur: An open cursor.
            table: One of the tables :meth:`table_names` gives.

        Returns:
            The number of rows.

        Raises:
            TypeError: The database does not give the count as a whole number.
        """
        cur.execute(f'SELECT COUNT(*) FROM "{table}"')
        counted = cur.fetchone()
        count = counted[0] if counted else None
        if not isinstance(count, int):
            raise TypeError(f"{table}: the database gave {count!r} as its number of rows")
        return count


def _insert_statement(table: str, columns: Sequence[str], placeholder: str) -> str:
    """An ``INSERT`` of one row into ``table``, with a ``placeholder`` for each column."""
    values = ", ".join([placeholder] * len(columns))
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values})"


def _missing_id(table: str) -> LookupError:
    """The error for an inserted row whose id the database does not give back."""
    return LookupError(f"{table}: the database gave no id for an inserted row")


class SQLiteAdapter(DbAdapter[sqlite3.Cursor]):
    """SQLite, through the standard library's ``sqlite3``."""

    def bulk_insert(self, cur: sqlite3.Cursor, table: str, rows: list[Row]) -> dict[str, int]:
        """Insert rows one by one, to read each row's id.

        Args:
            cur: An open cursor.
            table: The table.
            rows: The rows; every row has the same columns, ``uri`` among them.

        Returns:
            Each row's id, by its ``uri``.

        Raises:
            LookupError: SQLite gives no id for an inserted row.
        """
        if not rows:
            return {}
        columns = list(rows[0])
        statement = _insert_statement(table, columns, "?")
        ids: dict[str, int] = {}
        for row in rows:
            cur.execute(statement, tuple(row[column] for column in columns))
            if cur.lastrowid is None:
                raise _missing_id(table)
            ids[str(row["uri"])] = cur.lastrowid
        return ids

    def bulk_insert_ignore(
        self,
        cur: sqlite3.Cursor,
        table: str,
        col_a: str,
        col_b: str,
        pairs: list[tuple[int, int]],
    ) -> None:
        """Insert junction rows with ``INSERT OR IGNORE``.

        Args:
            cur: An open cursor.
            table: The junction table.
            col_a: Its first column.
            col_b: Its second column.
            pairs: The rows: the ids for the two columns.
        """
        if not pairs:
            return
        cur.executemany(f"INSERT OR IGNORE INTO {table} ({col_a}, {col_b}) VALUES (?, ?)", pairs)

    def table_names(self, cur: sqlite3.Cursor) -> list[str]:
        """The curriculum's tables in ``sqlite_master``, without SQLite's own.

        Args:
            cur: An open cursor.

        Returns:
            The table names, sorted; SQLite's own tables, such as ``sqlite_sequence``, are left
            out, so the counts are of the data alone.
        """
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        )
        return [str(name) for (name,) in cur.fetchall()]


class PostgresAdapter(DbAdapter[PostgresCursor]):
    """PostgreSQL, through psycopg 3: one prepared statement per batch, sent in a pipeline."""

    def bulk_insert(self, cur: PostgresCursor, table: str, rows: list[Row]) -> dict[str, int]:
        """Insert rows in one batch, returning each row's id.

        Args:
            cur: An open cursor.
            table: The table.
            rows: The rows; every row has the same columns, ``uri`` among them.

        Returns:
            Each row's id, by its ``uri``.

        Raises:
            LookupError: PostgreSQL gives no id for an inserted row.
        """
        if not rows:
            return {}
        columns = list(rows[0])
        cur.executemany(
            f"{_insert_statement(table, columns, '%s')} RETURNING id, uri",
            [tuple(row[column] for column in columns) for row in rows],
            returning=True,
        )
        ids: dict[str, int] = {}
        while True:
            inserted = cur.fetchone()
            if inserted is None:
                raise _missing_id(table)
            row_id, uri = inserted
            ids[str(uri)] = int(row_id)
            if not cur.nextset():
                return ids

    def bulk_insert_ignore(
        self,
        cur: PostgresCursor,
        table: str,
        col_a: str,
        col_b: str,
        pairs: list[tuple[int, int]],
    ) -> None:
        """Insert junction rows with ``ON CONFLICT DO NOTHING``.

        Args:
            cur: An open cursor.
            table: The junction table.
            col_a: Its first column.
            col_b: Its second column.
            pairs: The rows: the ids for the two columns.
        """
        if not pairs:
            return
        cur.executemany(
            f"INSERT INTO {table} ({col_a}, {col_b}) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            pairs,
        )

    def table_names(self, cur: PostgresCursor) -> list[str]:
        """The tables of the ``public`` schema.

        Args:
            cur: An open cursor.

        Returns:
            The table names, sorted.
        """
        cur.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
        return [str(name) for (name,) in cur.fetchall()]


class _Rows:
    """Works out the rows of each table from the graph, and keeps the row id of each IRI."""

    def __init__(self, graph: Graph) -> None:
        """Start with no rows inserted.

        Args:
            graph: The ontology and the data.
        """
        self.graph = graph
        self.ids: dict[str, int] = {}
        self._owners: dict[URIRef, dict[URIRef, URIRef]] = {}

    def instances(self, rdf_class: URIRef) -> list[URIRef]:
        """Every instance of ``rdf_class``, sorted by IRI."""
        found = {s for s in self.graph.subjects(RDF.type, rdf_class) if isinstance(s, URIRef)}
        return sorted(found, key=str)

    def entity_rows(self, spec: EntityTable) -> list[Row]:
        """The rows of a table of entities."""
        return [
            {"uri": str(uri), **{column: self._value(uri, value) for column, value in spec.columns}}
            for uri in self.instances(spec.rdf_class)
        ]

    def junction_pairs(self, spec: JunctionTable) -> list[tuple[int, int]]:
        """The rows of a junction table, as pairs of row ids."""
        pairs = []
        for subject in self.instances(spec.rdf_class):
            subject_id = self.ids.get(str(subject))
            if subject_id is None:
                continue
            for linked in sorted(self.graph.objects(subject, spec.predicate), key=str):
                linked_id = self.ids.get(str(linked))
                if linked_id is not None:
                    pairs.append((subject_id, linked_id))
        return pairs

    def _value(self, uri: URIRef, value: Value) -> CellValue:
        """The value of one column of the row of ``uri``."""
        match value:
            case Text() | InLanguage() | Language():
                return self._literal_value(uri, value)
            case Integer(predicate):
                return self._integer(uri, predicate)
            case Link(predicate, target_class):
                return self._linked_id(uri, predicate, target_class)
            case Owner(predicate, owner_class):
                return self._owner_id(uri, predicate, owner_class)
            case Kind(default, subtypes):
                return next(
                    (name for cls, name in subtypes if (uri, RDF.type, cls) in self.graph),
                    default,
                )
            case _:
                assert_never(value)

    def _literal_value(self, uri: URIRef, value: Text | InLanguage | Language) -> str | None:
        """The text, the text in one language, or the language, of a column of ``uri``'s row."""
        match value:
            case Text(predicate, required):
                found = self._text(uri, predicate)
                return "" if found is None and required else found
            case InLanguage(predicate, language):
                literals = self._literals(uri, predicate)
                return next((str(o) for o in literals if o.language == language), None)
            case Language(predicate):
                return next((o.language for o in self._literals(uri, predicate)), None)
            case _:
                assert_never(value)

    def _linked_id(self, uri: URIRef, predicate: URIRef, target_class: URIRef | None) -> int | None:
        """The row id of the first IRI ``uri`` links to by ``predicate``, if of ``target_class``."""
        linked = (o for o in self.graph.objects(uri, predicate) if isinstance(o, URIRef))
        target = next(linked, None)
        if target is None:
            return None
        if target_class is not None and (target, RDF.type, target_class) not in self.graph:
            return None
        return self.ids.get(str(target))

    def _owner_id(self, uri: URIRef, predicate: URIRef, owner_class: URIRef | None) -> int | None:
        """The row id of the entity linking to ``uri`` by ``predicate``, if of ``owner_class``."""
        owner = self._owner_of(predicate).get(uri)
        if owner is None:
            return None
        if owner_class is not None and (owner, RDF.type, owner_class) not in self.graph:
            return None
        return self.ids.get(str(owner))

    def _literals(self, uri: URIRef, predicate: URIRef) -> list[Literal]:
        """The literal values of ``predicate``, in the order the graph gives them."""
        return [o for o in self.graph.objects(uri, predicate) if isinstance(o, Literal)]

    def _text(self, uri: URIRef, predicate: URIRef) -> str | None:
        """The English or untagged value of ``predicate``, else the first, or ``None``."""
        values = sorted(self._literals(uri, predicate), key=str)
        for value in values:
            if value.language in (None, "en"):
                return str(value)
        return str(values[0]) if values else None

    def _integer(self, uri: URIRef, predicate: URIRef) -> int | None:
        """The first value of ``predicate`` as a whole number; ``None`` if absent or not one."""
        first = next(iter(self._literals(uri, predicate)), None)
        try:
            return None if first is None else int(first)
        except (ValueError, TypeError):
            return None

    def _owner_of(self, predicate: URIRef) -> dict[URIRef, URIRef]:
        """The entity that links to each entity by ``predicate``."""
        if predicate not in self._owners:
            self._owners[predicate] = {
                linked: owner
                for owner, linked in self.graph.subject_objects(predicate)
                if isinstance(owner, URIRef) and isinstance(linked, URIRef)
            }
        return self._owners[predicate]


def load_data[CursorT: DbCursor](
    graph: Graph, cur: CursorT, adapter: DbAdapter[CursorT]
) -> dict[str, int]:
    """Load the data into the database's tables, every row a foreign key needs first.

    Args:
        graph: The ontology and the data, as :func:`read_dataset` gives them.
        cur: An open database cursor.
        adapter: The adapter for the database.

    Returns:
        The row id of each entity, by its IRI.
    """
    rows = _Rows(graph)
    for entity_spec in ENTITY_TABLES:
        entity_rows = rows.entity_rows(entity_spec)
        log.info("  %s: %d", entity_spec.table, len(entity_rows))
        rows.ids.update(adapter.bulk_insert(cur, entity_spec.table, entity_rows))
    log.info("Junction tables")
    for junction in JUNCTION_TABLES:
        log.info("  %s", junction.table)
        pairs = rows.junction_pairs(junction)
        adapter.bulk_insert_ignore(
            cur, junction.table, junction.subject_column, junction.object_column, pairs
        )
    log.info("Data load complete. %d URIs inserted.", len(rows.ids))
    return rows.ids


def print_counts[CursorT: DbCursor](cur: CursorT, adapter: DbAdapter[CursorT]) -> None:
    """Print the number of rows in each table, and the total.

    Args:
        cur: An open database cursor.
        adapter: The adapter for the database.
    """
    tables = adapter.table_names(cur)
    print("\nRow counts:")
    print("-" * 40)
    total = 0
    for table in tables:
        count = adapter.row_count(cur, table)
        total += count
        print(f"  {table:40s} {count:>5}")
    print("-" * 40)
    print(f"  {'TOTAL':40s} {total:>5}")
