# Validation

The dataset of the draft national curriculum in England (2028) comes with SHACL shapes: rules
that say what each kind of entity must hold and how it must link to others. This page describes
what the shapes check and how to run them yourself.

Every release is checked against the shapes before it is published, and is published only if
there is no violation, other than any the maintainers have reviewed and accepted; the release's
change log says whether the data conforms, and how many violations were accepted. Its SHACL
validation report is one of the release files (`national-curriculum-2028-validation-report.nt`).

## Running the shapes yourself

From a copy of this repository, with [uv](https://docs.astral.sh/uv/) installed:

```bash
uv run python scripts/validate_shacl.py --data data/natcurric-2028 --report report.nt
```

The script loads every current data file with the ontology, runs the shapes, writes the
validation report to `report.nt` and prints a summary. It exits with status 1 if there is a
violation; warnings are reported but do not fail. Two kinds of file are not checked: the
dataset catalog (`catalog.ttl`), which describes the dataset rather than the curriculum, and
the withdrawn files (`{file name}-withdrawn.ttl`), which hold content that is no longer part of
the curriculum.

Any SHACL processor that supports SHACL-SPARQL gives the same results; one that supports only
SHACL Core cannot run the six SPARQL constraints below. Load the data files and the ontology
(`ontology/national-curriculum-ontology.ttl`) together as the data graph, and the shapes
(`ontology/national-curriculum-constraints.ttl`) as the shapes graph, and run the shapes
**without inference**. With the ontology in the data graph, SHACL still follows its
`rdfs:subClassOf`, and the shapes check the pupil tiers and statutory statuses, which the
ontology declares. RDFS inference would give every value of a property the class of the
property's `rdfs:range`, so a wrong link could never fail a class check.

## The SHACL shapes

The shapes are in `ontology/national-curriculum-constraints.ttl`, and are specific to the 2028
curriculum. Every shape has an IRI in the `natshapes:` namespace:

- a node shape that checks a class is `{Class}Shape`, e.g. `natshapes:SubjectShape`;
- a property shape is `{Class}{Property}Shape`, e.g. `natshapes:SubjectIsSubjectOfShape`. A
  property shape on an inverse path is named after the inverse property, e.g.
  `natshapes:SubjectGroupHasSubjectShape` checks that a subject group has a subject. A property
  shape on a path of two steps, or a second shape on one property, is named after what it
  checks, e.g. `natshapes:ContentGroupSubjectShape` checks that a content group's schemes belong
  to one subject;
- a node shape that other shapes use to check the class of a value is `{Class}ValueShape`, e.g.
  `natshapes:StrandValueShape`;
- `natshapes:EnglishTextShape` checks that a text is in English,
  `natshapes:HasStatutoryStatusSubjectShape` that only curriculum content states a statutory
  status, and `natshapes:GraphemesSubjectShape` that only a phoneme has graphemes.

A validation report therefore names the exact rule that failed.

The shapes use SHACL Core, apart from six SPARQL constraints. Each of these compares values
on two nodes, which Core cannot express, and together they check fewer than 600 nodes:

- `natshapes:KeyStageWithinPhaseConstraint`: a key stage's ages fall within its phase's;
- `natshapes:YearGroupWithinKeyStageConstraint`: a year group's ages fall within its key
  stage's;
- `natshapes:SubjectGroupLabelMatchesDisciplineConstraint`: a subject group's label is its
  discipline's preferred label;
- `natshapes:SchemeOnePerKeyStageConstraint`: a subject has at most one scheme for each key
  stage;
- `natshapes:ContentGroupYearGroupInKeyStageConstraint`: each year group a content group covers
  belongs to the key stage of one of its schemes;
- `natshapes:ContentGroupSubjectCoversStrandConstraint`: a content group's subject covers the
  strand it includes, or the strand of the sub-strand it includes.

### Rules for each class

Every kind of curriculum content has exactly one statutory status, one of the four values the
ontology declares, and nothing else may state a status: not the curriculum, subject
groups, disciplines, the knowledge taxonomy, glossaries, content groups or the temporal
structure. Which status each kind takes is described in the
[data model](data-model.md#statutory-and-non-statutory-content). The shapes accept any of the
four values; the maintainers' own checks before each release require the draft values in every
release below version 1.0.0, and the final values from 1.0.0.

| Class | Rules |
|---|---|
| Curriculum | One English label. At least one subject group. |
| Phase, KeyStage, YearGroup | One English label and comment. One lower age boundary (from 0) below one upper age boundary (at most 25). A key stage and a year group have one code (`skos:notation`). A key stage belongs to one phase, and a year group to one key stage. |
| SubjectGroup | One English label, the same as its discipline's preferred label. Belongs to the curriculum, and covers one discipline. Should have a subject (warning). |
| Subject | One English label; at most one rationale and one tools and data text. Belongs to one subject group. Should have an aim, a strand and a scheme (warnings). |
| Aim | One English label and one position (a positive integer). Belongs to exactly one subject. |
| Scheme | One English label; at most one description. Belongs to one subject and covers one key stage; a subject has at most one scheme per key stage. Has at least one content group. |
| ContentGroup | One English label. Belongs to one or more schemes, all of one subject, and includes one strand or sub-strand, the parent of every content descriptor it includes; its subject covers that strand, or the sub-strand's strand. May cover year groups, each in the key stage of one of its schemes. Includes at least one content descriptor. |
| KnowledgeTaxonomy | One English preferred label. At least one top concept, each a discipline. |
| Discipline, Strand, SubStrand | One English preferred label, at most one definition, in the knowledge taxonomy; a discipline is a top concept of it. A strand or sub-strand has at most one English stem. A strand belongs to one discipline, and a sub-strand to one strand; each must have children, and a strand's children are sub-strands or content descriptors, never both. The subjects covering a strand all belong to one subject group. A strand should be covered by a subject (warning). |
| ContentDescriptor, SubContentDescriptor | One English preferred label (a sub-content descriptor may also have one each in French, Spanish and German, and no other language), in the knowledge taxonomy, one pupil tier, one statutory status; at most one connector, which must be "to", "how to" or "about" in English. A content descriptor belongs to one strand or sub-strand, and a sub-content descriptor to one content descriptor. Links to supporting guidance, examples, guidance on selecting content (at most one, on a content descriptor) and sub-content descriptors must point at the right class. A content descriptor should be in a content group (warning). |
| WordList, WordListItem | A word list has at least one item, and each is a word list item. A word list item has exactly one preferred label in each of English, French, Spanish and German. |
| Phoneme | Graphemes in at least one of French, Spanish and German, at most one per language. Should have an example (warning). Nothing but a phoneme has graphemes. |
| SupportingGuidance, Example | One English label, one text (`dcterms:description`) and one position (a positive integer). A guidance entry belongs to exactly one content descriptor or sub-content descriptor, and an example to exactly one of those or a glossary term, checked by class. The text is English; an example's may instead be French, Spanish or German. |
| PupilTier, StatutoryStatus | One English preferred label and definition. |
| ContentSelectionGuidance | One English label and one text (`dcterms:description`); at least one content descriptor links to it. |
| Glossary | One English preferred label. At least one top concept, each a glossary term. Belongs to exactly one subject; a subject has at most one glossary. |
| GlossaryTerm | One English preferred label and definition. In exactly one glossary, and a top concept of exactly one glossary. Links to examples must point at examples. |
| SubjectPracticeGroup | One English label (its title) and description (its introduction), at most one English note. At least one practice, each a subject practice. Belongs to exactly one subject; a subject has at most one group. |
| SubjectPractice | One English label and one position (a positive integer). At least one statement, each a subject practice statement. Belongs to exactly one group. |
| SubjectPracticeStatement | One English label, one English text (`dcterms:description`) and one position (a positive integer). Belongs to exactly one practice. |

Every shape is tested: for each property shape, SPARQL constraint and node shape on the
subjects of a property, a change to otherwise valid data must make that shape report.

## Further reading

- [SHACL specification (W3C)](https://www.w3.org/TR/shacl/)
- [pySHACL documentation](https://github.com/RDFLib/pySHACL)
