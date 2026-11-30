#!/usr/bin/env python3
"""check_downloaded_release.py: use a downloaded release as a data user would, and check it.

Run from the repository's root, at the release's tag, on a folder holding the files of the
GitHub release (checked against checksums-sha256.txt first). It:

1. runs every query of the user guide on the release's Turtle file;
2. checks the release's SQLite database, then loads the release's Turtle file into a new SQLite
   database with the release's SQLite schema and checks that every table has the same number
   of rows;
3. with --postgres, loads the release's Turtle file into that PostgreSQL database with the
   release's PostgreSQL schema, and checks that every table has the same number of rows as in
   SQLite. Give it an empty database set aside for the check: the load drops and recreates
   every table the schema creates, with whatever depends on them, and any other table in the
   public schema fails the check.

Give --postgres the connection string without its password, and keep the password in
PGPASSWORD or .pgpass: other users of the computer can see the arguments a command was run
with, and your shell keeps them in its history. If the connection string holds a password, the
check warns, and gives the password to the loader in PGPASSWORD, never on its command line. The
password is never printed.

Prints the result of each step, and exits 1 if any fails.

Usage:
  python scripts/check_downloaded_release.py --dir release [--postgres postgresql:///curriculum]
"""

import argparse
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from rdflib import Graph

from dataset_helpers import REPO_ROOT, file_prefix, open_read_only
from user_guide_queries import examples, problem, shared_prefixes

PREFIX = file_prefix()
"""The start of the names of the dataset's own release files, such as its Turtle file."""
SQLITE_SCHEMA = "national-curriculum-schema-sqlite.sql"
"""The release's SQLite schema."""
POSTGRES_SCHEMA = "national-curriculum-schema-postgres.sql"
"""The release's PostgreSQL schema."""
CONNECTION_STRING_WARNING = (
    "Warning: the connection string given with --postgres holds a password; keep the password "
    "in PGPASSWORD or .pgpass instead, as other users of the computer can see the arguments a "
    "command was run with"
)
"""The warning for a connection string that holds a password. It never repeats the string."""


def sqlite_counts(database: Path) -> dict[str, int]:
    """The number of rows of each table of a SQLite database, by table name.

    Args:
        database: The database file.

    Returns:
        The number of rows of each table, SQLite's own tables left out, by table name.

    Raises:
        sqlite3.DatabaseError: The file cannot be opened or is not a SQLite database.
    """
    connection = open_read_only(database)
    try:
        query = "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        names = [row[0] for row in connection.execute(query)]
        return {
            name: connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            for name in sorted(names)
        }
    finally:
        connection.close()


def postgres_counts(dsn: str) -> dict[str, int]:
    """The number of rows of each table in the ``public`` schema of a PostgreSQL database.

    Args:
        dsn: The database's connection string.

    Returns:
        The number of rows of each table, by table name.
    """
    with psycopg.connect(dsn) as connection:
        query = (
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        )
        names = [str(row[0]) for row in connection.execute(query)]
        counts = {}
        for name in sorted(names):
            row = connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()
            counts[name] = int(row[0]) if row else 0
        return counts


def differences(expected: dict[str, int], found: dict[str, int], where: str) -> list[str]:
    """The tables whose rows differ between two databases, or that are in only one of them.

    Args:
        expected: The number of rows each table should have, by table name.
        found: The number of rows each table has, by table name.
        where: The database the rows were found in, which each problem names.

    Returns:
        One problem for each table with another number of rows, for each table that is missing,
        and for each table that should not be there.
    """
    return [
        f"{where}: table {name} is missing"
        if name not in found
        else f"{where}: table {name} has {found[name]} rows, not {count}"
        for name, count in expected.items()
        if found.get(name) != count
    ] + [f"{where}: table {name} should not be there" for name in found if name not in expected]


def check_queries(release: Path) -> list[str]:
    """Problems with the user guide's queries on the release's Turtle file.

    Args:
        release: The folder of the release's files.

    Returns:
        One problem for each query that does not return what the guide says; one if the Turtle
        file is missing or the guide cannot be read.
    """
    turtle = release / f"{PREFIX}.ttl"
    if not turtle.is_file():
        return [f"the Turtle file {turtle.name} is missing"]
    try:
        prefixes = shared_prefixes()
    except (OSError, ValueError) as exc:
        return [f"the user guide's queries cannot be read: {exc}"]
    graph = Graph().parse(turtle, format="turtle")
    return [p for p in (problem(graph, e, prefixes) for e in examples()) if p is not None]


def without_password(dsn: str) -> tuple[str, str | None]:
    """A PostgreSQL connection string without its password, and the password it held.

    Args:
        dsn: The connection string.

    Returns:
        The connection string without its password, and the password; or the connection string
        as it is, and ``None``, if it holds no password or is not valid, for the loader to refuse.
    """
    try:
        settings = conninfo_to_dict(dsn)
    except psycopg.ProgrammingError:
        return dsn, None
    if not settings.get("password"):
        return dsn, None
    password = str(settings.pop("password"))
    return make_conninfo("", **settings), password


def load(
    release: Path, script: str, schema: str, option: str, value: str, *, password: str | None = None
) -> bool:
    """Load the release's Turtle file with one of its schemas, as a data user would.

    The loader writes its progress and any error to the terminal. Each value is given with
    its option as ``--option=value``, so a value that starts with ``-`` is never read as an
    option.

    Args:
        release: The folder of the release's files.
        script: The loader, such as ``load_rdf_to_sqlite.py``.
        schema: The name of the release's schema file for the loader's database.
        option: The loader's option that says where to load, such as ``--db``.
        value: Where to load: the option's value.
        password: A database password, given to the loader in its environment as PGPASSWORD,
            so that it is never on the loader's command line.

    Returns:
        Whether the data loaded.
    """
    environment = None if password is None else {**os.environ, "PGPASSWORD": password}
    loaded = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / script),
         f"--data={release / f'{PREFIX}.ttl'}", f"--schema={release / schema}",
         f"{option}={value}"],
        check=False, cwd=REPO_ROOT, env=environment,
    )  # fmt: skip
    return loaded.returncode == 0


