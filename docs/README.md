# Documentation

Every document about the machine-readable dataset of the draft national curriculum in England
(2028), for people who use the data. Each folder has a README of its own that lists its files.

## In this folder

| Document | What it covers |
|---|---|
| [User guide](user-guide/README.md) (the `user-guide` folder) | Where to start: the data model, SPARQL and code examples, validation, and keeping up to date |
| [Ontology reference](ontology-reference.md) | Every class, property and instance of the ontology, with the rules the SHACL shapes check |
| [Property graph format](property-graph-format.md) | The nodes and relationships CSV files of a release, for graph databases and analysis tools |
| [Standards compliance](standards-compliance.md) | The standards the dataset and the ontology follow, and exactly how each one is used |
| [Change logs](releases/README.md) (the `releases` folder) | What changed in each release, in Markdown and JSON |

## Related documents

- [README](../README.md): what the dataset is, how to get it, and a quick start
- [Scripts](../scripts/README.md): rebuilding the release files, checking a release, and loading
  the data into a database
- [List of releases](../CHANGELOG.md): every release, newest first, with links to its change log
