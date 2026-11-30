# User guide

How to understand and query the data of the draft national curriculum in England (2028), for
people who use it in their own tools and services.

**This is a draft.** Every entity has a unique IRI on `https://nationalcurriculum.uk`, such as
`https://nationalcurriculum.uk/id/2028/subject-history`. These IRIs **may change before final
publication, and they do not resolve**: opening one in a browser does not return the data. Use
them as names, and get the data from the release files. How they resolve will be set out when
the curriculum is published.

If you are new to the data, read the [data model](data-model.md) first, then try the
[SPARQL examples](sparql-examples.md).

## In this folder

| Document | What it covers |
|---|---|
| [Data model](data-model.md) | The classes, how they link, the identifiers and the files |
| [SPARQL examples](sparql-examples.md) | Example SPARQL queries, each tested against the data before every release |
| [Code examples](code-examples.md) | Querying the data from Python, JavaScript and curl, and choosing the format of the results |
| [Validation](validation.md) | What the SHACL shapes check, and how to run them yourself |
| [Keeping up to date](keeping-up-to-date.md) | Hearing about new releases, what their versions mean, reading their change logs by hand or in code, finding withdrawn content, and updating your copy |

## Related documents

- [Ontology reference](../ontology-reference.md): every class, property and instance of the
  ontology, with the rules the SHACL shapes check; it is generated from the ontology, so it
  always matches it
- [Property graph format](../property-graph-format.md): the nodes and relationships CSV files of
  a release, for graph databases and analysis tools
- [Standards compliance](../standards-compliance.md): the standards the dataset follows, and how
- [Change logs](../releases/README.md): what changed in each release
- [Scripts](https://github.com/oaknational/national-curriculum-dataset/blob/main/scripts/README.md):
  rebuilding the release files, and loading the data into a SQLite or PostgreSQL database

## How to get the data

Each release of this repository on GitHub carries the whole dataset as files, in several
formats; the list is under
[Getting the data](https://github.com/oaknational/national-curriculum-dataset#getting-the-data)
in the repository's README.

There is no public SPARQL endpoint: query a release file directly, or load it into a SPARQL
store of your own (see
[Running your own SPARQL endpoint](code-examples.md#running-your-own-sparql-endpoint)).

## Using the data

The data is under the Open Government Licence v3.0. You may copy, adapt and publish it, for any
purpose, as long as you include this attribution statement:

> Contains public sector information licensed under the Open Government Licence v3.0.

The full terms, and what covers the scripts, are under
[Using the data: licences and conditions](https://github.com/oaknational/national-curriculum-dataset#using-the-data-licences-and-conditions)
in the repository's README.

## Quick start

Download the whole dataset as one Turtle file:

```bash
curl -L -O https://github.com/oaknational/national-curriculum-dataset/releases/latest/download/national-curriculum-2028.ttl
```

Then, with Python and [rdflib](https://rdflib.readthedocs.io/en/stable/)
(`pip install rdflib`):

```python
from rdflib import Graph

graph = Graph().parse("national-curriculum-2028.ttl", format="turtle")
QUERY = """
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?subject ?label WHERE { ?subject a natcurric:Subject ; rdfs:label ?label } ORDER BY ?label
"""
for subject, label in graph.query(QUERY):
    print(f"{label}: {subject}")
```

This lists the 17 subjects. See [Code examples](code-examples.md) for running your own SPARQL
endpoint and querying it from Python, JavaScript and curl.
