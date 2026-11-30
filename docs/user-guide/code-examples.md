# Querying the data: code examples

This guide shows how to query the draft national curriculum in England (2028) data from code:
Python, JavaScript and curl, with example SPARQL queries.

## Contents

- [Where the data comes from](#where-the-data-comes-from)
- [Running your own SPARQL endpoint](#running-your-own-sparql-endpoint)
- [Python](#python)
- [JavaScript (Node.js)](#javascript-nodejs)
- [curl](#curl)
- [Example queries](#example-queries)
- [Things to know when writing queries](#things-to-know-when-writing-queries)
- [Reading the JSON results](#reading-the-json-results)
- [Choosing a format](#choosing-a-format)
- [Handling errors](#handling-errors)
- [Querying the release files directly in Python](#querying-the-release-files-directly-in-python)
- [Writing queries efficiently](#writing-queries-efficiently)

## Where the data comes from

Each release of the dataset is published as files, in several formats; the list is under
[Getting the data](https://github.com/oaknational/national-curriculum-dataset#getting-the-data)
in the repository's README. There is no public SPARQL endpoint: load a release file into a
SPARQL store of your own, or query it directly in Python.

During the draft, the IRIs, such as `https://nationalcurriculum.uk/id/2028/subject-history`, are
unique names that may change, and they do not resolve: looking one up in a browser or an HTTP
client returns nothing. To get the data about one resource, in the RDF format you want, use a
`DESCRIBE` or `CONSTRUCT` query on your own endpoint, as in
[Choosing a format](#choosing-a-format).

## Running your own SPARQL endpoint

Load the release's merged Turtle file into any SPARQL server. With
[Apache Jena Fuseki](https://jena.apache.org/documentation/fuseki2/):

```bash
fuseki-server --file=national-curriculum-2028.ttl /national-curriculum-2028
```

The examples below read the endpoint's address from the environment variable
`NATCURRIC_SPARQL_ENDPOINT`:

```bash
export NATCURRIC_SPARQL_ENDPOINT=http://localhost:3030/national-curriculum-2028/sparql
```

| Item | Value |
|---|---|
| Methods | `POST` with `Content-Type: application/sparql-query` and the query as the body, or `GET` with a `query` URL parameter |
| Access | Read-only: Fuseki started with `--file` accepts queries only, no updates |

If your own server needs a login, add it to the requests as that server requires.

### Prefixes

| Prefix | Namespace | Holds |
|---|---|---|
| `natcurric:` | `https://nationalcurriculum.uk/def/natcurric/` | The ontology: classes and properties |
| `nat:` | `https://nationalcurriculum.uk/id/2028/` | The 2028 data: subjects, schemes, key stages, content descriptors and so on |

Some IRIs in the data:

| Resource | IRI |
|---|---|
| A subject | `nat:subject-history`, `nat:subject-biology` |
| A subject group | `nat:subjectgroup-the-sciences` |
| A key stage | `nat:key-stage-1` to `nat:key-stage-4` |
| A year group | `nat:year-1` to `nat:year-11` |
| A scheme (a subject at a key stage) | `nat:scheme-ks3-biology` |
| A discipline (top of a knowledge taxonomy) | `nat:discipline-history` |

The classes and properties are described in the [data model](data-model.md).

## Python

Uses [Requests](https://requests.readthedocs.io/en/latest/) (`pip install requests`).

```python
import os

import requests

ENDPOINT = os.environ["NATCURRIC_SPARQL_ENDPOINT"]

QUERY = """
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?subject ?label ?groupLabel WHERE {
  ?subject a natcurric:Subject ;
           rdfs:label ?label ;
           natcurric:isSubjectOf ?group .
  ?group rdfs:label ?groupLabel .
}
ORDER BY ?label
"""

response = requests.post(
    ENDPOINT,
    data=QUERY.encode("utf-8"),
    headers={
        "Content-Type": "application/sparql-query",
        "Accept": "application/sparql-results+json",
    },
    timeout=60,
)
response.raise_for_status()

for row in response.json()["results"]["bindings"]:
    print(f"{row['label']['value']} ({row['groupLabel']['value']}): {row['subject']['value']}")
```

This lists the 17 subjects, each with its subject group; for example, Biology, Chemistry and
Physics are in the subject group "The sciences".

## JavaScript (Node.js)

Uses the built-in `fetch`. Use a version of Node.js that is still supported: the
[Node.js releases page](https://nodejs.org/en/about/previous-releases) lists them.

```javascript
const ENDPOINT = process.env.NATCURRIC_SPARQL_ENDPOINT;

const query = `
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT DISTINCT ?content ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-biology ;
          natcurric:coversKeyStage nat:key-stage-3 .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:includesContentDescriptor ?content .
  ?content skos:prefLabel ?label .
}
ORDER BY ?label
LIMIT 10
`;

const response = await fetch(ENDPOINT, {
  method: 'POST',
  body: query,
  headers: {
    'Content-Type': 'application/sparql-query',
    Accept: 'application/sparql-results+json',
  },
});
if (!response.ok) {
  throw new Error(`SPARQL request failed: ${response.status} ${response.statusText}`);
}

const data = await response.json();
for (const row of data.results.bindings) {
  console.log(`${row.label.value}: ${row.content.value}`);
}
```

Save it as an ES module (for example `ks3-biology.mjs`) and run `node ks3-biology.mjs`. It lists
the first 10 key stage 3 biology content descriptors, in alphabetical order, of 54.

## curl

```bash
cat > years.rq <<'SPARQL'
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?keyStageLabel ?year ?yearLabel ?lowerAge ?upperAge WHERE {
  ?year a natcurric:YearGroup ;
        rdfs:label ?yearLabel ;
        natcurric:isYearGroupOf ?keyStage ;
        natcurric:lowerAgeBoundary ?lowerAge ;
        natcurric:upperAgeBoundary ?upperAge .
  ?keyStage rdfs:label ?keyStageLabel .
}
ORDER BY ?lowerAge
SPARQL

curl \
    -H "Content-Type: application/sparql-query" \
    -H "Accept: text/csv" \
    --data-binary @years.rq \
    "${NATCURRIC_SPARQL_ENDPOINT}"
```

This returns the 11 year groups (`nat:year-1` to `nat:year-11`) as CSV, each with its key stage
and age range.

## Example queries

Each of these can be sent with any of the code above.

### Content descriptors containing a word

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT DISTINCT ?content ?label ?subjectLabel WHERE {
  ?content a natcurric:ContentDescriptor ;
           skos:prefLabel ?label .
  FILTER(CONTAINS(LCASE(STR(?label)), "photosynthesis"))
  ?contentGroup natcurric:includesContentDescriptor ?content ;
                natcurric:isContentGroupOf ?scheme .
  ?scheme natcurric:isSchemeOf ?subject .
  ?subject rdfs:label ?subjectLabel .
}
ORDER BY ?subjectLabel ?label
```

### All content descriptors of a subject, by key stage

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT DISTINCT ?keyStageLabel ?content ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-mathematics ;
          natcurric:coversKeyStage ?keyStage .
  ?keyStage rdfs:label ?keyStageLabel .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:includesContentDescriptor ?content .
  ?content skos:prefLabel ?label .
}
ORDER BY ?keyStageLabel ?label
```

### The sub-content descriptors of a content descriptor

```sparql
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT ?sub ?label WHERE {
  nat:contentdescriptor-the-dawn-of-civilisation-the-emergence-of-the-first-cities-3c99ab03
      skos:narrower ?sub .
  ?sub skos:prefLabel ?label .
  # Keep the English label: a word list item also has French, Spanish and German ones.
  FILTER (LANG(?label) = "en")
}
ORDER BY ?label
```

### A subject's knowledge taxonomy: strands and sub-strands

A strand holds sub-strands or content descriptors. This counts the content descriptors of each
sub-strand, and those of each strand that has no sub-strands, which is listed with no
sub-strand.

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>

SELECT ?strandLabel ?subStrandLabel (COUNT(?content) AS ?descriptors) WHERE {
  ?strand skos:broader nat:discipline-history ;
          skos:prefLabel ?strandLabel .
  ?content a natcurric:ContentDescriptor ;
           skos:broader+ ?strand .
  OPTIONAL {
    ?content skos:broader ?subStrand .
    ?subStrand a natcurric:SubStrand ;
               skos:prefLabel ?subStrandLabel .
  }
}
GROUP BY ?strandLabel ?subStrandLabel
ORDER BY ?strandLabel ?subStrandLabel
```

### A subject's aims

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?aim ?position ?label WHERE {
  nat:subject-history natcurric:hasAim ?aim .
  ?aim natcurric:aimPosition ?position ;
       rdfs:label ?label .
}
ORDER BY ?position
```

### The schemes of a key stage, with their descriptions

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?scheme ?label ?description WHERE {
  ?scheme a natcurric:Scheme ;
          rdfs:label ?label ;
          natcurric:coversKeyStage nat:key-stage-2 .
  OPTIONAL { ?scheme dcterms:description ?description }
}
ORDER BY ?label
```

## Things to know when writing queries

### Labels: `rdfs:label` or `skos:prefLabel`

| Classes | Label property |
|---|---|
| `Curriculum`, `SubjectGroup`, `Subject`, `Aim`, `SubjectPracticeGroup`, `SubjectPractice`, `SubjectPracticeStatement`, `Scheme`, `ContentGroup`, `Phase`, `KeyStage`, `YearGroup`, `SupportingGuidance`, `Example`, `ContentSelectionGuidance` | `rdfs:label` |
| `Discipline`, `Strand`, `SubStrand`, `ContentDescriptor`, `WordList`, `Phoneme`, `SubContentDescriptor`, `WordListItem`, `GlossaryTerm`, `PupilTier`, `StatutoryStatus` (SKOS concepts), and the concept schemes `KnowledgeTaxonomy` and `Glossary` | `skos:prefLabel` |

Labels are in English, with the language tag `@en`; a word list item also has a
`skos:prefLabel` in French, Spanish and German. A supporting guidance entry or example is
labelled with its list and position, such as "Example - 2", and a subject practice statement
with its position, such as "Statement - 1"; its text is its `dcterms:description`.

### Withdrawn content

Content withdrawn in a release stays in the data with its identifier and label, marked
`owl:deprecated true`, and loses its links to the rest of the curriculum. A query that follows
links leaves it out on its own; a query that reads only labels or classes, such as the list of
subjects, needs `FILTER NOT EXISTS { ?subject owl:deprecated true }` (with
`PREFIX owl: <http://www.w3.org/2002/07/owl#>`) to leave it out.
[Keeping up to date](keeping-up-to-date.md#finding-withdrawn-content) shows how to find it.

### Each link is stored in one direction

Each link between two resources is stored once, in one direction. The ontology names the other
direction (`owl:inverseOf`), but a SPARQL endpoint without reasoning does not add the other, so
a query must follow the stored direction:

| Stored link | Write | Not |
|---|---|---|
| Subject to subject group | `?subject natcurric:isSubjectOf ?group` | `?group natcurric:hasSubject ?subject` |
| Scheme to subject | `?scheme natcurric:isSchemeOf ?subject` | `?subject natcurric:hasScheme ?scheme` |
| Content group to scheme | `?contentGroup natcurric:isContentGroupOf ?scheme` | `?scheme natcurric:hasContentGroup ?contentGroup` |
| Scheme to key stage | `?scheme natcurric:coversKeyStage ?keyStage` | `?keyStage natcurric:isKeyStageCoveredBy ?scheme` |
| Content group to year group | `?contentGroup natcurric:coversYearGroup ?year` | `?year natcurric:isYearGroupCoveredBy ?contentGroup` |
| Content group to content descriptor | `?contentGroup natcurric:includesContentDescriptor ?content` | `?content natcurric:isContentDescriptorIncludedBy ?contentGroup` |
| Year group to key stage | `?year natcurric:isYearGroupOf ?keyStage` | `?keyStage natcurric:hasYearGroup ?year` |
| Subject to aim | `?subject natcurric:hasAim ?aim` | `?aim natcurric:isAimOf ?subject` |

Within a knowledge taxonomy, SKOS links are stored both ways: `skos:broader` and `skos:narrower`.
More example queries are in [SPARQL examples](sparql-examples.md).

## Reading the JSON results

`SELECT` results in JSON follow the
[SPARQL 1.1 Query Results JSON Format](https://www.w3.org/TR/sparql11-results-json/). One row
of the subjects query above:

```json
{
  "head": { "vars": ["subject", "label", "groupLabel"] },
  "results": {
    "bindings": [
      {
        "subject": {
          "type": "uri",
          "value": "https://nationalcurriculum.uk/id/2028/subject-biology"
        },
        "label": { "type": "literal", "xml:lang": "en", "value": "Biology" },
        "groupLabel": { "type": "literal", "xml:lang": "en", "value": "The sciences" }
      }
    ]
  }
}
```

The other formats are listed under [Choosing a format](#choosing-a-format).

## Choosing a format

On your own SPARQL endpoint you choose the format of the response with the HTTP `Accept` header
of the request. The server converts the data you loaded into the format you ask for, so these
are formats of its responses, not files of the release; the release files are listed under
[Getting the data](https://github.com/oaknational/national-curriculum-dataset#getting-the-data).
Fuseki returns every format below; other servers may return fewer.

### Response formats

#### RDF formats, for `DESCRIBE` and `CONSTRUCT`

| Format | `Accept` header | Good for |
|---|---|---|
| Turtle | `text/turtle` | Reading, and loading into RDF tools |
| JSON-LD | `application/ld+json` | JavaScript and JSON tools |
| RDF/XML | `application/rdf+xml` | Older RDF tools |
| N-Triples | `application/n-triples` | Line-by-line processing |

#### Result formats, for `SELECT` and `ASK`

| Format | `Accept` header | Good for |
|---|---|---|
| JSON | `application/sparql-results+json` | Applications |
| XML | `application/sparql-results+xml` | XML tools |
| CSV | `text/csv` | Spreadsheets (`SELECT` only) |
| TSV | `text/tab-separated-values` | Data processing (`SELECT` only) |

Check the `Content-Type` header of the response to see which format you received.

### `DESCRIBE`: everything stated about one resource

```bash
curl \
    -H "Content-Type: application/sparql-query" \
    -H "Accept: text/turtle" \
    --data "DESCRIBE <https://nationalcurriculum.uk/id/2028/key-stage-3>" \
    "${NATCURRIC_SPARQL_ENDPOINT}"
```

The response holds these statements (the server's prefixes and layout may differ):

```turtle
@prefix natcurric: <https://nationalcurriculum.uk/def/natcurric/> .
@prefix nat: <https://nationalcurriculum.uk/id/2028/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

nat:key-stage-3 a natcurric:KeyStage ;
    rdfs:label "Key Stage 3"@en ;
    rdfs:comment "Key stage 3: years 7 to 9 (ages 11 to 14)."@en ;
    skos:notation "KS3" ;
    natcurric:isKeyStageOf nat:phase-secondary ;
    natcurric:lowerAgeBoundary "11"^^xsd:nonNegativeInteger ;
    natcurric:upperAgeBoundary "14"^^xsd:positiveInteger .
```

For the same data in JSON-LD, RDF/XML or N-Triples, change only the `Accept` header.

`DESCRIBE` returns the statements made about the resource itself. Each link is stored in one
direction only (see
[Each link is stored in one direction](#each-link-is-stored-in-one-direction)), and an endpoint
without reasoning adds nothing, so links stored on other resources are not included. For
example, `DESCRIBE` of `nat:subject-history` gives the subject's own statements, such as its
label, aims, strands and subject group, but not its schemes, because each scheme states
`natcurric:isSchemeOf` the subject. Use `CONSTRUCT` to collect those.

### `CONSTRUCT`: the RDF you choose

This returns the three history schemes with their labels and key stages, as JSON-LD:

```bash
cat > history-schemes.rq <<'SPARQL'
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

CONSTRUCT {
  ?scheme a natcurric:Scheme ;
          rdfs:label ?label ;
          natcurric:isSchemeOf nat:subject-history ;
          natcurric:coversKeyStage ?keyStage .
}
WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-history ;
          rdfs:label ?label ;
          natcurric:coversKeyStage ?keyStage .
}
SPARQL

curl \
    -H "Content-Type: application/sparql-query" \
    -H "Accept: application/ld+json" \
    --data-binary @history-schemes.rq \
    "${NATCURRIC_SPARQL_ENDPOINT}"
```

### `SELECT`: results as a table

```bash
cat > subjects.rq <<'SPARQL'
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?subject ?label WHERE {
  ?subject a natcurric:Subject ;
           rdfs:label ?label .
}
ORDER BY ?label
SPARQL

curl \
    -H "Content-Type: application/sparql-query" \
    -H "Accept: text/csv" \
    --data-binary @subjects.rq \
    "${NATCURRIC_SPARQL_ENDPOINT}"
```

The CSV has a header row (`subject,label`) and one row for each of the 17 subjects. Change the
`Accept` header to `application/sparql-results+json` for JSON.

### Code examples for choosing a format

#### Python: `DESCRIBE` into an rdflib graph

Uses [Requests](https://requests.readthedocs.io/en/latest/) and
[rdflib](https://rdflib.readthedocs.io/en/stable/) (`pip install requests rdflib`).

```python
import os

import requests
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

ENDPOINT = os.environ["NATCURRIC_SPARQL_ENDPOINT"]
SUBJECT = URIRef("https://nationalcurriculum.uk/id/2028/subject-biology")

response = requests.post(
    ENDPOINT,
    data=f"DESCRIBE <{SUBJECT}>".encode("utf-8"),
    headers={"Content-Type": "application/sparql-query", "Accept": "text/turtle"},
    timeout=60,
)
response.raise_for_status()

graph = Graph().parse(data=response.text, format="turtle")
print("Label:", graph.value(SUBJECT, RDFS.label))
for predicate, value in sorted(graph.predicate_objects(SUBJECT)):
    print(predicate, value)
```

#### JavaScript (Node.js): `CONSTRUCT` as JSON-LD

The layout of JSON-LD can vary (one object, or a list under `@graph`, with or without
prefixes). Expanding it with the [jsonld](https://github.com/digitalbazaar/jsonld.js) library
(`npm install jsonld`) gives one predictable shape, keyed by full IRIs.

```javascript
import jsonld from 'jsonld';

const ENDPOINT = process.env.NATCURRIC_SPARQL_ENDPOINT;

const RDFS_LABEL = 'http://www.w3.org/2000/01/rdf-schema#label';
const COVERS_KEY_STAGE = 'https://nationalcurriculum.uk/def/natcurric/coversKeyStage';

const query = `
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

CONSTRUCT {
  ?scheme rdfs:label ?label ;
          natcurric:coversKeyStage ?keyStage .
}
WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-history ;
          rdfs:label ?label ;
          natcurric:coversKeyStage ?keyStage .
}
`;

const response = await fetch(ENDPOINT, {
  method: 'POST',
  body: query,
  headers: {
    'Content-Type': 'application/sparql-query',
    Accept: 'application/ld+json',
  },
});
if (!response.ok) {
  throw new Error(`SPARQL request failed: ${response.status} ${response.statusText}`);
}

const expanded = await jsonld.expand(await response.json());
for (const node of expanded) {
  const label = node[RDFS_LABEL]?.[0]?.['@value'];
  const keyStage = node[COVERS_KEY_STAGE]?.[0]?.['@id'];
  console.log(`${label}: ${node['@id']} (${keyStage})`);
}
```

Save it as an ES module (for example `history-schemes.mjs`) and run
`node history-schemes.mjs`.

### The HTTP exchange

A request:

```http
POST /national-curriculum-2028/sparql HTTP/1.1
Host: localhost:3030
Content-Type: application/sparql-query
Accept: text/turtle

DESCRIBE <https://nationalcurriculum.uk/id/2028/key-stage-3>
```

The response's `Content-Type` header names the format of the body, for example
`text/turtle; charset=utf-8`.

### When a format does not come back as expected

#### `DESCRIBE` returns nothing

Check that the IRI is in the dataset, spelled exactly:

```sparql
ASK { <https://nationalcurriculum.uk/id/2028/subject-biology> ?p ?o }
```

IRIs are case-sensitive, and the 2028 IRIs start `https://nationalcurriculum.uk/id/2028/`.

#### The response will not parse

Make the parser match the `Content-Type` of the response. In rdflib, after a request such as
the `DESCRIBE` example above:

```python
from rdflib import Graph

PARSERS = {
    "text/turtle": "turtle",
    "application/ld+json": "json-ld",
    "application/rdf+xml": "xml",
    "application/n-triples": "nt",
}

media_type = response.headers["Content-Type"].split(";")[0].strip()
graph = Graph().parse(data=response.text, format=PARSERS[media_type])
```

## Handling errors

```python
import os

import requests

ENDPOINT = os.environ["NATCURRIC_SPARQL_ENDPOINT"]

try:
    response = requests.post(
        ENDPOINT,
        data=b"SELECT * WHERE { ?s ?p ?o } LIMIT 10",
        headers={
            "Content-Type": "application/sparql-query",
            "Accept": "application/sparql-results+json",
        },
        timeout=30,
    )
    response.raise_for_status()
    rows = response.json()["results"]["bindings"]
    print(f"Found {len(rows)} results")
except requests.exceptions.ConnectionError:
    print(f"No server answered at {ENDPOINT}: check that it is running, and the address")
except requests.exceptions.Timeout:
    print("The query timed out: add a LIMIT or narrow the query")
except requests.exceptions.HTTPError as error:
    if error.response.status_code == 400:
        print(f"The query is not valid SPARQL: {error.response.text}")
    else:
        print(f"HTTP error: {error}")
```

| Status | Meaning |
|---|---|
| 400 | The query has a syntax error; the response body says where |
| 503 | Your server is starting up or overloaded; try again shortly |

## Querying the release files directly in Python

You can also load the whole dataset in Python and query it without any server. For example,
with [rdflib](https://rdflib.readthedocs.io/en/stable/) (`pip install rdflib`) and the merged
Turtle file:

```python
from rdflib import Graph

graph = Graph().parse("national-curriculum-2028.ttl", format="turtle")

QUERY = """
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?subject ?label WHERE {
  ?subject a natcurric:Subject ;
           rdfs:label ?label .
}
ORDER BY ?label
"""

for subject, label in graph.query(QUERY):
    print(f"{label}: {subject}")
```

The same queries work on the local file as on an endpoint. Parsing the whole dataset takes
about a second.

## Writing queries efficiently

- Add a `LIMIT` while you develop a query.
- Cache results that do not change: the data changes only with a new release.
