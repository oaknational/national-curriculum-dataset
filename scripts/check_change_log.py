#!/usr/bin/env python3
r"""check_change_log.py: check a release's change log against the data of two releases.

Reads the TriG file of two releases (each release has one, with one named graph per dataset
component) and the JSON change log of the later one, compares the two releases triple by
triple, and checks that the change log lists exactly the entities whose triples differ:

- every entity whose triples differ in a component is in one of that component's lists, and
  no other entity is;
- each entity is in the list that fits what happened to it: added, changed, withdrawn,
  reinstated, removed, moved in from another component or moved out to one;
- each changed or moved-in entity names exactly the properties whose values differ.

An entity is everything one component's graph says about one IRI. The file headers (each
graph's ``owl:Ontology`` nodes, with the release lines) are left out. An entity is withdrawn if
it is now marked ``owl:deprecated true`` in some component and was not before in any, and
reinstated the other way round.

The check does not use the code that writes the change log: it is a second, separate reading
of the same two releases. Prints each disagreement, and exits 1 if there is any.

Usage:
  python scripts/check_change_log.py --old national-curriculum-2028-0.1.0.trig \
      --new national-curriculum-2028.trig --change-log change-log.json
"""

import argparse
import json
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from rdflib import Dataset, Literal
from rdflib.namespace import OWL, RDF
from rdflib.term import Node

from dataset_helpers import counted

LISTS = ("added", "changed", "withdrawn", "reinstated", "removed", "moved_in", "moved_out")
"""The lists of a component's entry in the change log, one for each thing that can happen."""
DEPRECATED = (OWL.deprecated, Literal(True))
"""The statement that marks an entity withdrawn."""
NONE: frozenset[tuple[Node, Node]] = frozenset()
"""What a component says about an entity it does not describe."""

type Statements = frozenset[tuple[Node, Node]]
"""What a component says about one entity: each predicate and value."""
type Component = dict[str, Statements]
"""What one component says about each of its entities, by IRI."""
type Release = dict[str, Component]
"""A release: what each component says about each entity, by component name and IRI."""


class Entry(TypedDict):
    """One entity in one list of the change log."""

    iri: str
    """The entity's IRI."""
    properties: NotRequired[list[str]]
    """The IRIs of the properties whose values changed, for a changed or moved entity."""
    from_component: NotRequired[str]
    """The component a moved entity came from."""
    to_component: NotRequired[str]
    """The component a moved entity went to."""


type ComponentLog = dict[str, object]
"""A component's part of the change log: each of its lists, such as ``changed``, by name, and
other details the check does not read."""


class Version(TypedDict):
    """The release a change log compares with."""

    version: str
    """Its version, such as ``0.1.0``."""


class ChangeLog(TypedDict):
    """The part of a release's JSON change log that the comparison reads: its components."""

    components: dict[str, ComponentLog]
    """Each component's part of the change log, by component name."""


class ReleaseLog(ChangeLog):
    """A release's JSON change log, with the versions the command line reports."""

    version: str
    """The version of the release the change log describes."""
    previous: NotRequired[Version | None]
    """The release it compares with; ``None``, or absent, for a first release."""


class ChangeLogError(ValueError):
    """The change log cannot be read as one."""


@dataclass(frozen=True)
class Comparison:
    """The two releases a change log describes, and the entities each marks withdrawn."""

    old: Release
    """The earlier release."""
    new: Release
    """The later release, the one the change log describes."""
    was_deprecated: set[str]
    """The IRIs the earlier release marks ``owl:deprecated true``."""
    now_deprecated: set[str]
    """The IRIs the later release marks ``owl:deprecated true``."""


def read_release(path: Path) -> Release:
    """Every entity of each component of the release in a TriG file.

    Args:
        path: The release's TriG file.

    Returns:
        The entities of each named graph, by the graph's component name (the last part of its
        IRI). The default graph, the catalog, is left out, and so is each graph's header.
    """
    dataset = Dataset()
    dataset.parse(path, format="trig")
    release: Release = {}
    for graph in dataset.graphs():
        if graph.identifier == dataset.default_graph.identifier or not len(graph):
            continue
        by_subject: dict[Node, set[tuple[Node, Node]]] = {}
        for subject, predicate, value in graph:
            by_subject.setdefault(subject, set()).add((predicate, value))
        name = str(graph.identifier).rstrip("/").rsplit("/", 1)[-1]
        release[name] = {
            str(subject): frozenset(statements)
            for subject, statements in by_subject.items()
            if (RDF.type, OWL.Ontology) not in statements
        }
    return release


