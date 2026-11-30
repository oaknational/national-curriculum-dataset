# Standards compliance

This document lists the standards that the dataset of the draft national curriculum in England (2028) and
its ontology use, and exactly how each one is used. It also describes the quality checks and the
distribution formats.

It covers the **2028 dataset only** (`data/natcurric-2028/`), with the ontology and SHACL
constraints in `ontology/`. The dataset is generated from a snapshot of the Department for
Education's curriculum database, apart from `curriculum.ttl` and `temporal-structure.ttl`,
which are written for this dataset. The catalog gives each release's version and the dataset's
status.

## Summary

| Standard | How it is used |
|---|---|
| RDF 1.1 and Turtle | Every file is Turtle 1.1, written in a fixed, deterministic layout |
| OWL 2 | File headers (`owl:Ontology`), class and property declarations, inverses, versions, deprecation |
| SKOS | The knowledge taxonomy and the subject glossaries are SKOS concept schemes |
| SHACL | SHACL Core shapes, plus six SPARQL constraints, validate the data |
| Dublin Core and DCMI Terms | Titles, descriptions, creator, licence, rights, dates |
| VANN | Preferred namespace prefix and IRI of the ontology and the shapes |
| DCAT, ADMS, PROV, FOAF, SPDX, VoID | The dataset catalog (`data/natcurric-2028/catalog.ttl`) |
| Government URI pattern | Every IRI is on `https://nationalcurriculum.uk`: definitions under `/def/`, things under `/id/` |
| Semantic Versioning | Dataset, ontology and shapes versions |
| Open Government Licence v3.0 | The licence of every file |

The dataset does not use Schema.org, and it does not link to other curriculum or education
vocabularies.

## RDF 1.1 and Turtle

