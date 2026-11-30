# Keeping up to date

Each release of the draft national curriculum in England (2028) dataset can add, change and withdraw
curriculum content. This page explains how to hear about a new release, how to find out what
changed and whether it affects you, and how to update your copy of the data.

## Contents

- [Hearing about a new release](#hearing-about-a-new-release)
- [What the version number tells you](#what-the-version-number-tells-you)
- [Reading a release's change log](#reading-a-releases-change-log)
- [Reading the change log in code](#reading-the-change-log-in-code)
- [Finding withdrawn content](#finding-withdrawn-content)
- [Following an identifier you hold](#following-an-identifier-you-hold)
- [Updating your copy of the data](#updating-your-copy-of-the-data)
- [Checking a change log yourself](#checking-a-change-log-yourself)

## Hearing about a new release

Every release is published as a release of this repository on GitHub. There are three
ways to hear about one:

| Way | How |
|---|---|
| A GitHub notification | On the [repository's page](https://github.com/oaknational/national-curriculum-dataset), choose **Watch**, then **Custom**, then **Releases**. GitHub then tells you about each new release, and nothing else |
| The releases feed | Add `https://github.com/oaknational/national-curriculum-dataset/releases.atom` to a feed reader. A feed is a list of the latest releases in Atom, a standard format that feed readers and automated tools check for anything new. It needs no GitHub account |
| The change log | [`CHANGELOG.md`](https://github.com/oaknational/national-curriculum-dataset/blob/main/CHANGELOG.md) lists every release, newest first, with what changed in each |

## What the version number tells you

Each release has a version number, such as 1.2.0, that follows
[Semantic Versioning](https://semver.org/). The kind of step from the release before tells you
what kind of change to expect:

| Step | Example | What it means for you |
|---|---|---|
| Patch | 1.2.0 to 1.2.1 | Only text changed: a label, a description, a definition. Safe to update without checking |
| Minor | 1.2.0 to 1.3.0 | Content added, reinstated or moved, links between entities changed, ontology terms added, reinstated or changed in other ways, or a change to the SHACL shapes. Nothing you rely on has gone |
| Major | 1.2.0 to 2.0.0 | Something you may rely on has gone or changed: content withdrawn or removed, or an ontology class or property withdrawn, removed, or with a changed domain or range. Check before you update |

A change to the SHACL shapes is at least a minor step. A shape that makes a rule stricter is
published as a major step.

**While the data is a draft**, before version 1.0.0, each step moves down one: a change that
would need a major step is a minor one (0.1.0 to 0.2.0), and any other change is a patch.

The release tool checks every release against these rules, and refuses to publish one whose
version is too small a step for its changes.

## Reading a release's change log

Each release's notes on GitHub are its change log. The same text is in this repository,
in `docs/releases/natcurric-2028-{version}.md`. It has these parts:

| Part | What it tells you |
|---|---|
| Opening line | The release's date, and the release it follows, or that it is the first release |
| Note | A note from the maintainers, when there is one |
| Summary | How many entities were added, changed, withdrawn, reinstated, removed and moved, in how many components, and whether the ontology and the SHACL constraints changed. Its last line says whether the data conforms to the release's SHACL constraints |
| Breaking changes | The changes that may break what you rely on: content or terms withdrawn, removed or changed, counted as in the summary. "None." if there are none |
| Components | Each component (a subject's programme structure, a knowledge taxonomy, a glossary, the curriculum, the temporal structure), its version and what changed in it |
| Ontology and SHACL constraints | Each class, property, concept, shape or rule that changed, with its values before and after |
| One section per changed component | Every entity that changed, by its identifier and label, and for a changed entity the properties that changed |

An entity is in one of these lists:

| List | Meaning |
|---|---|
| Added | New in this component |
| Changed | Still in the component, with different values. The properties that changed are listed: a change to `skos:prefLabel` is a change of label, and a change to a link such as `natcurric:isContentDescriptorOf` means the entity moved within the curriculum's structure |
| Withdrawn | No longer part of the curriculum. It keeps its identifier, and is kept in a withdrawn file |
| Reinstated | Withdrawn before, and back again with the same identifier |
| Removed | No longer described by this component, and not by any other. A released entity is withdrawn rather than removed, so this is rare |
| Moved in, moved out | Now described by another component, with the component it came from or went to, and the properties that changed |

A link between two entities is stored on both of them, so a change to a link shows on both. For
example, when a content descriptor moves to another sub-strand, the content descriptor and both
sub-strands are listed as changed.

## Reading the change log in code

Each release has its change log in JSON as a release file, `change-log.json`, beside the data
files. Its structure is published as a [JSON Schema](https://json-schema.org/) in the same
release, `change-log.schema.json` (and in this repository, in
`docs/releases/change-log.schema.json`).

The change log's `format_version` is `"1.0"`. A later format may add fields, so a tool should
ignore fields it does not know. A field is removed or its meaning changed only in a new major
format version (`"2.0"`), and the change log of the release before it gives notice of the
change.

| Field | What it holds |
|---|---|
| `format_version` | The version of the change log's structure |
| `title` | The dataset's title |
| `version`, `issued` | The release's version and date |
| `previous` | The version and date of the release before, or `null` for the first release |
| `note` | A note from the maintainers, in Markdown, or `null` |
| `breaking` | The changes that may break what users rely on, in words; empty if there are none |
| `validation` | Whether the data conforms to the SHACL constraints, with the numbers of violations and warnings |
| `components` | Each component, by name: its `version` and `issued` (the release that last changed it, and that release's date), `status` (`new`, `changed` or `unchanged`), `notes` (the change in one line) and the lists `added`, `changed`, `withdrawn`, `reinstated`, `removed`, `moved_in` and `moved_out`. Each entity in a list has its `iri`, `label` and `types`; a changed or moved-in entity also has the `properties` that changed, and a moved or withdrawn one the component it came from or went to |
| `ontology`, `constraints` | The status of the ontology and of the SHACL shapes, and each term that changed |
| `counts` | The number of entities of each kind in each data file |

This Python example reads the change log and prints the breaking changes, the withdrawn
entities and the changed ones:

```python
import json
from pathlib import Path

log = json.loads(Path("change-log.json").read_text(encoding="utf-8"))
print(f"Release {log['version']}, issued {log['issued']}")
for change in log["breaking"]:
    print(f"Breaking: {change}")
for name, component in sorted(log["components"].items()):
    for entity in component["withdrawn"]:
        print(f"Withdrawn from {name}: {entity['iri']} ({entity['label']})")
    for entity in component["changed"]:
        print(f"Changed in {name}: {entity['iri']}: {', '.join(entity['properties'])}")
```

## Finding withdrawn content

A withdrawn entity is not deleted. It keeps its identifier, its class and its label (supporting
guidance and examples, which are known by their text, keep their text instead), is marked
`owl:deprecated true`, has a note naming the release that withdrew it, and loses its links to
the rest of the curriculum. It is kept in a withdrawn file beside the file it was in,
`{file name}-withdrawn.ttl`, which the release's merged Turtle file includes. If a whole
subject is withdrawn, its withdrawn files stay at the paths of its old files, with no current
file beside them. A withdrawn entity does not say what replaces it: the source of the data does
not record that.

This query lists every withdrawn entity, with the note that names the release that withdrew it.
In release 0.1.0, the first release, it returns **no rows**, as nothing had been withdrawn.

```sparql
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT ?entity ?label ?note
WHERE {
  ?entity owl:deprecated true ;
          skos:changeNote ?note .
  OPTIONAL { ?entity skos:prefLabel|rdfs:label ?label }
}
ORDER BY ?entity
```

The release's merged Turtle file includes the withdrawn entities, so leave them out of other
queries with `FILTER NOT EXISTS { ?entity owl:deprecated true }`.

## Following an identifier you hold

If your own data links to identifiers of this dataset, check after each release that they are
still current. This query is true while the history subject is current:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX owl: <http://www.w3.org/2002/07/owl#>

ASK {
  nat:subject-history a natcurric:Subject .
  FILTER NOT EXISTS { nat:subject-history owl:deprecated true }
}
```

If it is false, look the identifier up in the change logs. If it was withdrawn, it is still in
the data with its label and a note naming the release that withdrew it, so you can show it as
withdrawn. An identifier is never reused for anything else.

## Updating your copy of the data

1. Download the new release's files from its GitHub release, and check them against their
   checksums, from the folder you downloaded them to:

   ```bash
   sha256sum --ignore-missing -c checksums-sha256.txt
   ```

2. Read the change log, starting with its breaking changes, and decide what your own data or
   code needs.
3. Replace your copy with the new files. Each release holds the whole dataset, so you never
   need to apply changes one by one, even if you skipped a release.

A component that did not change keeps its files byte for byte, with its own version in their
headers, so you can also update file by file: the catalog and the change log give each
component's version, and a file whose component kept its version is exactly the file you have.

If you keep the data in a quad store, you can replace only the components that changed, and the
default graph, which holds the catalog. The TriG file, `national-curriculum-2028.trig`, holds
each component as a named graph, named
`https://nationalcurriculum.uk/id/dataset/2028/{component}`. The N-Quads file,
`national-curriculum-2028.nq`, holds the same graphs with each statement on its own line, ending
with its graph's name, so one component's statements are the lines that end with it:

```bash
grep '<https://nationalcurriculum.uk/id/dataset/2028/history-programme-structure> .$' \
    national-curriculum-2028.nq > history-programme-structure.nq
```

This Python example lists the graphs to replace:

```python
import json
from pathlib import Path

DATASET = "https://nationalcurriculum.uk/id/dataset/2028"
log = json.loads(Path("change-log.json").read_text(encoding="utf-8"))
for name, component in sorted(log["components"].items()):
    if component["status"] != "unchanged":
        print(f"Replace the graph <{DATASET}/{name}> with the one in the new TriG file")
```

A component that is no longer in the release is not in its change log: drop any graph of yours
that the new TriG file does not have.

## Checking a change log yourself

This repository has a script that compares two releases triple by triple and checks
that the later release's change log lists exactly the entities that changed, each in the right
list. It reads only the two TriG files and the change log, not the code that wrote it. From a
copy of this repository, with [uv](https://docs.astral.sh/uv/) installed, and the files
of the two releases in the folders `earlier` and `later`:

```bash
uv run python scripts/check_change_log.py \
    --old earlier/national-curriculum-2028.trig \
    --new later/national-curriculum-2028.trig \
    --change-log later/change-log.json
```
