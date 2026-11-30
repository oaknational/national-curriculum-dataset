#!/usr/bin/env python3
"""check_release_version.py: check that every file of a release gives the version it should.

Run from the repository's root, at a release tag. The ontology, the shapes and the catalog
(owl:versionInfo) and the README's release badge must give the release's version.
Each data file must give the version of its component that the catalog lists as current: a
component that did not change in a release keeps its earlier version, and its files are exactly
those of that version. Prints each place that gives another version, and exits 1 if there is
any.

Usage:
  python scripts/check_release_version.py --version 1.0.0
"""

import argparse
import re
import sys
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import OWL

from dataset_helpers import CATALOG_FILE, DATASET, REPO_ROOT, WITHDRAWN_SUFFIX

BADGE = re.compile(r"\[!\[Latest release: ([^\]]+)\]\(https://img\.shields\.io/badge/release-")
"""The README's release badge, and the version it gives."""
DCAT = Namespace("http://www.w3.org/ns/dcat#")
"""DCAT 3, whose terms (such as ``dcat:hasCurrentVersion``) rdflib's own namespace lacks."""


def versions(root: Path) -> dict[str, set[str]]:
    """Every version each file of the release gives, by its path from ``root``.

    Args:
        root: The repository's root folder.

    Returns:
        The versions given by each Turtle file's ``owl:versionInfo`` and by the README's
        release badge. A file that gives none, or a README that is missing, has an empty set.
    """
    found: dict[str, set[str]] = {}
    for folder in ("data", "ontology"):
        for path in sorted((root / folder).rglob("*.ttl")):
            graph = Graph().parse(path, format="turtle")
            given = {str(value) for value in graph.objects(None, OWL.versionInfo)}
            found[path.relative_to(root).as_posix()] = given
    readme = root / "README.md"
    badges = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    found["README.md"] = set(BADGE.findall(badges))
    return found


def component_versions(root: Path) -> dict[str, str]:
    """The current version of each dataset component, as the release's catalog lists it.

    Args:
        root: The repository's root folder.

    Returns:
        Each component's current version, by the component's name; empty if there is no
        catalog.
    """
    path = root / "data" / DATASET / CATALOG_FILE
    if not path.exists():
        return {}
    catalog = Graph().parse(path, format="turtle")
    return {
        str(component).rsplit("/", 1)[-1]: str(current_version)
        for component, current in catalog.subject_objects(DCAT.hasCurrentVersion)
        if (current_version := catalog.value(current, DCAT.version)) is not None
    }


def expected_version(path: str, version: str, components: dict[str, str]) -> str:
    """The version a file of the release should give.

    Args:
        path: The file's path from the repository's root.
        version: The release's version.
        components: The current version of each component, by name.

    Returns:
        Its component's current version for a data file, the release's for any other file.
    """
    if not path.startswith(f"data/{DATASET}/") or path.endswith(f"/{CATALOG_FILE}"):
        return version
    component = Path(path).stem.removesuffix(WITHDRAWN_SUFFIX)
    return components.get(component, version)


def problems(root: Path, version: str) -> list[str]:
    """Each file that does not give exactly the version it should.

    Args:
        root: The repository's root folder.
        version: The release's version, from its tag.

    Returns:
        One line for each such file; empty if every file gives the version it should.
    """
    components = component_versions(root)
    found = []
    for path, given in versions(root).items():
        expected = expected_version(path, version, components)
        if given != {expected}:
            found.append(f"{path} gives {', '.join(sorted(given)) or 'no version'}, not {expected}")
    return found


def main(argv: list[str] | None = None) -> int:
    """Check that every file of a release gives the version it should, and print the result.

    Args:
        argv: The command-line arguments; ``None`` for those of the process.

    Returns:
        The exit code: 0 if every file gives the version it should, 1 if not, or if the
        root folder is not a release's.
    """
    parser = argparse.ArgumentParser(description="Check that a release's files give its version.")
    parser.add_argument("--version", required=True, help="the release's version, e.g. 1.0.0")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="the repository's root folder")
    args = parser.parse_args(argv)
    if not all((args.root / folder).is_dir() for folder in ("data", "ontology")):
        print(
            f"Error: {args.root} is not the root of a release: it has no data or ontology folder",
            file=sys.stderr,
        )
        return 1
    found = problems(args.root, args.version)
    for problem in found:
        print(f"  - {problem}")
    print(
        f"Failed: {len(found)} file(s) do not give the version they should in {args.version}."
        if found
        else f"Passed: every file gives the version it should in {args.version}."
    )
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
