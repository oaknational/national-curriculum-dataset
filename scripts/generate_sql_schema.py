#!/usr/bin/env python3
"""Generate SQL relational schema (DDL) from the national curriculum ontology.

Introspects the ontology TTL file to derive tables, columns, foreign keys, and
junction tables for both PostgreSQL and SQLite dialects. Re-run this script
whenever the ontology changes to keep the schema files up to date. A withdrawn
term (``owl:deprecated true``) gets no table or column, as no data uses it. Classes,
properties and junction tables are taken in IRI or name order, so the same
ontology always gives the same DDL. Each table comes after the tables its foreign
keys refer to, so the DDL runs as it is in PostgreSQL (``psql -f``).

Uses OWLready2 for ontology introspection and rdflib to handle Turtle parsing
(OWLready2 only supports RDF/XML and NTriples natively).

Usage:
    uv run scripts/generate_sql_schema.py --dialect postgres -o <output.sql>
    uv run scripts/generate_sql_schema.py --dialect sqlite -o <output.sql>
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import tempfile
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Any

import rdflib
from owlready2 import Or, Thing, World

from dataset_helpers import ONTOLOGY_FILE, local_name, natcurric_namespace, snake_case

log = logging.getLogger(__name__)


_XSD_SQL_BASE: dict[str, str] = {
    "nonNegativeInteger": "INTEGER",
    "positiveInteger": "INTEGER",
    "integer": "INTEGER",
    "int": "INTEGER",
    "string": "TEXT",
    "langString": "TEXT",
    "anyURI": "TEXT",
    "boolean": "BOOLEAN",
    "dateTime": "TIMESTAMP",
    "date": "DATE",
    "float": "REAL",
    "double": "DOUBLE PRECISION",
    "decimal": "NUMERIC",
}
"""XSD datatype -> SQL type (dialect-neutral base)."""

SKOS_BROADER_MAP: dict[str, tuple[str, ...]] = {
    "strand": ("discipline",),
    "sub_strand": ("strand",),
    "content_descriptor": ("strand", "sub_strand"),
    "sub_content_descriptor": ("content_descriptor",),
}
"""SKOS knowledge taxonomy: child table -> the tables its skos:broader may point to. A content
descriptor's broader concept is a strand or a sub-strand, so it has a column for each, and exactly
one is set."""

SKOS_SCHEME_MAP: dict[str, str] = {
    "glossary_term": "glossary",
}
"""SKOS concept schemes: concept table -> scheme table (via skos:inScheme), for a scheme that has a
table of its own; the knowledge taxonomy has none."""

INVERSE_FK_PROPS: set[str] = {
    "hasKeyStage",
    "hasYearGroup",
    "hasSubjectGroup",  # Curriculum -> SubjectGroup
    "hasSubject",
    "hasScheme",
    "hasAim",  # Subject -> Aim
    "hasGlossary",  # Subject -> Glossary
    "hasSupportingGuidance",  # ContentDescriptor | SubContentDescriptor -> SupportingGuidance
    "hasExample",  # ContentDescriptor | SubContentDescriptor | GlossaryTerm -> Example
    "hasSubjectPracticeGroup",  # Subject -> SubjectPracticeGroup
    "hasSubjectPractice",  # SubjectPracticeGroup -> SubjectPractice
    "hasSubjectPracticeStatement",  # SubjectPractice -> SubjectPracticeStatement
}
"""The ``has`` properties: the foreign key is on the child (range) table, not the domain."""

M2M_PROPS: set[str] = {
    "coversStrand",
    "includesContentDescriptor",
    "isContentGroupOf",  # Content group -> Scheme (an RSHE content group has two schemes)
    "coversYearGroup",  # Content group -> YearGroup (none, one, or consecutive years)
}
"""Many-to-many properties: junction tables."""

DIRECT_FK_PROPS: set[str] = {
    "coversDiscipline",  # SubjectGroup -> Discipline (required)
    "coversKeyStage",  # Scheme -> KeyStage (required)
    "includesStrandOrSubStrand",  # Content group -> Strand or SubStrand (exactly one)
    "hasPupilTier",  # ContentDescriptor | SubContentDescriptor -> PupilTier (required)
    "hasStatutoryStatus",  # every kind of curriculum content -> StatutoryStatus (required)
    # ContentDescriptor -> ContentSelectionGuidance (optional; one guidance, many CDs)
    "hasContentSelectionGuidance",
}
"""Properties where FK belongs on the domain table."""

NULLABLE_FK_COLS: set[tuple[str, str]] = {
    # A guidance entry belongs to a content descriptor or a sub-content descriptor, and an
    # example to either or to a glossary term
    ("supporting_guidance", "content_descriptor_id"),
    ("supporting_guidance", "sub_content_descriptor_id"),
    ("example", "content_descriptor_id"),
    ("example", "sub_content_descriptor_id"),
    ("example", "glossary_term_id"),
    ("content_descriptor", "content_selection_guidance_id"),
    # A content descriptor's broader concept, and what a content group includes, is a strand or a
    # sub-strand
    ("content_descriptor", "strand_id"),
    ("content_descriptor", "sub_strand_id"),
    ("content_group", "strand_id"),
    ("content_group", "sub_strand_id"),
}
"""FK columns that are optional (nullable) — keyed by (table, column)."""

UNIQUE_FK_COLS: set[tuple[str, str]] = {
    ("glossary", "subject_id"),
    ("subject_practice_group", "subject_id"),
}
"""FK columns that are unique: a subject has at most one glossary and one practice group."""

EXACTLY_ONE_PARENT: dict[str, tuple[str, ...]] = {
    "supporting_guidance": ("content_descriptor_id", "sub_content_descriptor_id"),
    "example": ("content_descriptor_id", "glossary_term_id", "sub_content_descriptor_id"),
    "content_descriptor": ("strand_id", "sub_strand_id"),
    "content_group": ("strand_id", "sub_strand_id"),
}
"""Tables whose rows belong to exactly one of their parents: table -> its parent FK columns."""

NOT_NULL_DATA_PROPS: set[str] = {
    "curriculum_aims",
    "curriculum_purpose",
    "curriculum_structure",
    "aim_position",
    "guidance_position",
    "example_position",
    "subject_practice_position",
    "subject_practice_statement_position",
}
"""Data properties that are required (NOT NULL) per SHACL sh:minCount 1."""

LANGUAGES: tuple[str, ...] = ("fr", "es", "de")
"""The languages, besides English, that the shapes allow for a text held once in each language."""

LANGUAGE_COLUMNS: tuple[tuple[str, str], ...] = (
    ("content_descriptor", "graphemes"),
    ("sub_content_descriptor", "name"),
)
"""Texts held once in each language (SHACL sh:uniqueLang): (table, column). Each has a column for
each of :data:`LANGUAGES`, such as ``graphemes_fr``; ``name`` itself stays the English."""

LANGUAGE_TABLES: set[str] = {"example"}
"""Tables whose text may be in any of several languages: a language column says which."""

DESCRIPTION_COLUMNS: dict[str, bool] = {
    "phase": True,  # rdfs:comment
    "key_stage": True,  # rdfs:comment
    "year_group": True,  # rdfs:comment
    "scheme": False,  # rdfs:comment
    "strand": False,  # skos:definition
    "sub_strand": False,  # skos:definition
    "pupil_tier": True,  # skos:definition
    "statutory_status": True,  # skos:definition
    "content_selection_guidance": True,  # dcterms:description, its text
    "glossary_term": True,  # skos:definition
    "supporting_guidance": True,  # dcterms:description, its text
    "example": True,  # dcterms:description, its text
    "subject_practice_group": True,  # dcterms:description, its introduction
    "subject_practice_statement": True,  # dcterms:description, its text
}
"""The tables with a description column, and whether each requires it (NOT NULL), as the shapes
do: a strand's, a sub-strand's and a scheme's are optional."""