def read_change_log(path: Path) -> ReleaseLog:
    """A release's JSON change log, checked to have the parts the check reads.

    Args:
        path: The change log file.

    Returns:
        The change log.

    Raises:
        ChangeLogError: The file cannot be read, is not JSON, does not give its versions as
            text, its components' lists are not lists, or an entry does not give its IRI and
            components as text.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ChangeLogError(f"{path} cannot be read: {exc}") from exc
    except ValueError as exc:
        raise ChangeLogError(f"{path} is not JSON: {exc}") from exc
    log = as_change_log(data, str(path))
    if (problem := _versions_problem(log)) is not None:
        raise ChangeLogError(f"{path} is not a change log this check can read: {problem}")
    return cast("ReleaseLog", log)


def _versions_problem(log: ChangeLog) -> str | None:
    """Why the change log does not give its version, or that of the release it follows, as text."""
    if not isinstance(log.get("version"), str):
        return "it gives no version"
    previous = log.get("previous")
    if previous is not None and not (
        isinstance(previous, dict) and isinstance(previous.get("version"), str)
    ):
        return "it does not give the version of the release it follows"
    return None


def as_change_log(data: object, source: str = "the change log") -> ChangeLog:
    """JSON data, checked to have the parts of a change log the check reads.

    Args:
        data: The JSON data.
        source: Where it comes from, for the error.

    Returns:
        The data, as a change log.

    Raises:
        ChangeLogError: Its components' lists are not lists, or an entry does not give its IRI
            and components as text.
    """
    if (problem := _shape_problem(data)) is not None:
        raise ChangeLogError(f"{source} is not a change log this check can read: {problem}")
    return cast("ChangeLog", data)


def _shape_problem(data: object) -> str | None:
    """Why ``data`` lacks a part of a change log the check reads, or ``None`` if it has them."""
    components = data.get("components") if isinstance(data, dict) else None
    if not isinstance(components, dict):
        return "it lists no components"
    for name, lists in components.items():
        if not isinstance(lists, dict):
            return f"the component {name} has no lists"
        for kind in LISTS:
            entries = lists.get(kind, [])
            if not isinstance(entries, list):
                return f"the {kind} list of the component {name} is not a list"
            if not all(_readable_entry(entry) for entry in entries):
                return (
                    f"an entry of the {kind} list of the component {name} "
                    "does not give its IRI and components as text"
                )
    return None


def _readable_entry(entry: object) -> bool:
    """Whether an entry gives its IRI as text, and any component it moved from or to as text."""
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("iri"), str)
        and all(
            isinstance(entry.get(key), str | None) for key in ("from_component", "to_component")
        )
    )


def differing_properties(before: Statements, after: Statements) -> list[str]:
    """The IRIs of the properties whose values differ, sorted.

    Args:
        before: An entity's statements in the earlier release.
        after: Its statements in the later release.

    Returns:
        The IRI of each property with a statement in one but not the other, sorted.
    """
    return sorted({str(predicate) for predicate, _ in before ^ after})


def deprecated(release: Release) -> set[str]:
    """The IRIs that some component of ``release`` marks ``owl:deprecated true``.

    Args:
        release: The entities of each component of a release.

    Returns:
        The IRIs of the withdrawn entities.
    """
    return {
        iri
        for entities in release.values()
        for iri, statements in entities.items()
        if DEPRECATED in statements
    }


def check(old: Release, new: Release, log: object) -> list[str]:
    """Every way the change log disagrees with the two releases.

    Args:
        old: The earlier release.
        new: The later release, the one the change log describes.
        log: The JSON change log of the later release, as read from its file.

    Returns:
        The disagreements, one sentence each; empty if the change log is exact.

    Raises:
        ChangeLogError: The change log lacks a part the check reads.
    """
    releases = Comparison(old, new, deprecated(old), deprecated(new))
    components = as_change_log(log)["components"]
    problems = []
    for name in sorted({*old, *new, *components}):
        logged = components.get(name)
        if logged is None:
            problems.append(f"{name}: the change log does not list this component")
        else:
            problems += _component_problems(name, logged, releases)
    return problems


def _component_problems(name: str, logged: ComponentLog, releases: Comparison) -> list[str]:
    """Every way one component's lists disagree with the two releases."""
    before, after = releases.old.get(name, {}), releases.new.get(name, {})
    differing = {iri for iri in before.keys() | after.keys() if before.get(iri) != after.get(iri)}
    listed: dict[str, str] = {}
    problems = []
    for kind, entry in _entries(logged):
        iri = entry["iri"]
        if iri in listed:
            problems.append(f"{name}: {iri} is both {listed[iri]} and {kind}")
        listed[iri] = kind
        problems += [
            f"{name}: {iri} is listed as {kind}, but {why}"
            for why in _misfits(kind, entry, name, releases)
        ]
    problems += [
        f"{name}: {iri} changed, but the change log does not list it"
        for iri in sorted(differing - listed.keys())
    ]
    problems += [
        f"{name}: {iri} is listed as {listed[iri]}, but its triples did not change"
        for iri in sorted(listed.keys() - differing)
    ]
    return problems


def _entries(logged: ComponentLog) -> Iterator[tuple[str, Entry]]:
    """Each entry of a component's lists, with its list's name, in the order of :data:`LISTS`."""
    for kind in LISTS:
        for entry in cast("list[Entry]", logged.get(kind, [])):
            yield kind, entry


