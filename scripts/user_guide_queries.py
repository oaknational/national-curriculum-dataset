#!/usr/bin/env python3
"""user_guide_queries.py: run every SPARQL query of the user guide on a Turtle file of the data.

Reads the queries from the sparql code blocks of docs/user-guide/, adds the prefixes the guide
asks users to add, and runs each on the file. A query must return the number of rows the guide
gives for it: just before the query ("Expected result: **no rows**", "returns **11 known
rows**"), or just after it ("Sample output (13 rows):"). A query the guide gives no number for
must return at least one row, and an ASK query must be true. Each row of a sample output must
be a row the query returns: an identifier or a number exactly, a text exactly or, where the
sample shortens it, its start followed by "…".

Prints each query that does not, and exits 1 if there is any.

Usage:
  python scripts/user_guide_queries.py --data national-curriculum-2028.ttl
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from rdflib import Graph
from rdflib.query import Result, ResultRow

from dataset_helpers import REPO_ROOT

USER_GUIDE = REPO_ROOT / "docs" / "user-guide"
BLOCK = re.compile(r"^```sparql\n(.*?)^```", re.MULTILINE | re.DOTALL)
EXPECTED = re.compile(r"(?:Expected result:|returns) \*\*(no|\d+)(?: known)? rows?\*\*")
SAMPLE = re.compile(r"Sample output \((\d+) rows?")
SAMPLE_BLOCK = re.compile(r"^```text\n(.*?)^```", re.MULTILINE | re.DOTALL)
PREFIX_LINE = re.compile(r"^PREFIX (\w*): <([^>]+)>", re.MULTILINE)
ELLIPSIS = "\N{HORIZONTAL ELLIPSIS}"
QUERY_FORM = re.compile(r"^\s*(SELECT|ASK|CONSTRUCT|DESCRIBE)\b", re.MULTILINE)


@dataclass(frozen=True)
class Example:
    """One query of the user guide, with the number of rows the guide gives for it."""

    file: str
    """The name of the guide's file."""
    line: int
    """The line of the file the query's block starts on."""
    query: str
    """The query, without the prefixes."""
    expected_rows: int | None
    """The number of rows the guide gives, or ``None`` for at least one."""
    sample: tuple[tuple[str, ...], ...] = ()
    """The sample output after the query: its header, then each row it shows, as cells."""

    @property
    def id(self) -> str:
        """Where the query is: ``{file}:{line}``."""
        return f"{self.file}:{self.line}"


def shared_prefixes(guide: Path = USER_GUIDE) -> str:
    """The prefixes the guide asks users to add to every query, from sparql-examples.md.

    Args:
        guide: The user guide's folder.

    Returns:
        The first sparql code block of sparql-examples.md that starts with ``PREFIX``.

    Raises:
        OSError: sparql-examples.md cannot be read.
        ValueError: It has no sparql code block that starts with ``PREFIX``.
    """
    page = guide / "sparql-examples.md"
    text = page.read_text(encoding="utf-8")
    blocks = (m.group(1) for m in BLOCK.finditer(text) if m.group(1).startswith("PREFIX"))
    if (prefixes := next(blocks, None)) is None:
        raise ValueError(f"{page} has no sparql code block of the prefixes to add to every query")
    return prefixes


def expected_rows(before: str, after: str) -> int | None:
    """The number of rows the guide gives for a query, from the text around its block.

    Args:
        before: The text between the previous block and the query's.
        after: The text between the query's block and the next.

    Returns:
        The number stated before the query, else the number of the sample output after it,
        else ``None``.
    """
    stated = EXPECTED.findall(before)
    if stated:
        return 0 if stated[-1] == "no" else int(stated[-1])
    sample = SAMPLE.search(after)
    return int(sample[1]) if sample else None


def sample_output(after: str) -> tuple[tuple[str, ...], ...]:
    """The sample output the guide gives after a query, as rows of cells.

    Args:
        after: The text between the query's block and the next.

    Returns:
        The header, then each row the sample shows, without the line under the header and the
        rows that only mark rows left out; empty if the guide gives no sample output.
    """
    if not SAMPLE.search(after):
        return ()
    block = SAMPLE_BLOCK.search(after)
    if block is None:
        return ()
    lines = [line for line in block[1].splitlines() if line.strip()]
    return tuple(
        tuple(cell.strip() for cell in line.split("|"))
        for index, line in enumerate(lines)
        if index != 1 and line.strip() != ELLIPSIS
    )


def shown(value: object, prefixes: dict[str, str]) -> str:
    """A value of a query's result as the guide shows it: an IRI by its prefixed name.

    Args:
        value: The value.
        prefixes: Each prefix the guide declares, by namespace.

    Returns:
        The prefixed name of an IRI in a declared namespace, else the value as text.
    """
    text = "" if value is None else str(value)
    for namespace, prefix in prefixes.items():
        if text.startswith(namespace) and "/" not in text[len(namespace) :]:
            return f"{prefix}:{text[len(namespace) :]}"
    return text