NOTE_TABLES: set[str] = {"subject_practice_group"}
"""Tables that include a nullable note column (skos:note)."""

SKIP_CLASSES: set[str] = {"KnowledgeTaxonomy"}
"""Classes to exclude from SQL output (concept scheme containers, not data tables)."""

SKIP_PROPS: set[str] = {
    "isKeyStageOf",
    "isYearGroupOf",
    "isSubjectGroupOf",
    "isKeyStageCoveredBy",
    "isDisciplineCoveredBy",
    "isStrandCoveredBy",
    "isContentDescriptorIncludedBy",
    "isSubjectOf",
    "isSchemeOf",
    "hasContentGroup",  # content_group_scheme junction table, from isContentGroupOf
    "isStrandOrSubStrandIncludedBy",
    "isYearGroupCoveredBy",
    "isSupportingGuidanceOf",
    "isExampleOf",
    "isAimOf",
    "isGlossaryOf",
    "isSubjectPracticeGroupOf",
    "isSubjectPracticeOf",
    "isSubjectPracticeStatementOf",
    "isContentSelectionGuidanceOf",
    "graphemes",  # a phoneme's, in a column for each language of content_descriptor
}
"""Inverse and redundant properties, left out: each link is stored in one direction only."""


_TEXT_NOT_NULL = "TEXT NOT NULL"