def _misfits(kind: str, entry: Entry, name: str, releases: Comparison) -> Iterable[str]:
    """Why an entity does not fit the list ``kind`` it is in; nothing if it fits."""
    iri = entry["iri"]
    before, after = releases.old.get(name, {}), releases.new.get(name, {})
    yield from _presence_misfits(kind, iri, entry, before, after)
    yield from _status_misfits(kind, iri, releases.was_deprecated, releases.now_deprecated)
    yield from _move_misfits(kind, entry, releases, after)


def _presence_misfits(
    kind: str, iri: str, entry: Entry, before: Component, after: Component
) -> Iterable[str]:
    """Why the component's own releases do not fit the list ``kind``; nothing if they do."""
    if kind in ("added", "moved_in") and iri in before:
        yield "the component described it before"
    if kind in ("removed", "moved_out") and iri in after:
        yield "the component still describes it"
    if kind == "changed":
        if not (iri in before and iri in after):
            yield "the component does not describe it in both releases"
        elif entry.get("properties") != differing_properties(before[iri], after[iri]):
            yield "the properties it names are not those that changed"


def _status_misfits(
    kind: str, iri: str, was_deprecated: set[str], now_deprecated: set[str]
) -> Iterable[str]:
    """Why the entity's deprecation does not fit the list ``kind``; nothing if it does."""
    if kind == "withdrawn" and not (iri in now_deprecated and iri not in was_deprecated):
        yield "it was not newly marked deprecated"
    if kind == "reinstated" and not (iri in was_deprecated and iri not in now_deprecated):
        yield "it was not deprecated before, or still is"


def _move_misfits(kind: str, entry: Entry, releases: Comparison, after: Component) -> Iterable[str]:
    """Why the other components do not fit the list ``kind``; nothing if they do."""
    iri = entry["iri"]
    other = entry.get("from_component") or entry.get("to_component")
    if kind == "added":
        yield from _moved_in_unlisted(iri, releases)
    elif kind not in ("moved_in", "moved_out"):
        return
    elif other is None:
        yield f"it names no component it moved {'from' if kind == 'moved_in' else 'to'}"
    elif kind == "moved_in":
        yield from _moved_in_misfits(iri, other, entry, releases, after)
    elif iri not in releases.new.get(other, {}) or iri in releases.old.get(other, {}):
        yield f"{other} does not describe it now, or did before"


def _moved_in_unlisted(iri: str, releases: Comparison) -> Iterable[str]:
    """Why an entity listed as added moved in from another component; nothing if it did not."""
    old, new = releases.old, releases.new
    if any(iri in old[c] and iri not in new.get(c, {}) for c in old):
        yield "another component described it before and no longer does: it moved in"


def _moved_in_misfits(
    iri: str, other: str, entry: Entry, releases: Comparison, after: Component
) -> Iterable[str]:
    """Why the component an entity moved in from does not fit; nothing if it does."""
    source = releases.old.get(other, {})
    if iri not in source or iri in releases.new.get(other, {}):
        yield f"{other} did not describe it before, or still does"
    elif entry.get("properties") != differing_properties(source[iri], after.get(iri, NONE)):
        yield "the properties it names are not those that changed"


def read_inputs(old: Path, new: Path, change_log: Path) -> tuple[ReleaseLog, str]:
    """The change log, and the version of the release before the one it describes.

    Args:
        old: The earlier release's TriG file.
        new: The later release's TriG file.
        change_log: The later release's JSON change log.

    Returns:
        The change log, and the earlier release's version.

    Raises:
        ChangeLogError: A file is missing, the change log cannot be read, or it is a first
            release's.
    """
    if missing := [str(path) for path in (old, new, change_log) if not path.is_file()]:
        raise ChangeLogError(f"not found: {', '.join(missing)}")
    log = read_change_log(change_log)
    previous = log.get("previous")
    if previous is None:
        raise ChangeLogError("this is the change log of a first release, which lists no changes")
    return log, previous["version"]


def main(argv: list[str] | None = None) -> int:
    """Check a release's JSON change log against the two releases it compares.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 1 if a file is missing, the change log cannot be read or is a first
        release's, or it disagrees with the releases.
    """
    parser = argparse.ArgumentParser(
        description="Check a release's change log against the data of it and the release before."
    )
    parser.add_argument("--old", type=Path, required=True, help="the earlier release's TriG file")
    parser.add_argument("--new", type=Path, required=True, help="the later release's TriG file")
    parser.add_argument(
        "--change-log", type=Path, required=True, help="the later release's JSON change log"
    )
    args = parser.parse_args(argv)
    try:
        log, previous = read_inputs(args.old, args.new, args.change_log)
    except ChangeLogError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    version = log["version"]
    problems = check(read_release(args.old), read_release(args.new), log)
    for problem in problems:
        print(f"Error: {problem}", file=sys.stderr)
    if problems:
        return 1
    listed = sum(1 for lists in log["components"].values() for _ in _entries(lists))
    print(
        f"The change log of release {version} agrees with releases {previous} and {version}: "
        f"{counted(listed, 'entry', 'entries')} in {counted(len(log['components']), 'component')}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
