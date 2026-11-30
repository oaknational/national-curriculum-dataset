#!/usr/bin/env python3
"""load_rdf_to_sqlite.py: load the 2028 dataset into a SQLite database.

Parse the ontology and the 2028 dataset TTL files, then create and populate a SQLite
database using national-curriculum-schema-sqlite.sql. Used by build_static_data.sh
to generate the .sqlite distribution artifact, and can also be run directly.

Usage:
    uv run scripts/load_rdf_to_sqlite.py
    uv run scripts/load_rdf_to_sqlite.py --db my-output.sqlite
    uv run scripts/load_rdf_to_sqlite.py --schema <schema-sqlite.sql>
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from dataset_helpers import DATASET, REPO_ROOT, file_prefix
from rdf_loader import SQLiteAdapter, load_data, print_counts, read_dataset

log = logging.getLogger(__name__)

SCHEMA_HINT = "write one with scripts/generate_sql_schema.py --dialect sqlite, or give --schema"
"""How to get a schema, for a user who runs the loader without one."""
SQLITE_HEADER = b"SQLite format 3\x00"
"""The bytes every SQLite database file starts with."""


def replaceable(db_path: Path) -> bool:
    """Whether the loader may replace what is at ``db_path``, so a mistyped path loses nothing.

    Args:
        db_path: The database file to create.

    Returns:
        True if there is nothing there, or an empty file, or a SQLite database; false for a
        folder or any other file.
    """
    if not db_path.exists():
        return True
    if not db_path.is_file():
        return False
    with db_path.open("rb") as file:
        start = file.read(len(SQLITE_HEADER))
    return start in {b"", SQLITE_HEADER}


def not_replaced(db_path: Path) -> str:
    """The message for a ``--db`` the loader will not replace.

    Args:
        db_path: The database file to create.

    Returns:
        The message, which names the path and says what to give instead.
    """
    return (
        f"{db_path} is not a SQLite database, so it is not replaced; "
        "give --db a new file or a SQLite database"
    )


def create_database(db_path: Path, schema_path: Path) -> sqlite3.Connection:
    """Create a fresh SQLite database from the schema DDL, replacing any database there.

    The schema is read before anything is replaced, and only an empty file or a SQLite
    database is replaced.

    Args:
        db_path: The database file to create.
        schema_path: The SQLite schema file.

    Returns:
        An open connection to the database, with foreign keys enforced.

    Raises:
        FileExistsError: Something other than a SQLite database is at ``db_path``.
        OSError: The schema cannot be read, or the file there cannot be replaced.
        sqlite3.Error: The database cannot be created, or the schema does not run in SQLite;
            the connection is closed.
    """
    ddl = schema_path.read_text(encoding="utf-8")
    if not replaceable(db_path):
        raise FileExistsError(not_replaced(db_path))
    db_path.unlink(missing_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(ddl)  # NOSONAR
    except sqlite3.Error:
        conn.close()
        raise
    return conn


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """The command-line arguments, with the default of each path filled in.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The arguments: ``schema``, ``db`` and ``data``.
    """
    parser = argparse.ArgumentParser(description="Load RDF curriculum data into SQLite")
    parser.add_argument(
        "--schema",
        type=Path,
        default=REPO_ROOT / "distributions" / DATASET / "national-curriculum-schema-sqlite.sql",
        help="the SQLite schema file"
        f" (default: <repo>/distributions/{DATASET}/national-curriculum-schema-sqlite.sql)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=REPO_ROOT / f"{file_prefix(DATASET)}.sqlite",
        help=f"the SQLite database to write (default: <repo>/{file_prefix(DATASET)}.sqlite)",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=None,
        help="a Turtle file holding the ontology and the data, such as a release's "
        f"{file_prefix(DATASET)}.ttl "
        "(default: this repository's ontology and data)",
    )
    return parser.parse_args(argv)


def problem_with_paths(args: argparse.Namespace) -> str | None:
    """Why the files the arguments name cannot be used, or ``None`` if they can.

    Args:
        args: The arguments, as :func:`parse_args` gives them.

    Returns:
        The problem, as an error message.
    """
    if not args.schema.is_file():
        return f"schema file not found: {args.schema}; {SCHEMA_HINT}"
    if args.data is not None and not args.data.is_file():
        return f"data file not found: {args.data}"
    if not args.db.parent.is_dir():
        return f"the folder for the database does not exist: {args.db.parent}"
    if not replaceable(args.db):
        return not_replaced(args.db)
    return None


def main(argv: list[str] | None = None) -> int:
    """Load the ontology and the data into SQLite.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 1 if a file the arguments name cannot be used, the schema does not run,
        or the data does not load.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    if problem := problem_with_paths(args):
        print(f"Error: {problem}", file=sys.stderr)
        return 1

    log.info("Dataset: %s", DATASET)
    log.info("Schema:  %s", args.schema)
    log.info("Output:  %s", args.db)

    graph = read_dataset(args.data)
    try:
        conn = create_database(args.db, args.schema)
    except sqlite3.Error as exc:
        print(f"Error: the schema did not run in SQLite: {exc}", file=sys.stderr)
        return 1
    adapter = SQLiteAdapter()
    with closing(conn):
        cur = conn.cursor()
        try:
            load_data(graph, cur, adapter)
            conn.commit()
        except sqlite3.Error as exc:
            print(
                f"Error: the data did not load into {args.db}, whose tables are left empty: {exc}",
                file=sys.stderr,
            )
            return 1
        print_counts(cur, adapter)

    log.info("Done. Database written to %s", args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