@dataclass
class Column:
    """A single DDL column definition."""

    name: str
    definition: str
    """Everything after the column name: its type and constraints."""

    def render(self) -> str:
        """The column's line in a ``CREATE TABLE`` statement.

        Returns:
            The column's name and its definition.
        """
        return f"{self.name} {self.definition}"


@dataclass
class JunctionTable:
    """A many-to-many junction table."""

    name: str
    col_a: str
    ref_a: str
    col_b: str
    ref_b: str


@dataclass(frozen=True)
class _Terms:
    """The ontology's own current terms: those in the namespace it declares for them.

    A withdrawn term (``owl:deprecated true``) is not current: no data uses it, so it has no
    table or column.
    """

    namespace: str

    def owns(self, entity: Any) -> bool:
        """Whether ``entity`` is one of the ontology's own current terms."""
        return (
            hasattr(entity, "iri")
            and entity.iri.startswith(self.namespace)
            and not getattr(entity, "deprecated", [])
        )

    def domain_classes(self, prop: Any) -> list[Any]:
        """The classes of a property's domain, a union resolved, in IRI order."""
        return self._classes(prop.domain)

    def range_classes(self, prop: Any) -> list[Any]:
        """The classes of a property's range, a union resolved, in IRI order."""
        return self._classes(prop.range)

    def _classes(self, expressions: Any) -> list[Any]:
        """The ontology's own classes named by ``expressions``, a union resolved, in IRI order."""
        result: list[Any] = []
        for expression in expressions:
            if isinstance(expression, Or):
                result.extend(c for c in expression.Classes if self.owns(c))
            elif (
                isinstance(expression, type)
                and issubclass(expression, Thing)
                and self.owns(expression)
            ):
                result.append(expression)
        return sorted(result, key=lambda c: c.iri)

    def properties(self, props: Any) -> list[Any]:
        """The ontology's own properties among ``props``, in IRI order.

        OWLready2 yields properties in an order that varies between runs, so every loop over
        properties goes through this method.
        """
        return sorted((p for p in props if self.owns(p)), key=lambda p: p.iri)

    def superclass(self, cls: Any) -> Any | None:
        """The ontology's class that ``cls`` is a subclass of, or ``None``."""
        parents = [c for c in cls.is_a if isinstance(c, type) and self.owns(c)]
        return parents[0] if parents else None


def _not_null_suffix(col_name: str) -> str:
    """Return ' NOT NULL' if the column is required by SHACL, else ''."""
    return " NOT NULL" if col_name in NOT_NULL_DATA_PROPS else ""


def _sql_type_for(range_items: Any, xsd_map: dict[str, str]) -> str:
    """The SQL type of the first datatype in a property's range; ``TEXT`` if none maps."""
    for r in range_items:
        if hasattr(r, "iri"):
            return xsd_map.get(local_name(r.iri), "TEXT")
        name = getattr(r, "__name__", str(r))
        if name in xsd_map:
            return xsd_map[name]
    return "TEXT"


def load_ontology(ttl_path: Path) -> Any:
    """Parse Turtle via rdflib and load it into OWLready2 via a temporary N-Triples file.

    OWLready2 reads RDF/XML and N-Triples but not Turtle. ``owl:imports`` triples are left out
    so OWLready2 does not fetch external URLs. Each call loads into a world of its own, so
    loading one ontology leaves no trace in the next.

    Args:
        ttl_path: The ontology's Turtle file.

    Returns:
        The loaded OWLready2 ontology.
    """
    g = rdflib.Graph()
    g.parse(str(ttl_path), format="turtle")

    g.remove((None, rdflib.OWL.imports, None))

    with tempfile.NamedTemporaryFile(suffix=".nt", delete=False) as tmp:
        nt_path = Path(tmp.name)
    try:
        g.serialize(destination=str(nt_path), format="nt", encoding="utf-8")
        onto = World().get_ontology(f"file://{nt_path}").load()
    finally:
        nt_path.unlink(missing_ok=True)

    return onto


