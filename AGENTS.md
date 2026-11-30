# Instructions for AI agents

This file is for an AI agent that answers questions from this dataset or writes code that uses
it, and for the person who runs it. It says what the data is, which file to use and how to query
it, and names the documents that hold the detail.

## Before you use the data

- **The data is a draft.** It holds the draft national curriculum in England (2028), published
  for public consultation. The curriculum, the data, its structure and its identifiers may
  change before the curriculum's final publication, which is version 1.0.0 of the dataset. The
  [README](README.md#what-is-this) says more.
- **The identifiers are names, not web addresses.** Every entity has an IRI such as
  `https://nationalcurriculum.uk/id/2028/subject-history`, but during the draft these IRIs do
  not resolve: opening one in a browser does not return the data. Look an entity up in a
  release file instead ([Identifiers](README.md#identifiers)).

## What the data is

This repository publishes the *Draft national curriculum in England (2028): machine-readable
dataset*. It holds the draft curriculum as written by the Department for Education: every
subject, what pupils are taught in each key stage and year, and the knowledge each subject is
built from, as RDF checked against an ontology and SHACL shapes.

The data is under the Open Government Licence v3.0 and the scripts under the MIT Licence. Anyone
who uses the data, in a product too, includes the attribution statement that
[Using the data: licences and conditions](README.md#using-the-data-licences-and-conditions)
gives, with the conditions.

## Which file to use

Each [release](https://github.com/oaknational/national-curriculum-dataset/releases) holds the
whole dataset in each of these formats. There is no public SPARQL endpoint.

| To | Use |
|---|---|
| Query with SPARQL, or load into an RDF tool such as rdflib or Apache Jena | `national-curriculum-2028.ttl` (Turtle) |
| Keep each subject's statements in its own named graph | `national-curriculum-2028.trig` (TriG) or `national-curriculum-2028.nq` (N-Quads) |
| Read the data as JSON, keeping its links | `national-curriculum-2028.jsonld`, with `national-curriculum-2028-context.jsonld` |
| Query with SQL | `national-curriculum-2028.sqlite` (SQLite) |
| Load into a graph database or an analysis tool | `national-curriculum-2028-graph-nodes.csv` and `national-curriculum-2028-graph-relationships.csv`, described by `national-curriculum-2028-graph-metadata.json` |

The release also holds the data as N-Triples, the SQL schemas and the SHACL validation report;
[Getting the data](README.md#getting-the-data) lists every file. Each file's header gives the
release's version (`owl:versionInfo`). The source Turtle files are in `data/natcurric-2028/`, and
the ontology and shapes in `ontology/`.

## The model in brief

The dataset has four parts:

- the **programme structure:** the curriculum, its subjects and their aims, and a scheme for
  each subject in each key stage;
- the **temporal structure:** phases, key stages and year groups;
- the **knowledge taxonomy:** the knowledge each subject is built from, from disciplines and
  strands down to content descriptors and sub-content descriptors (SKOS);
- the **glossaries** of the subjects that have them.

A **content group** is where they meet: it belongs to a scheme, includes one strand or
sub-strand and some of its content descriptors, and may name the year groups in which they are
taught. Each link is stated in one direction only, for example from a content group to its scheme
(`natcurric:isContentGroupOf`), so a query follows that direction. Every kind of curriculum
content states whether it is shown as statutory, with `natcurric:hasStatutoryStatus`. The
[data model](docs/user-guide/data-model.md) gives every class and link.

A content descriptor's text is one part of a sentence of the programme of study: the stem on its
strand or sub-strand, such as "Pupils should be taught", its connector, such as "to", then its
text. A text that ends "including:" goes on in its sub-content descriptors.
[Reading a statement](docs/user-guide/data-model.md#reading-a-statement) gives the parts.

To keep a link to an entity in your own data, store its IRI as an identifier, with the release
it came from, and check it after each release
([Following an identifier you hold](docs/user-guide/keeping-up-to-date.md#following-an-identifier-you-hold)).

## Example queries

The SPARQL queries run on the Turtle file, which holds the ontology too, so the labels of the
statuses are there. The SQL queries run on the SQLite database. Each pair gives the same rows.
Some texts hold a line break, so count the rows a query returns, not the lines of its output.

### The content descriptors of a subject in a key stage

Geography in key stage 3: from the subject's scheme for the key stage, to its content groups, to
the content descriptors they include.

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT DISTINCT ?descriptor ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-geography ;
          natcurric:coversKeyStage nat:key-stage-3 .
  ?group natcurric:isContentGroupOf ?scheme ;
         natcurric:includesContentDescriptor ?descriptor .
  ?descriptor skos:prefLabel ?label .
}
ORDER BY ?label
```

```sql
SELECT DISTINCT cd.uri, cd.name
FROM scheme
JOIN subject ON subject.id = scheme.subject_id
JOIN key_stage ON key_stage.id = scheme.key_stage_id
JOIN content_group_scheme AS cgs ON cgs.scheme_id = scheme.id
JOIN content_group_content_descriptor AS cgcd ON cgcd.content_group_id = cgs.content_group_id
JOIN content_descriptor AS cd ON cd.id = cgcd.content_descriptor_id
WHERE subject.uri = 'https://nationalcurriculum.uk/id/2028/subject-geography'
  AND key_stage.uri = 'https://nationalcurriculum.uk/id/2028/key-stage-3'
ORDER BY cd.name;
```

### The content descriptors shown as statutory for a subject in a key stage

History in key stage 2: the content descriptors and sub-content descriptors shown as statutory,
with the status's label. The subject, its scheme, aims, strands and sub-strands state their own
status too. While the curriculum is a draft, the data uses the draft values of the
status; each query matches the final value too, so it keeps working when the curriculum is final.

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT DISTINCT ?item ?label ?status WHERE {
  VALUES ?shownStatutory { natcurric:DraftStatutoryContent natcurric:StatutoryContent }
  ?scheme natcurric:isSchemeOf nat:subject-history ;
          natcurric:coversKeyStage nat:key-stage-2 .
  ?group natcurric:isContentGroupOf ?scheme ;
         natcurric:includesContentDescriptor ?descriptor .
  ?item skos:broader? ?descriptor ;
        natcurric:hasStatutoryStatus ?shownStatutory ;
        skos:prefLabel ?label .
  ?shownStatutory skos:prefLabel ?status .
}
ORDER BY ?label
```

```sql
WITH descriptor AS (
  SELECT DISTINCT cd.id, cd.uri, cd.name, cd.statutory_status_id
  FROM scheme
  JOIN subject ON subject.id = scheme.subject_id
  JOIN key_stage ON key_stage.id = scheme.key_stage_id
  JOIN content_group_scheme AS cgs ON cgs.scheme_id = scheme.id
  JOIN content_group_content_descriptor AS cgcd ON cgcd.content_group_id = cgs.content_group_id
  JOIN content_descriptor AS cd ON cd.id = cgcd.content_descriptor_id
  WHERE subject.uri = 'https://nationalcurriculum.uk/id/2028/subject-history'
    AND key_stage.uri = 'https://nationalcurriculum.uk/id/2028/key-stage-2'
),
item AS (
  SELECT uri, name, statutory_status_id FROM descriptor
  UNION
  SELECT scd.uri, scd.name, scd.statutory_status_id
  FROM sub_content_descriptor AS scd
  JOIN descriptor ON descriptor.id = scd.content_descriptor_id
)
SELECT item.uri, item.name, status.name AS status
FROM item
JOIN statutory_status AS status ON status.id = item.statutory_status_id
WHERE status.uri IN (
  'https://nationalcurriculum.uk/def/natcurric/DraftStatutoryContent',
  'https://nationalcurriculum.uk/def/natcurric/StatutoryContent'
)
ORDER BY item.name;
```

## Where to read more

| Document | What it covers |
|---|---|
| [User guide](docs/user-guide/README.md) | Where to start |
| [Data model](docs/user-guide/data-model.md) | The classes, how they link, the statutory status, the identifiers and the files |
| [SPARQL examples](docs/user-guide/sparql-examples.md) | More queries, each tested against the data before every release |
| [Code examples](docs/user-guide/code-examples.md) | Querying the data from Python, JavaScript and curl |
| [Keeping up to date](docs/user-guide/keeping-up-to-date.md) | New releases, their change logs and withdrawn content |
| [Property graph format](docs/property-graph-format.md) | The CSV files |
| [Ontology reference](docs/ontology-reference.md) | Every class and property |
| [Scripts](scripts/README.md) | Rebuilding the release files and loading the data into SQLite or PostgreSQL |

## Reporting a problem

A problem with the data, the model, the scripts or the documentation is an issue in this
repository: [Getting help](SUPPORT.md) says how. Feedback on what the curriculum itself says goes
to the Department for Education's consultation, as the
[contributing guide](CONTRIBUTING.md#changes-to-the-curriculum-itself) says.
