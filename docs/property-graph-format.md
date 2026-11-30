# Property graph format (CSV)

## Purpose and audience

The property graph distribution is the draft national curriculum dataset as nodes and relationships,
in two CSV files, for graph databases and graph analysis tools. Most graph databases' bulk
loaders read CSV, and so do network analysis tools, data frames and spreadsheets.

| File | What it holds |
|---|---|
| `national-curriculum-2028-graph-nodes.csv` | One row per node |
| `national-curriculum-2028-graph-relationships.csv` | One row per relationship |
| `national-curriculum-2028-graph-metadata.json` | The [CSV on the Web (CSVW)](https://www.w3.org/TR/tabular-metadata/) metadata of both files: each column's datatype, separator and language, the ontology term it holds, the nodes' key and the relationships' references to it |

The files are UTF-8 CSV as [RFC 4180](https://www.rfc-editor.org/info/rfc4180/) describes it: a
header row, commas between cells, double quotes around a cell that holds a comma, a quote or a
line break, and CRLF line endings. A text value may hold line breaks.

## How the graph relates to the RDF

The CSV files hold the same data as the RDF release files (Turtle, N-Triples, TriG, N-Quads and
JSON-LD), in property graph terms:

| RDF | Property graph |
|---|---|
| An entity (an IRI typed with an ontology class) | A node |
| Its `rdf:type` | The node's labels |
| A literal value (text, number, date) | A node property: a column of the nodes file |
| A link from one entity to another | A relationship |

## Nodes

| Column | Datatype | What it holds |
|---|---|---|
| `id` | IRI | The entity's IRI, unique in the file |
| `labels` | text, several separated by `\|` | The local names of the entity's classes, such as `ContentDescriptor\|WordList` |
| One column per property | text, integer or boolean | The property's values; empty where the node has none |

```csv
id,labels,aimPosition,…,name,…
https://nationalcurriculum.uk/id/2028/strand-history-substantive-knowledge-in-history,Strand,,…,Substantive knowledge in history,…
```

### Property columns

- A column is named after the local name of the RDF predicate, such as `aimPosition` or
  `descriptorStem`. The CSVW metadata gives each column's full predicate IRI.
- `rdfs:label` and `skos:prefLabel` are both written as `name`, and `rdfs:comment`,
  `skos:definition` and `dcterms:description` as `description`: graph tools expect a `name`,
  and no entity has more than one of them. The metadata lists the predicates each of these
  columns holds.
- `name` is in English. A word list item's French, Spanish and German labels are `name_fr`,
  `name_es` and `name_de`, and a phoneme's graphemes in each language are `graphemes_fr`,
  `graphemes_es` and `graphemes_de`. An example's text may be in English, French, Spanish or
  German, and its `language` column says which (`en`, `fr`, `es`, `de`).
- A cell with several values separates them with `|`, which no value in the data contains. The
  metadata names the separator of every column that can hold several values.
- Integers are written as digits, booleans as `true` or `false`, and dates and text as they are
  in the RDF.

## Relationships

| Column | Datatype | What it holds |
|---|---|---|
| `start_id` | IRI | The node the relationship starts at |
| `end_id` | IRI | The node it ends at |
| `type` | text | The local name of the RDF predicate, such as `broader` or `isContentGroupOf`; the metadata gives each type's full predicate IRI |

```csv
start_id,end_id,type
https://nationalcurriculum.uk/id/2028/strand-history-substantive-knowledge-in-history,https://nationalcurriculum.uk/id/2028/discipline-history,broader
```

Relationships have no properties. Each link is written in the direction the RDF states it (for
example `isContentGroupOf`, from a content group to its scheme); the inverse is not written, so
follow a relationship backwards to go the other way. SKOS hierarchy links are stated in both
directions (`broader` and `narrower`, `topConceptOf` and `hasTopConcept`).

These RDF predicates are not relationships: `rdf:type` (it gives the labels), the ontology's own
structure (`rdfs:subClassOf`, `rdfs:subPropertyOf`, `rdfs:domain`, `rdfs:range`,
`owl:inverseOf`, `owl:equivalentClass`, `owl:onProperty`, `owl:someValuesFrom`,
`owl:allValuesFrom`, RDF lists) and file versioning (`owl:imports`, `owl:versionIRI`,
`owl:priorVersion`).

## Loading the files

A bulk loader usually wants its own names for the key columns: one for the node id, one for
the labels, and the start, end and type of a relationship. Map `id`, `labels`, `start_id`,
`end_id` and `type` to them in the loader's configuration, or rename the header row. Tell the
loader that `|` separates the values of `labels` and of any column the metadata gives a
separator. Load the nodes first: every `start_id` and `end_id` is an `id` in the nodes file.

The files are written in a fixed order (nodes by `id`, columns by name, relationships by
`start_id`, `end_id` and `type`), so the same data always gives the same bytes, and the release's
checksums can be reproduced.

---

## Node labels (classes)

Classes are found from the `owl:Class` and `rdfs:Class` declarations of the ontology. `skos:ConceptScheme` instances are data nodes too. Every node has a `name` unless stated otherwise; `description` is listed where the class has one.

### Programme structure

| Label | Properties | Relationships (outgoing) |
|---|---|---|
| `Curriculum` | `name` | — (reached from each `SubjectGroup` by `isSubjectGroupOf`) |
| `SubjectGroup` | `name` | `coversDiscipline` → `Discipline`, `isSubjectGroupOf` → `Curriculum` |
| `Subject` | `name`, `subjectRationale`, `technologicalToolsAndDataSets` (optional) | `isSubjectOf` → `SubjectGroup`, `hasAim` → `Aim`, `coversStrand` → `Strand`, `hasGlossary` → `Glossary` (optional), `hasSubjectPracticeGroup` → `SubjectPracticeGroup` (optional) |
| `Aim` | `name` (the aim's text), `aimPosition` (1, 2, … within its subject) | — (reached from its `Subject` by `hasAim`) |
| `Scheme` | `name`, `description` (optional) | `isSchemeOf` → `Subject`, `coversKeyStage` → `KeyStage` |
| `ContentGroup` | `name` | `isContentGroupOf` → `Scheme` (one, or two for RSHE content taught once across KS1 and KS2, or KS3 and KS4), `includesStrandOrSubStrand` → `Strand` or `SubStrand` (the one that holds its content descriptors), `coversYearGroup` → `YearGroup` (none, one, or consecutive years), `includesContentDescriptor` → `ContentDescriptor` |

### Temporal structure

| Label | Properties | Relationships (outgoing) |
|---|---|---|
| `Phase` | `name`, `description`, `lowerAgeBoundary`, `upperAgeBoundary` | — |
| `KeyStage` | `name`, `description`, `lowerAgeBoundary`, `upperAgeBoundary` | `isKeyStageOf` → `Phase` |
| `YearGroup` | `name`, `description`, `lowerAgeBoundary`, `upperAgeBoundary` | `isYearGroupOf` → `KeyStage` |

### Knowledge taxonomy

| Label | Properties | Relationships (outgoing) |
|---|---|---|
| `ConceptScheme`, `KnowledgeTaxonomy` | `name` | `hasTopConcept` → `Discipline` |
| `Discipline` | `name` | `topConceptOf`, `inScheme` → `KnowledgeTaxonomy`; `narrower` → `Strand` |
| `Strand` | `name`, `description` (optional), `descriptorStem` (optional) | `broader` → `Discipline`, `narrower` → `SubStrand` or `ContentDescriptor` (one or the other, never both), `inScheme` |
| `SubStrand` | `name`, `description` (optional), `descriptorStem` (optional) | `broader` → `Strand`, `narrower` → `ContentDescriptor`, `inScheme` |
| `ContentDescriptor` | `name`, `descriptorConnector` (optional), `graphemes_fr`, `graphemes_es`, `graphemes_de` (a phoneme's graphemes, optional) | `broader` → `SubStrand`, or → `Strand` where the strand has no sub-strands, `hasContentSelectionGuidance` → `ContentSelectionGuidance` (optional), `narrower` → `SubContentDescriptor`, `hasSupportingGuidance` → `SupportingGuidance`, `hasExample` → `Example`, `hasPupilTier` → `PupilTier`, `hasStatutoryStatus` → `StatutoryStatus`, `inScheme` |
| `SubContentDescriptor` | `name`, `descriptorConnector` (optional), `name_fr`, `name_es`, `name_de` (a word list item's translations, optional) | `broader` → `ContentDescriptor`, `hasSupportingGuidance` → `SupportingGuidance`, `hasExample` → `Example`, `hasPupilTier` → `PupilTier`, `hasStatutoryStatus` → `StatutoryStatus`, `inScheme` |
| `SupportingGuidance` | `name` (its list and position, e.g. "Guidance - 1"), `description` (its text), `guidancePosition` (1, 2, … within its descriptor's guidance) | — (reached from its descriptor by `hasSupportingGuidance`) |
| `Example` | `name` (e.g. "Example - 1"), `description` (its text), `language` (`en`, `fr`, `es` or `de`), `examplePosition` (1, 2, … within its descriptor's or glossary term's examples) | — (reached from its descriptor or glossary term by `hasExample`) |
| `PupilTier` | `name`, `description` | — (two nodes, from the ontology, reached from each descriptor by `hasPupilTier`) |
| `StatutoryStatus` | `name`, `description` | — (four nodes, from the ontology, reached by `hasStatutoryStatus` from every node of curriculum content, in the programme structure as well as the knowledge taxonomy) |
| `ContentSelectionGuidance` | `name`, `description` (its text) | — (reached by `hasContentSelectionGuidance` from each content descriptor whose non-statutory sub-content descriptors it guides the selection of) |

A word list is a `ContentDescriptor` node with the label `WordList` too, and each of its
entries a `SubContentDescriptor` node with the label `WordListItem` too; a phoneme is a
`ContentDescriptor` node with the label `Phoneme` too, and its example words are its `Example`
nodes, one per language. Each node has one label per class it is typed with.

### Glossaries

| Label | Properties | Relationships (outgoing) |
|---|---|---|
| `ConceptScheme`, `Glossary` | `name` (e.g. "English glossary"), `description` | `hasTopConcept` → `GlossaryTerm` |
| `GlossaryTerm` | `name` (the term), `description` (its definition) | `topConceptOf`, `inScheme` → `Glossary`; `hasExample` → `Example` |

A subject reaches its glossary by `hasGlossary`. Term names are unique within a glossary, not
across glossaries ("Repetition" is a term of both English and computing).

### Subject practices

| Label | Properties | Relationships (outgoing) |
|---|---|---|
| `SubjectPracticeGroup` | `name` (its title, e.g. "Mathematical practices"), `description` (its introduction), `note` (optional) | `hasSubjectPractice` → `SubjectPractice` |
| `SubjectPractice` | `name` (e.g. "Mathematical thinking"), `subjectPracticePosition` (1, 2, … within its group) | `hasSubjectPracticeStatement` → `SubjectPracticeStatement` |
| `SubjectPracticeStatement` | `name` (its position, e.g. "Statement - 1"), `description` (its text), `subjectPracticeStatementPosition` (1, 2, … within its practice) | — (reached from its practice by `hasSubjectPracticeStatement`) |

A subject reaches its practice group by `hasSubjectPracticeGroup`; mathematics, English and
physical education have one.

---

## Example: reading the files in Python

The standard library is enough:

```python
import csv

with open("national-curriculum-2028-graph-nodes.csv", encoding="utf-8", newline="") as f:
    nodes = {row["id"]: row for row in csv.DictReader(f)}
with open("national-curriculum-2028-graph-relationships.csv", encoding="utf-8", newline="") as f:
    relationships = list(csv.DictReader(f))

# Every strand
strands = [n for n in nodes.values() if "Strand" in n["labels"].split("|")]

# The supporting guidance of every descriptor: (descriptor, guidance text)
guidance = [
    (nodes[r["start_id"]]["name"], nodes[r["end_id"]]["description"])
    for r in relationships
    if r["type"] == "hasSupportingGuidance"
]
```