def _table_of(cls: Any) -> str:
    """The name of the table of an ontology class."""
    return snake_case(local_name(cls.iri))


def _init_table_columns(classes: Any, pk: str) -> dict[str, list[Column]]:
    """Build the initial column list for each curriculum class table."""
    table_columns: dict[str, list[Column]] = {}
    for cls in classes:
        table = _table_of(cls)
        cols: list[Column] = [
            Column("id", pk),
            Column("uri", "TEXT NOT NULL UNIQUE"),
            Column("name", _TEXT_NOT_NULL),
        ]
        if table in DESCRIPTION_COLUMNS:
            not_null = " NOT NULL" if DESCRIPTION_COLUMNS[table] else ""
            cols.append(Column("description", f"TEXT{not_null}"))
        if table in NOTE_TABLES:
            cols.append(Column("note", "TEXT"))
        if table in LANGUAGE_TABLES:
            cols.append(Column("language", _TEXT_NOT_NULL))
        table_columns[table] = cols
    return table_columns


def entity_types(terms: _Terms, classes: Any) -> dict[str, list[str]]:
    """The types of each table that holds the instances of subclasses as well as its own.

    A subclass has no table of its own: its instances are rows of its superclass's table, and
    that table's ``type`` column names the most specific class of each row.

    Args:
        terms: The ontology's own terms.
        classes: The ontology's classes that become tables or types.

    Returns:
        For each superclass's table, its own name and the name of each subclass, sorted: for
        ``content_descriptor``, ``content_descriptor``, ``phoneme`` and ``word_list``.
    """
    types: dict[str, set[str]] = {}
    for cls in classes:
        parent = terms.superclass(cls)
        if parent is None:
            continue
        table = _table_of(parent)
        types.setdefault(table, {table}).add(_table_of(cls))
    return {table: sorted(names) for table, names in sorted(types.items())}


def _add_type_columns(types: dict[str, list[str]], table_columns: dict[str, list[Column]]) -> None:
    """A ``type`` column after ``name`` in each table that holds the instances of subclasses."""
    for table, names in types.items():
        allowed = ", ".join(f"'{name}'" for name in names)
        table_columns[table].insert(3, Column("type", f"TEXT NOT NULL CHECK (type IN ({allowed}))"))


def _add_language_columns(table_columns: dict[str, list[Column]]) -> None:
    """A column for each language of each text held once in each language.

    The columns follow the English column if the table has one, such as ``name_fr`` after
    ``name``, and end the table otherwise, such as ``graphemes_fr``.
    """
    for table, column in LANGUAGE_COLUMNS:
        columns = table_columns[table]
        names = [c.name for c in columns]
        at = names.index(column) + 1 if column in names else len(columns)
        columns[at:at] = [Column(f"{column}_{language}", "TEXT") for language in LANGUAGES]


def _add_data_property_columns(
    terms: _Terms,
    onto: Any,
    table_columns: dict[str, list[Column]],
    xsd_map: dict[str, str],
) -> None:
    """Append data-property columns to the appropriate tables."""
    for prop in terms.properties(onto.data_properties()):
        prop_name = local_name(prop.iri)
        if prop_name in SKIP_PROPS:
            continue
        col_name = snake_case(prop_name)
        sql_t = _sql_type_for(prop.range, xsd_map)
        not_null = _not_null_suffix(col_name)
        for cls in terms.domain_classes(prop):
            table = _table_of(cls)
            if table not in table_columns:
                continue
            existing = {c.name for c in table_columns[table]}
            if col_name not in existing:
                table_columns[table].append(Column(col_name, f"{sql_t}{not_null}"))


def _add_foreign_key(table_columns: dict[str, list[Column]], table: str, ref_table: str) -> None:
    """Give ``table`` a foreign key to ``ref_table``, unless it has one.

    The column is ``{ref_table}_id``: required unless :data:`NULLABLE_FK_COLS` lists it, and
    unique if :data:`UNIQUE_FK_COLS` does.
    """
    fk_col = f"{ref_table}_id"
    columns = table_columns[table]
    if fk_col in {column.name for column in columns}:
        return
    not_null = "" if (table, fk_col) in NULLABLE_FK_COLS else "NOT NULL "
    unique = "UNIQUE " if (table, fk_col) in UNIQUE_FK_COLS else ""
    definition = f"INTEGER {not_null}{unique}REFERENCES {ref_table}(id) ON DELETE RESTRICT"
    columns.append(Column(fk_col, definition))