def cell_matches(cell: str, value: str) -> bool:
    """Whether a cell of a sample output shows a value: exactly, or the start of a text and "…".

    Args:
        cell: The cell, as the guide shows it.
        value: The value, as ``shown`` gives it.

    Returns:
        True if the cell is the value, or the start of a text that is not an identifier or a
        number, followed by "…".
    """
    if cell == value or cell == " ".join(value.split()):
        return True
    if not cell.endswith(ELLIPSIS):
        return False
    cell = cell.removesuffix(ELLIPSIS).rstrip()
    shortened = not (":" in value.split(" ", 1)[0] or value.replace(".", "", 1).isdigit())
    flat = " ".join(value.split())
    return shortened and bool(cell) and (value.startswith(cell) or flat.startswith(cell))


def sample_problem(example: Example, variables: list[str], rows: list[list[str]]) -> str | None:
    """Why a sample output does not show rows of the query's result, or ``None``.

    Args:
        example: The query, with its sample output.
        variables: The names of the result's columns.
        rows: The result's rows, each value as ``shown`` gives it.

    Returns:
        A line naming the query and the first row of the sample it does not return, or
        ``None``.
    """
    header, *sample_rows = example.sample
    if any(name not in variables for name in header):
        return f"{example.id}: the sample's columns {list(header)} are not {variables}"
    columns = [variables.index(name) for name in header]
    for sample_row in sample_rows:
        if not any(
            all(
                cell_matches(cell, row[column])
                for cell, column in zip(sample_row, columns, strict=False)
            )
            for row in rows
        ):
            return f"{example.id}: the query returns no row {' | '.join(sample_row)}"
    return None


def examples(guide: Path = USER_GUIDE) -> list[Example]:
    """Every query of the guide, in the order of its files and lines.

    Args:
        guide: The user guide's folder.

    Returns:
        Each query, where it is, and the number of rows the guide gives for it.
    """
    found = []
    for path in sorted(guide.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        blocks = list(BLOCK.finditer(text))
        for index, block in enumerate(blocks):
            if not QUERY_FORM.search(block[1]):
                continue
            before = text[blocks[index - 1].end() if index else 0 : block.start()]
            after = text[
                block.end() : blocks[index + 1].start() if index + 1 < len(blocks) else None
            ]
            line = text.count("\n", 0, block.start()) + 1
            found.append(
                Example(
                    path.name,
                    line,
                    block[1],
                    expected_rows(before, after),
                    sample_output(after),
                )
            )
    return found


def problem(graph: Graph, example: Example, prefixes: str) -> str | None:
    """Why the query does not return what the guide says, or ``None`` if it does.

    Args:
        graph: The data.
        example: The query.
        prefixes: The prefixes to add to the query.

    Returns:
        A line naming the query and what it returned, or ``None``.
    """
    result = graph.query(prefixes + example.query)
    if result.type == "ASK":
        return None if result.askAnswer else f"{example.id}: the ASK query is false"
    found = list(result)
    rows = len(found)
    if example.expected_rows is None:
        return None if rows else f"{example.id}: no rows"
    if rows != example.expected_rows:
        return f"{example.id}: {rows} rows, but the guide gives {example.expected_rows}"
    return _shown_sample_problem(example, prefixes, result, found) if example.sample else None


def _shown_sample_problem(
    example: Example, prefixes: str, result: Result, found: Sequence[object]
) -> str | None:
    """Why the sample output does not show rows ``found``, with IRIs as the guide shows them."""
    declared = {
        namespace: prefix for prefix, namespace in PREFIX_LINE.findall(prefixes + example.query)
    }
    variables = [str(variable) for variable in result.vars or []]
    values = [
        [shown(value, declared) for value in row] for row in found if isinstance(row, ResultRow)
    ]
    return sample_problem(example, variables, values)


def main(argv: list[str] | None = None) -> int:
    """Run the user guide's queries on the data, and print each problem.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 if every query returns what the guide says, 1 if not, or if the
        data or the guide cannot be read, or the guide has no queries.
    """
    parser = argparse.ArgumentParser(description="Run the user guide's queries on the data.")
    parser.add_argument("--data", type=Path, required=True, help="a Turtle file of the data")
    parser.add_argument("--guide", type=Path, default=USER_GUIDE, help="the user guide's folder")
    args = parser.parse_args(argv)
    if not args.data.is_file():
        print(f"Error: data file not found: {args.data}", file=sys.stderr)
        return 1
    try:
        prefixes = shared_prefixes(args.guide)
    except (OSError, ValueError) as exc:
        print(f"Error: the user guide's queries cannot be read: {exc}", file=sys.stderr)
        return 1
    graph = Graph().parse(args.data, format="turtle")
    queries = examples(args.guide)
    if not queries:
        print(f"Error: the user guide in {args.guide} has no queries to run", file=sys.stderr)
        return 1
    found = [p for p in (problem(graph, e, prefixes) for e in queries) if p is not None]
    for line in found:
        print(f"  - {line}")
    if found:
        print(f"Failed: {len(found)} of {len(queries)} queries.")
    elif len(queries) == 1:
        print("Passed: the one query of the user guide.")
    else:
        print(f"Passed: all {len(queries)} queries of the user guide.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
