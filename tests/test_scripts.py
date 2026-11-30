"""The published scripts work on this repository's data.

Run from the root folder with `uv run pytest`. The release workflow builds every release file
with the same scripts; these tests check that each script runs, and the loaders and the SQL
schemas on their own.
"""

import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = sorted(
    path.name
    for path in (ROOT / "scripts").glob("*.py")
    if 'if __name__ == "__main__":' in path.read_text(encoding="utf-8")
)
"""Every script that runs as a command, rather than being imported by the others."""


def run(script: str, *args: str | Path) -> None:
    """Run one of the scripts with ``args``, failing the test if it fails."""
    subprocess.run([sys.executable, ROOT / "scripts" / script, *map(str, args)], check=True)


def test_the_scripts_are_found() -> None:
    """The scripts are beside the tests, so the test of each script below runs."""
    assert "load_rdf_to_sqlite.py" in COMMANDS


@pytest.mark.parametrize("script", COMMANDS)
def test_each_script_shows_how_to_run_it(script: str) -> None:
    """Every script answers ``--help`` with its usage, so a data user can see how to run it."""
    shown = subprocess.run(
        [sys.executable, ROOT / "scripts" / script, "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert shown.stdout.startswith(f"usage: {script}")


@pytest.mark.parametrize("option", ["--help", "-h"])
def test_the_build_script_shows_how_to_run_it(option: str, tmp_path: Path) -> None:
    """The release build answers ``--help`` with its usage, from any folder, and builds nothing."""
    shown = subprocess.run(
        ["bash", ROOT / "scripts" / "build_static_data.sh", option],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert shown.stdout.startswith("Usage: scripts/build_static_data.sh")
    assert list(tmp_path.iterdir()) == []


def test_the_build_script_refuses_an_argument(tmp_path: Path) -> None:
    """The release build takes no options: an argument fails with its usage, and exit code 2."""
    refused = subprocess.run(
        ["bash", ROOT / "scripts" / "build_static_data.sh", "--output", "elsewhere"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 2
    assert refused.stderr.startswith("Usage: scripts/build_static_data.sh")
    assert list(tmp_path.iterdir()) == []


def test_the_postgres_schema_is_written(tmp_path: Path) -> None:
    """The schema script writes the tables of the PostgreSQL schema."""
    schema = tmp_path / "schema-postgres.sql"
    run("generate_sql_schema.py", "--dialect", "postgres", "-o", schema)
    assert "CREATE TABLE" in schema.read_text(encoding="utf-8")


def sqlite_state(database: Path) -> tuple[tuple[str, ...], set[str], dict[str, int]]:
    """A SQLite database's integrity check, its tables, and the rows of three of them.

    The database is opened read-only, so reading it never changes it.
    """
    with sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        tables = {
            name
            for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        counts = {
            "subject": "SELECT COUNT(*) FROM subject",
            "content_descriptor": "SELECT COUNT(*) FROM content_descriptor",
            "content_group": "SELECT COUNT(*) FROM content_group",
        }
        rows = {table: connection.execute(query).fetchone()[0] for table, query in counts.items()}
    connection.close()
    return integrity, tables, rows


def test_the_data_loads_into_sqlite_and_loading_again_replaces_it(tmp_path: Path) -> None:
    """The data loads into a sound SQLite database; loading it again gives the same database."""
    schema = tmp_path / "schema-sqlite.sql"
    database = tmp_path / "national-curriculum-2028.sqlite"
    run("generate_sql_schema.py", "--dialect", "sqlite", "-o", schema)

    run("load_rdf_to_sqlite.py", "--schema", schema, "--db", database)
    integrity, tables, rows = sqlite_state(database)
    run("load_rdf_to_sqlite.py", "--schema", schema, "--db", database)

    assert integrity == ("ok",)
    assert {"subject", "content_descriptor", "content_group"} <= tables
    assert [table for table, count in rows.items() if count == 0] == []
    assert sqlite_state(database) == (integrity, tables, rows)