def _handle_inverse_fk(
    dom: list[Any],
    rng: list[Any],
    table_columns: dict[str, list[Column]],
) -> None:
    """Add FK on the child (range) table for inverse-direction properties."""
    for rng_cls, dom_cls in product(rng, dom):
        if _table_of(rng_cls) in table_columns:
            _add_foreign_key(table_columns, _table_of(rng_cls), _table_of(dom_cls))


def _handle_m2m(
    dom: list[Any],
    rng: list[Any],
    junction_tables: list[JunctionTable],
) -> None:
    """Collect junction table definitions for many-to-many properties."""
    for dom_cls in dom:
        src = _table_of(dom_cls)
        for rng_cls in rng:
            tgt = _table_of(rng_cls)
            junction_tables.append(
                JunctionTable(
                    name=f"{src}_{tgt}",
                    col_a=f"{src}_id",
                    ref_a=src,
                    col_b=f"{tgt}_id",
                    ref_b=tgt,
                )
            )


def _handle_direct_fk(
    dom: list[Any],
    rng: list[Any],
    table_columns: dict[str, list[Column]],
) -> None:
    """Add FK on the domain table for direct-direction properties."""
    for dom_cls, rng_cls in product(dom, rng):
        if _table_of(dom_cls) in table_columns:
            _add_foreign_key(table_columns, _table_of(dom_cls), _table_of(rng_cls))


class SchemaError(ValueError):
    """The ontology holds a term the SQL schema does not say how to map."""


def _add_object_property_relations(
    terms: _Terms,
    onto: Any,
    table_columns: dict[str, list[Column]],
) -> list[JunctionTable]:
    """Add FK columns and collect junction tables from object properties.

    Raises:
        SchemaError: An object property is in none of the lists that say how it is mapped.
    """
    junction_tables: list[JunctionTable] = []

    for prop in terms.properties(onto.object_properties()):
        prop_name = local_name(prop.iri)
        if prop_name in SKIP_PROPS:
            continue

        dom = terms.domain_classes(prop)
        rng = terms.range_classes(prop)
        if not dom or not rng:
            continue

        if prop_name in INVERSE_FK_PROPS:
            _handle_inverse_fk(dom, rng, table_columns)
        elif prop_name in M2M_PROPS:
            _handle_m2m(dom, rng, junction_tables)
        elif prop_name in DIRECT_FK_PROPS:
            _handle_direct_fk(dom, rng, table_columns)
        else:
            raise SchemaError(
                f"the ontology's object property {prop_name} is in none of the lists that say "
                "how it becomes columns or tables (INVERSE_FK_PROPS, M2M_PROPS, "
                "DIRECT_FK_PROPS, SKIP_PROPS); add it to one"
            )

    return sorted(junction_tables, key=lambda jt: jt.name)


def _add_skos_fk_columns(table_columns: dict[str, list[Column]]) -> None:
    """Add SKOS broader-hierarchy and concept-scheme FK columns, required unless listed nullable."""
    parents = SKOS_BROADER_MAP | {child: (parent,) for child, parent in SKOS_SCHEME_MAP.items()}
    for child_table, parent_tables in parents.items():
        if child_table in table_columns:
            for parent_table in parent_tables:
                _add_foreign_key(table_columns, child_table, parent_table)


def _references(cols: list[Column]) -> set[str]:
    """The tables that ``cols`` refer to by foreign key."""
    return {m.group(1) for c in cols for m in re.finditer(r"REFERENCES (\w+)\(", c.definition)}


def _dependency_order(table_columns: dict[str, list[Column]]) -> list[str]:
    """The tables in an order where each comes after the tables it refers to.

    Among tables ready at the same time the order is alphabetical, so it is always the same.

    Raises:
        SchemaError: The foreign keys form a cycle, so no order runs.
    """
    pending = {t: _references(cols) & set(table_columns) - {t} for t, cols in table_columns.items()}
    ordered: list[str] = []
    while pending:
        ready = sorted(t for t, refs in pending.items() if not refs - set(ordered))
        if not ready:
            raise SchemaError(f"foreign keys form a cycle among {sorted(pending)}")
        ordered.append(ready[0])
        del pending[ready[0]]
    return ordered