def not_loaded(database: str) -> str:
    """The problem when the release's Turtle file does not load into ``database``.

    Args:
        database: The database, such as ``SQLite``.

    Returns:
        The problem, which points to the loader's error.
    """
    return f"the release's Turtle file did not load into {database} with its schema: see above"


def missing_inputs(release: Path, schema: str) -> list[str]:
    """The files a load needs that the release lacks: its Turtle file and the schema.

    Args:
        release: The folder of the release's files.
        schema: The name of the release's schema file for the loader's database.

    Returns:
        One problem for each missing file, naming it.
    """
    needed = (("Turtle file", f"{PREFIX}.ttl"), ("schema", schema))
    return [
        f"the {kind} {name} is missing" for kind, name in needed if not (release / name).is_file()
    ]


def released_database(database: Path) -> tuple[list[str], dict[str, int]]:
    """The release's SQLite database's integrity problems, and its number of rows by table.

    The database is only read, never changed.

    Args:
        database: The release's SQLite database.

    Returns:
        A problem if the database fails SQLite's integrity check, and its rows by table.

    Raises:
        sqlite3.DatabaseError: The file is not a SQLite database.
    """
    connection = open_read_only(database)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
    finally:
        connection.close()
    problems = [] if integrity == ("ok",) else [f"{database.name}: integrity check {integrity}"]
    return problems, sqlite_counts(database)


def check_sqlite(release: Path, work: Path) -> tuple[list[str], dict[str, int] | None]:
    """Problems with the release's SQLite database, and its number of rows by table.

    The database must be there and sound, and loading the release's Turtle file with its
    SQLite schema must give the same number of rows in each table.

    Args:
        release: The folder of the release's files.
        work: An empty folder to load the data into.

    Returns:
        The problems found, and the number of rows of each table of the release's database;
        ``None`` for the rows if there is no database, or it is not one.
    """
    database = release / f"{PREFIX}.sqlite"
    if not database.is_file():
        return [f"the SQLite database {database.name} is missing"], None
    try:
        problems, released = released_database(database)
    except sqlite3.DatabaseError as exc:
        return [f"{database.name} is not a SQLite database that can be read: {exc}"], None
    if missing := missing_inputs(release, SQLITE_SCHEMA):
        return [*problems, *missing], released
    loaded = work / "loaded.sqlite"
    if not load(release, "load_rdf_to_sqlite.py", SQLITE_SCHEMA, "--db", str(loaded)):
        return [*problems, not_loaded("SQLite")], released
    problems += differences(released, sqlite_counts(loaded), "SQLite loaded from the schema")
    return problems, released


def check_postgres(release: Path, dsn: str, expected: dict[str, int]) -> list[str]:
    """Problems with the data loaded into PostgreSQL with the release's schema.

    The loader is given the connection string without its password, and the password in its
    environment; the rows are counted with the full connection string.

    Args:
        release: The folder of the release's files.
        dsn: The connection string of the PostgreSQL database to load into.
        expected: The number of rows each table should have, by table name.

    Returns:
        One problem for each table with another number of rows; one for each file the load
        needs that is missing, or one if the data does not load.
    """
    if missing := missing_inputs(release, POSTGRES_SCHEMA):
        return missing
    loader_dsn, password = without_password(dsn)
    if not load(
        release, "load_rdf_to_postgres.py", POSTGRES_SCHEMA, "--dsn", loader_dsn, password=password
    ):
        return [not_loaded("PostgreSQL")]
    return differences(expected, postgres_counts(dsn), "PostgreSQL")


def main(argv: list[str] | None = None) -> int:
    """Use a downloaded release as a data user would, and print each check's result.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 if every check passes, 1 if not.
    """
    parser = argparse.ArgumentParser(description="Use a downloaded release, and check it.")
    parser.add_argument("--dir", type=Path, required=True, help="the release's downloaded files")
    parser.add_argument(
        "--postgres",
        metavar="DSN",
        help="an empty PostgreSQL database set aside for the check, to load the data into: the "
        "load drops and recreates the schema's tables; keep the password in PGPASSWORD or "
        ".pgpass, not in DSN",
    )
    args = parser.parse_args(argv)
    release: Path = args.dir
    if not release.is_dir():
        print(f"Error: {release} is not a directory", file=sys.stderr)
        return 1
    if args.postgres and without_password(args.postgres)[1] is not None:
        print(CONNECTION_STRING_WARNING, file=sys.stderr)
    with tempfile.TemporaryDirectory() as work:
        checks = {"The user guide's queries return what the guide says": check_queries(release)}
        sqlite_problems, counts = check_sqlite(release, Path(work))
        checks["The SQLite database is sound, and its schema loads the same rows"] = sqlite_problems
        if args.postgres:
            checks["The PostgreSQL schema loads the same rows"] = (
                check_postgres(release, args.postgres, counts)
                if counts is not None
                else ["there is no SQLite database to compare PostgreSQL's rows with"]
            )
    for check, problems in checks.items():
        print(f"{'Failed' if problems else 'Passed'}: {check}.")
        for line in problems:
            print(f"  - {line}")
    return 1 if any(checks.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
