#!/usr/bin/env python3
"""load_rdf_to_postgres.py: load the 2028 dataset into a PostgreSQL database.

Parse the ontology and the 2028 dataset TTL files, then create and populate a PostgreSQL
database using national-curriculum-schema-postgres.sql. Intended for end users
who want to load the curriculum data into their own PostgreSQL server.

Usage:
    uv run scripts/load_rdf_to_postgres.py
    uv run scripts/load_rdf_to_postgres.py --dsn "postgresql://{user}@localhost:5432/curriculum"
    uv run scripts/load_rdf_to_postgres.py --schema <schema-postgres.sql>

Without --dsn, the connection comes from the standard PostgreSQL environment variables
(PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD) and files (.pgpass, pg_service.conf).
Keep the password in PGPASSWORD or .pgpass rather than in --dsn: other users of the computer
can see the arguments a command was run with, and the shell keeps them in its history.

Each run drops and recreates the tables the schema creates; other tables are left alone.
The password is never logged.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from dataset_helpers import DATASET, REPO_ROOT, file_prefix
from rdf_loader import PostgresAdapter, load_data, print_counts, read_dataset

log = logging.getLogger(__name__)

_CREATE_TABLE = re.compile(r"^CREATE TABLE (\w+) \(", re.MULTILINE)

SCHEMA_HINT = "write one with scripts/generate_sql_schema.py --dialect postgres, or give --schema"
"""How to get a schema, for a user who runs the loader without one."""


def redacted(dsn: str) -> str:
    """A connection string with its password left out, safe to log.

    Args:
        dsn: A PostgreSQL connection string, as a URL or as key=value pairs.

    Returns:
        The connection string without its password.
    """
    settings = conninfo_to_dict(dsn)
    settings.pop("password", None)
    return make_conninfo("", **settings)


def schema_tables(ddl: str) -> list[str]:
    """The tables a schema creates, in the order it creates them.

    Args:
        ddl: The schema's SQL.

    Returns:
        The name of each table in a ``CREATE TABLE`` statement.
    """
    return _CREATE_TABLE.findall(ddl)


def create_schema(conn: psycopg.Connection, schema_path: Path) -> None:
    """Drop the schema's tables if they exist, then create them, in one transaction.

    Only the tables the schema creates are dropped, with whatever depends on them (``CASCADE``);
    every other table in the database is left alone. The DDL lists each table after the tables
    it refers to, so it runs as it is.

    Args:
        conn: The database to load into.
        schema_path: The PostgreSQL schema.

    Raises:
        OSError: The schema cannot be read.
        ValueError: The schema has no ``CREATE TABLE`` statement whose table can be named, so
            no statement is sent.
        psycopg.Error: The database refuses a statement of the schema; nothing is changed.
    """
    ddl = schema_path.read_text(encoding="utf-8")
    names = schema_tables(ddl)
    if not names:
        raise ValueError(
            f"{schema_path} has no 'CREATE TABLE {{name}} (' statement, so the loader cannot "
            "tell which tables to replace"
        )
    tables = sql.SQL(", ").join(sql.Identifier(name) for name in names)
    with conn.cursor() as cur:
        cur.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(tables))
        cur.execute(ddl)
    conn.commit()


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """The command-line arguments, with the default schema filled in.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The arguments: ``schema``, ``dsn`` and ``data``.
    """
    parser = argparse.ArgumentParser(description="Load RDF curriculum data into PostgreSQL")
    parser.add_argument(
        "--schema",
        type=Path,
        default=REPO_ROOT / "distributions" / DATASET / "national-curriculum-schema-postgres.sql",
        help="the PostgreSQL schema file"
        f" (default: <repo>/distributions/{DATASET}/national-curriculum-schema-postgres.sql)",
    )
    parser.add_argument(
        "--dsn",
        default=None,
        help="the PostgreSQL connection string; keep the password in PGPASSWORD or .pgpass"
        " (default: the PG* environment variables)",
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


def problem_with_arguments(args: argparse.Namespace) -> str | None:
    """Why the arguments cannot be used, or ``None`` if they can.

    A connection string that is not valid is never repeated, as it may hold a password.

    Args:
        args: The arguments, as :func:`parse_args` gives them.

    Returns:
        The problem, as an error message.
    """
    if not args.schema.is_file():
        return f"schema file not found: {args.schema}; {SCHEMA_HINT}"
    if args.data is not None and not args.data.is_file():
        return f"data file not found: {args.data}"
    if args.dsn:
        try:
            conninfo_to_dict(args.dsn)
        except psycopg.ProgrammingError:
            return (
                "the connection string given with --dsn is not valid; write it as "
                "postgresql://{user}@{host}:{port}/{database}"
            )
    return None


def main(argv: list[str] | None = None) -> int:
    """Load the ontology and the data into PostgreSQL.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 1 if a file is missing, the connection string is not valid, the
        database cannot be reached, the schema does not run, or the data does not load.
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    if problem := problem_with_arguments(args):
        print(f"Error: {problem}", file=sys.stderr)
        return 1

    log.info("Dataset: %s", DATASET)
    log.info("Schema:  %s", args.schema)
    log.info("DSN:     %s", redacted(args.dsn) if args.dsn else "(from PG* environment variables)")

    graph = read_dataset(args.data)
    try:
        conn = psycopg.connect(args.dsn or "")
    except psycopg.OperationalError as exc:
        print(f"Error: cannot connect to PostgreSQL: {exc}", file=sys.stderr)
        return 1
    adapter = PostgresAdapter()
    with closing(conn):
        try:
            create_schema(conn, args.schema)
        except (psycopg.Error, ValueError) as exc:
            print(f"Error: the schema did not run, so nothing was changed: {exc}", file=sys.stderr)
            return 1
        with conn.cursor() as cur:
            try:
                load_data(graph, cur, adapter)
                conn.commit()
            except psycopg.Error as exc:
                print(
                    f"Error: the data did not load, so the schema's tables are left empty: {exc}",
                    file=sys.stderr,
                )
                return 1
            print_counts(cur, adapter)

    log.info("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