def _exactly_one_check(columns: tuple[str, ...]) -> str:
    """A CHECK that exactly one of ``columns`` is set, in SQL both dialects run."""
    match columns:
        case (a, b):
            return f"CHECK (({a} IS NULL) <> ({b} IS NULL))"
    counts = " + ".join(f"(CASE WHEN {c} IS NULL THEN 0 ELSE 1 END)" for c in columns)
    return f"CHECK ({counts} = 1)"


def _render_ddl(
    table_columns: dict[str, list[Column]],
    junction_tables: list[JunctionTable],
    dialect: str,
) -> str:
    """Render the full DDL string from collected tables and junction tables."""
    lines = [
        "-- SQL schema generated from the national curriculum in England (2028) ontology",
        f"-- Dialect: {dialect}",
        "",
    ]

    for table in _dependency_order(table_columns):
        cols = table_columns[table]
        parts = [c.render() for c in cols]
        if table in EXACTLY_ONE_PARENT:
            parts.append(_exactly_one_check(EXACTLY_ONE_PARENT[table]))
        formatted = ",\n  ".join(parts)
        lines.append(f"CREATE TABLE {table} (\n  {formatted}\n);\n")

    lines.extend(
        f"CREATE TABLE {jt.name} (\n"
        f"  {jt.col_a} INTEGER NOT NULL REFERENCES {jt.ref_a}(id) ON DELETE RESTRICT,\n"
        f"  {jt.col_b} INTEGER NOT NULL REFERENCES {jt.ref_b}(id) ON DELETE RESTRICT,\n"
        f"  PRIMARY KEY ({jt.col_a}, {jt.col_b})\n"
        f");\n"
        for jt in junction_tables
    )

    return "\n".join(lines)


def generate_ddl(ontology_path: str | Path, dialect: str = "postgres") -> str:
    """The SQL schema of an ontology.

    Args:
        ontology_path: The ontology file.
        dialect: ``"postgres"`` or ``"sqlite"``.

    Returns:
        The DDL, every table after the tables its foreign keys refer to.

    Raises:
        SchemaError: The ontology holds a term the schema does not say how to map, or its
            foreign keys form a cycle.
    """
    terms = _Terms(str(natcurric_namespace(Path(ontology_path))))
    onto = load_ontology(Path(ontology_path))
    pk = "SERIAL PRIMARY KEY" if dialect == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    classes = sorted(
        [c for c in onto.classes() if terms.owns(c) and local_name(c.iri) not in SKIP_CLASSES],
        key=lambda c: c.iri,
    )
    table_columns = _init_table_columns([c for c in classes if terms.superclass(c) is None], pk)
    _add_data_property_columns(terms, onto, table_columns, _XSD_SQL_BASE)
    junction_tables = _add_object_property_relations(terms, onto, table_columns)
    _add_skos_fk_columns(table_columns)
    _add_type_columns(entity_types(terms, classes), table_columns)
    _add_language_columns(table_columns)
    return _render_ddl(table_columns, junction_tables, dialect)


def main(argv: list[str] | None = None) -> int:
    """Write the SQL schema of the ontology to a file or to the standard output.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 1 if the ontology file is missing, declares no namespace, holds a term
        the schema does not say how to map, or its foreign keys form a cycle.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Generate the SQL schema of the national curriculum in England (2028) ontology"
    )
    parser.add_argument("--ontology", type=Path, default=ONTOLOGY_FILE, help="the ontology file")
    parser.add_argument(
        "--dialect",
        choices=["postgres", "sqlite"],
        default="postgres",
        help="the SQL dialect (default: postgres)",
    )
    parser.add_argument("-o", "--output", type=Path, help="the output file (default: stdout)")
    args = parser.parse_args(argv)
    if not args.ontology.is_file():
        print(f"Error: ontology file not found: {args.ontology}", file=sys.stderr)
        return 1
    try:
        ddl = generate_ddl(args.ontology, args.dialect)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.output:
        args.output.write_text(ddl, encoding="utf-8")
        log.info("Schema written to %s", args.output)
    else:
        print(ddl)
    return 0


if __name__ == "__main__":
    sys.exit(main())