Every file in `ontology/` and `data/natcurric-2028/` is [RDF 1.1 Turtle](https://www.w3.org/TR/turtle/).
The committed Turtle files are the golden source of the data; every other format is generated
from them (see [Distributions](#distributions)).

The files are written in one fixed layout, so that the same content always gives byte-identical
files and a change to the data shows as a readable `git diff`:

- one fixed prefix block, in the same order in every file (the catalog alone adds `dcat`,
  `adms`, `foaf`, `spdx` and `void`, and the ontology and the shapes add those of the
  vocabularies they use, such as `vann` and `sh`);
- entity blocks sorted by IRI, predicates sorted with `a` first, objects sorted and
  de-duplicated;
- every literal on one line, with line breaks that belong to the value escaped as `\n` (the
  SPARQL queries in the shapes excepted);
- no blank nodes, and no per-entity timestamps.

Every release is checked against these rules. The generated files are rebuilt and must match
the committed ones byte for byte, and every file, the ontology and shapes included, is checked
for blank nodes, literals on one line and per-entity timestamps (in the ontology and the
shapes, blank nodes appear only inside `owl:unionOf` class expressions and SHACL lists and
paths).

Each supporting guidance entry is a `natcurric:SupportingGuidance` resource, and each example a
`natcurric:Example` resource, with its text in `dcterms:description`, a short `rdfs:label`
naming its list and position ("Guidance - 1", "Example - 2") and its position
(`natcurric:guidancePosition`, `natcurric:examplePosition`). The links to them,
`natcurric:hasSupportingGuidance` and `natcurric:hasExample`, are object properties: they link
to resources. They are not sub-properties of `skos:note` and `skos:example`, because SKOS
declares those as annotation properties, notes for people that reasoners ignore. An object
property beneath an annotation property is not allowed in OWL 2 DL, the part of OWL 2 that
reasoners and ontology editors such as Protégé fully support, so the ontology could no longer be
used with them.

## Namespaces and identifiers

| Prefix | Namespace | Holds |
|---|---|---|
| `natcurric:` | `https://nationalcurriculum.uk/def/natcurric/` | Ontology classes and properties |
| `natshapes:` | `https://nationalcurriculum.uk/def/natcurric-shapes/` | SHACL shapes |
| `nat:` | `https://nationalcurriculum.uk/id/2028/` | 2028 data entities and file headers |
| (none) | `https://nationalcurriculum.uk/id/dataset/2028` | The dataset, its components and its releases (catalog) |

Entity IRIs are `nat:{type}-{slug}`, where the slug is the source database's slug, for example
`nat:subject-mathematics`, `nat:scheme-ks2-mathematics` and `nat:discipline-english`. The
formats of every kind of entity, and the exceptions, are listed in the
[data model's IRIs section](user-guide/data-model.md#iris).

No two entities share an IRI.

These rules apply only when an IRI is first minted. After that, an entity keeps its IRI when
its title, slug or source id changes, and an IRI is never reused. The data does not carry the
source database's ids.

### IRIs on nationalcurriculum.uk

All IRIs are on `https://nationalcurriculum.uk`, the domain the UK government has agreed to use
for publishing the draft national curriculum (2028), and follow the government pattern for URI sets: the ontology
and its shapes under `/def/` and the things the data describes under `/id/`; the pattern keeps
`/doc/` for the pages that describe them.

This is a **draft** dataset: its IRIs may change before the final publication of the refreshed
national curriculum. Who maintains them after that, and how they come to resolve, will be set out when the curriculum is published.

The draft establishes **unique IRIs, which may change and do not resolve**: nothing
answers them on `nationalcurriculum.uk` during the draft. They identify the dataset's entities all the
same; to get the data about an entity, use the release files. How the IRIs
resolve will be set out when the curriculum is published. The aim is a small linked-data service on
the domain that loads a released copy of the dataset and answers each IRI itself, in HTML for
people and in RDF formats for software.

## OWL 2

The ontology (`ontology/national-curriculum-ontology.ttl`) uses a small part of
[OWL 2](https://www.w3.org/TR/owl2-overview/), to declare terms rather than to support
reasoning.

What is used:

- **File headers.** Every file, the ontology, the shapes and each data file, has an
  `owl:Ontology` header with `owl:versionInfo` and `owl:versionIRI` (`{file IRI}/{version}`).
  Data files name the ontology and the files they depend on with `owl:imports`. From the first
  release, every file but the catalog has `dcterms:created` and `dcterms:issued`, and from the
  second it names the version before it with `owl:priorVersion`. The ontology and the shapes
  take the dataset's version.
- **Declarations.** 28 classes (`owl:Class`), 42 object properties and 12 datatype properties,
  each with a label, a comment, `rdfs:isDefinedBy`, and a domain and range. Where a property
  applies to several classes, such as content descriptors and sub-content descriptors, its
  domain or range is an `owl:unionOf` of them.
- **Inverses.** Every object property but two declares its inverse with `owl:inverseOf`;
  `natcurric:hasPupilTier` and `natcurric:hasStatutoryStatus`, which classify content by a fixed
  value, have none. The data states each link in one direction only, on the entity that owns it, for example
  `natcurric:isSchemeOf` from a scheme to its subject. The other direction (here
  `natcurric:hasScheme`) is not written: it can be inferred from the ontology, and a SPARQL query
  can follow a link backwards with an inverse path (`^natcurric:isSchemeOf`).
- **Subclasses of SKOS.** The taxonomy classes are subclasses of `skos:ConceptScheme` or
  `skos:Concept` (see [SKOS](#skos)).
- **Deprecation.** From the first release, an entity removed from the source is kept, marked
  `owl:deprecated true`, in a `*-withdrawn.ttl` file beside its component's file.

What is not used: OWL restrictions, cardinality axioms, property characteristics (functional,
transitive and so on), disjointness and equivalence. Cardinalities and other rules on the data
are SHACL shapes instead, and no OWL reasoner is needed to use the data.

Term names follow a naming policy: for example, an inverse is named after its
range (`natcurric:isKeyStageCoveredBy`, not `isCoveredByScheme`).

## SKOS

The knowledge taxonomy and the subject glossaries use [SKOS](https://www.w3.org/TR/skos-reference/):

| Ontology class | SKOS class | In the 2028 data |
|---|---|---|
| `KnowledgeTaxonomy`, `Glossary` | subclass of `skos:ConceptScheme` | `nat:knowledge-taxonomy`, and one `nat:glossary-{subject-slug}` per subject with a glossary |
| `Discipline`, `Strand`, `SubStrand`, `ContentDescriptor`, `SubContentDescriptor`, `GlossaryTerm` | subclass of `skos:Concept` | Every entity of these classes |
| `WordList`, `WordListItem` | subclass of `ContentDescriptor`, `SubContentDescriptor` | The word lists and their items, typed with both classes |
| `Phoneme` | subclass of `ContentDescriptor` | The phonemes taught in languages, typed with both classes |
| `PupilTier`, `StatutoryStatus` | subclass of `skos:Concept` | Their values, declared in the ontology |

The data uses:

- `skos:prefLabel` (in English) and, where the source gives one, `skos:definition`; a
  word list item also has a `skos:prefLabel` in French, Spanish and German, at most one per
  language, as SKOS requires;
- `skos:inScheme` on every concept;
- `skos:broader` and `skos:narrower`, both stated, for the hierarchy
  discipline → strand → sub-strand → content descriptor → sub-content descriptor, where a
  strand without sub-strands holds its content descriptors itself;
- `skos:topConceptOf` and `skos:hasTopConcept`, both stated: disciplines are the top concepts
  of the knowledge taxonomy, and every glossary term is a top concept of its flat glossary.

The programme structure (the curriculum, subjects, aims, schemes, content groups) and the
temporal structure (phases, key stages, year groups) are not SKOS concepts; they use
`rdfs:label` and `rdfs:comment`. Key stages and year groups use `skos:notation` for their codes
("KS1", "Y1"); SKOS gives it no domain, so it needs no concept.

Not used: `skos:notation` on concepts, and `skos:OrderedCollection`. Sibling
order is not represented, except in five lists whose order is part of the content: a
subject's aims, a subject's practices, a practice's statements, a descriptor's supporting
guidance, and the examples of a descriptor or glossary term. Each entry states its position,
counting from 1 (`natcurric:aimPosition`, `natcurric:subjectPracticePosition`,
`natcurric:subjectPracticeStatementPosition`, `natcurric:guidancePosition`,
`natcurric:examplePosition`).

## SHACL

The constraints are in `ontology/national-curriculum-constraints.ttl`, and are specific to the
2028 curriculum.

- **SHACL Core**, with one node shape per class (28), two node shapes on the subjects of a
  property (everything that states a statutory status, and everything that has graphemes), 15
  shared node shapes that other shapes refer to (one for each class that states a statutory
  status, and one for English text), and 140 property shapes. Every shape is named in the
  `natshapes:` namespace (`{Class}Shape`, `{Class}{Property}Shape`, `{Class}ValueShape`,
  `{Property}SubjectShape`), so a validation report names the rule that failed.
- **Six SPARQL constraints**, used only where Core cannot compare values on two nodes: a key
  stage's ages within its phase's, a year group's ages within its key stage's, a subject
  group's label equal to its discipline's preferred label, at most one scheme per subject and
  key stage, a content group's year groups within its schemes' key stages, and a content
  group's strand covered by its subject.
- **Severities.** Seven property shapes report a warning (for example, a subject with no scheme);
  all others report a violation.
- **No inference.** SHACL runs with the ontology added to the data graph, so that the shapes for
  a class also check its subclasses, and with RDFS inference off. With inference on, a
  property's range would make whatever a link points to a member of the range's class, so a link
  to the wrong kind of entity would pass the check of its class.
- **No violations.** A release is published only if the data has no SHACL violation; its
  validation report is one of the release files.

Before each release, the shapes themselves are also checked against the W3C's SHACL shapes for
shapes, every class but a withdrawn one is checked to be targeted by a shape, and every `natcurric:`
property the data uses to be constrained by one. The [validation guide](user-guide/validation.md)
describes what the shapes check and how to run them.

## Dublin Core, DCMI Terms and VANN

Every data file header, and the catalog's, carries the same metadata:

| Property | Value |
|---|---|
| `rdfs:label`, `dc:title` | The file's title, the same in both: "Draft national curriculum in England (2028) - {what the file is}" |
| `rdfs:comment`, `dcterms:description` | What the file holds, the same text in both |
| `dcterms:creator` | The Department for Education, by its IRI (the catalog names the publisher's IRI instead) |
| `dcterms:license` | Open Government Licence v3.0 |
| `dcterms:rights` | "Crown copyright"; the catalog, which the publisher writes, states the publisher's copyright ("Copyright © 2026 Oak National Academy.") |
| `dcterms:modified` | For generated files, the time the source snapshot was extracted |
| `dcterms:created`, `dcterms:issued` | Written from the first release, from the release record; not in the catalog |
| `dcterms:isPartOf` | The file's dataset component, from the first release; not in the catalog |
| `owl:imports` | The ontology, and the files whose entities the file refers to; the catalog imports nothing |

The ontology and shapes headers are hand-authored, apart from their release lines. They
name the same creator, the ontology states `bibo:status` (`"Draft"` until the final publication), and both carry
`vann:preferredNamespacePrefix` and `vann:preferredNamespaceUri` (`natcurric` and `natshapes`),
which vocabulary indexes read; the data files hold instance data, not vocabulary terms, so they
have none, and the catalog states the data namespace instead (`void:uriSpace`, below).

## The dataset catalog: DCAT, ADMS, PROV, FOAF, SPDX and VoID

`data/natcurric-2028/catalog.ttl` describes the dataset with
[DCAT 3](https://www.w3.org/TR/vocab-dcat-3/), and is checked against the
[DCAT-AP 3.0.0](https://semiceu.github.io/DCAT-AP/releases/3.0.0/) shapes before each release.

It describes the stable dataset `https://nationalcurriculum.uk/id/dataset/2028`:

- a `dcat:Catalog` with title (the formal title, "Draft national curriculum in England (2028):
  machine-readable dataset", without "Draft" from 1.0.0), description, `dcat:version`, `dcterms:modified`, licence,
  rights and publisher;
- `void:uriSpace` "https://nationalcurriculum.uk/id/2028/": every entity of the
  dataset has an IRI in this namespace;
- `dcterms:language` English (the EU language authority's `ENG`), `dcterms:spatial` England
  (the ONS statistical geography `E92000001`) and `foaf:homepage` the public repository; each
  release catalog states the language and area too;
- `dcat:keyword`, one for each keyword of the import config, in English, as DCAT-AP recommends
  for a dataset. Only the stable dataset states them, as data portals list it; a release's
  description never changes, so the releases and component versions have none;
- `adms:status` "under development" (`DEVELOP`) while the dataset is a draft, even after
  releases, and "completed" (`COMPLETED`) from the first stable release, 1.0.0. Both come from
  the EU Publications Office's
  [dataset status list](https://op.europa.eu/en/web/eu-vocabularies/concept-scheme/-/resource?uri=http://publications.europa.eu/resource/authority/dataset-status),
  for example `http://publications.europa.eu/resource/authority/dataset-status/DEVELOP`.
  DCAT 3 lets any resource have a status, a `skos:Concept`, and names this list as an example;
  the catalog describes each status it uses as a `skos:Concept`, with its English label
  (`skos:prefLabel`) and its list (`skos:inScheme`);
- `prov:wasDerivedFrom` a `prov:Entity` for the source snapshot, with its extraction time
  (`prov:generatedAtTime`), `prov:wasAttributedTo` the Department for Education;
- the publisher and the Department for Education as `foaf:Agent`s with a `foaf:name`. The
  publisher is Oak National Academy during the draft.

Each release adds to it:

- one release catalog per release, `…/id/dataset/2028/r/{issue date}`, linked to the stable dataset
  by `dcterms:isVersionOf` and to the release before by `dcat:previousVersion`, with
  `adms:status` from the dataset status list: "under development" (`DEVELOP`) for a release
  below 1.0.0, which it keeps after 1.0.0 is released, and "completed" (`COMPLETED`) from
  1.0.0; and stating
  with `dcterms:conformsTo` the ontology and the shapes at its version
  (`…/def/natcurric/{version}`, `…/def/natcurric-shapes/{version}`, each a `dcterms:Standard`);
- one dataset per component (each generated file, plus the curriculum and the temporal
  structure) and per version, with its issue date, version and change summary
  (`adms:versionNotes`), and no status of its own: its release states it;
- each file of a component version as a `dcat:Distribution`, with media type `text/turtle`, a
  SHA-256 checksum (`spdx:checksum`), and `adms:status` "completed" from the EU Publications
  Office's
  [distribution status list](https://op.europa.eu/en/web/eu-vocabularies/concept-scheme/-/resource?uri=http://publications.europa.eu/resource/authority/distribution-status)
  (`http://publications.europa.eu/resource/authority/distribution-status/COMPLETED`), as
  DCAT-AP requires of a file's status: a released file never changes, and whether its content
  is a draft is stated by its release. A withdrawn file is a released file like any other.

## Versioning

- Versions follow [Semantic Versioning](https://semver.org/), read for data: a patch changes
  only text, a minor version takes nothing away, and a major version may withdraw content or
  ontology terms. Before 1.0.0, each step moves down one place, as
  [Keeping up to date](user-guide/keeping-up-to-date.md) explains. The release tool refuses a
  version too small for the changes. The dataset, the ontology and the shapes share one version.
- Each file's version IRI is `{file IRI}/{version}`, for example
  `https://nationalcurriculum.uk/id/2028/history-programme-structure/1.0.0`.
- Each release is tagged `natcurric-2028/v{version}`. A dataset component gets a new version
  only if its content changed. Each release has a change log in `docs/releases/` (Markdown and
  JSON) listing the entities added, changed and withdrawn, with the properties that changed,
  and the terms that changed in the ontology and the shapes. The JSON's structure is published
  as a JSON Schema, and `CHANGELOG.md` lists every release.
- A released version never changes: a correction is a new release.
- IRIs are permanent (see [Namespaces and identifiers](#namespaces-and-identifiers)), and a
  withdrawn entity keeps its IRI, marked deprecated.

## Licence

Every file is published under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/),
with the rights statement "Crown copyright". The data files name the Department for Education
as creator of the content. The catalog, which the publisher writes, states the publisher's
copyright instead.

## Linked data principles

| Principle | Status |
|---|---|
| Use IRIs as names for things | Every entity, file, version and release has an IRI |
| Use HTTP IRIs so that people can look them up | All IRIs are HTTPS IRIs on `nationalcurriculum.uk` |
| Return useful information when an IRI is looked up | Not during the draft: the IRIs do not resolve; how they resolve will be set out when the curriculum is published |
| Link to other IRIs | Links to the SKOS, OWL and DCMI vocabularies, the licence and the Department for Education; no links to other curriculum datasets |

## Distributions

`scripts/build_static_data.sh` generates the distribution formats from the committed ontology,
shapes and data files into `distributions/natcurric-2028/`. The release workflow runs it for
each release, validates the RDF outputs with Apache Jena, makes SHA-256 checksums and, once
the repository is public, build provenance attestations, and attaches the files to the release. The build validates the data
with the SHACL shapes, stopping on any violation. The file of each format is named under
[Getting the data](https://github.com/oaknational/national-curriculum-dataset#getting-the-data)
in the repository's README.

| Format | Made with |
|---|---|
| Turtle, merged into one file | Apache Jena `riot` |
| N-Triples, one statement per line, sorted | `scripts/generate_ntriples.py` |
| TriG, one named graph per dataset component, the catalog in the default graph | `scripts/generate_trig.py`, which writes it in a fixed order and fails unless it holds exactly the triples of the Turtle files |
| N-Quads, the TriG's statements one per line with their named graph, sorted | `scripts/generate_nquads.py`, which fails unless it holds exactly the TriG's statements, graph by graph |
| JSON-LD 1.1, compacted, with its context embedded and as a file of its own | `scripts/generate_jsonld.py`, which writes it in a fixed order and fails unless it reads back as the Turtle |
| Property graph: nodes and relationships as CSV ([RFC 4180](https://www.rfc-editor.org/info/rfc4180/)), described by [CSV on the Web](https://www.w3.org/TR/tabular-metadata/) metadata | `scripts/generate_graph_csv.py` |
| SQL schemas (PostgreSQL and SQLite) | `scripts/generate_sql_schema.py` |
| SQLite database | `scripts/load_rdf_to_sqlite.py` |
| The ontology and the SHACL shapes | copied |
| The SHACL validation report | `scripts/validate_shacl.py` |

## Quality assurance

Every release has passed these checks before it is published:

| Check | What it checks |
|---|---|
| Output layout | Every file parses; the generated files match a rebuild byte for byte; no file has a blank node outside the constructs above, a literal across several lines or a per-entity timestamp |
| Imports and headers | Every file's `owl:imports` resolve within the dataset, and every header has its release lines |
| SHACL | The data has no violation of the shapes, which are themselves valid SHACL; every class and property is covered by a shape |
| DCAT-AP | The catalog passes the DCAT-AP 3.0.0 shapes |
| The user guide's queries | Every SPARQL query in the user guide runs on the data and returns what the guide says |
| The release files | Every RDF file parses; TriG and JSON-LD hold exactly the triples of the Turtle files; the property graph files are valid |
| Links | Every link in the documentation works (checked weekly) |

Every SHACL property shape, SPARQL constraint and node shape on the subjects of a property is
itself tested: a change to otherwise valid data must make it report.

## References

- [RDF 1.1 Turtle (W3C)](https://www.w3.org/TR/turtle/)
- [OWL 2 Web Ontology Language overview (W3C)](https://www.w3.org/TR/owl2-overview/)
- [SKOS reference (W3C)](https://www.w3.org/TR/skos-reference/)
- [SHACL specification (W3C)](https://www.w3.org/TR/shacl/)
- [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/)
- [VANN vocabulary for annotating vocabulary descriptions](https://vocab.org/vann/)
- [VoID vocabulary for describing linked datasets (W3C)](https://www.w3.org/TR/void/)
- [DCAT version 3 (W3C)](https://www.w3.org/TR/vocab-dcat-3/)
- [DCAT-AP 3.0.0 (SEMIC)](https://semiceu.github.io/DCAT-AP/releases/3.0.0/)
- [PROV-O provenance ontology (W3C)](https://www.w3.org/TR/prov-o/)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [Designing URI sets for the UK public sector (Cabinet Office)](https://www.gov.uk/government/publications/designing-uri-sets-for-the-uk-public-sector)
- [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)
