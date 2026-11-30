# Data model

This document describes the dataset of the draft national curriculum in England (2028): its
classes, how they link, the IRIs and files it uses, and the choices in its design that matter
when you query it. For worked queries, see [SPARQL examples](sparql-examples.md).

## Contents

- [Namespaces](#namespaces)
- [Overview](#overview)
- [Programme structure](#programme-structure)
- [Temporal structure](#temporal-structure)
- [Knowledge taxonomy](#knowledge-taxonomy)
- [Glossaries](#glossaries)
- [Object properties](#object-properties)
- [Datatype properties](#datatype-properties)
- [IRIs](#iris)
- [Files](#files)
- [Why the data looks as it does](#why-the-data-looks-as-it-does)
- [Further reading](#further-reading)

## Namespaces

| Prefix | Namespace | Holds |
|---|---|---|
| `natcurric:` | `https://nationalcurriculum.uk/def/natcurric/` | The ontology: classes and properties |
| `nat:` | `https://nationalcurriculum.uk/id/2028/` | The 2028 data: every entity and file header |
| `skos:` | `http://www.w3.org/2004/02/skos/core#` | SKOS, used for the knowledge taxonomy and the glossaries |
| `dcterms:` | `http://purl.org/dc/terms/` | Dublin Core terms (descriptions, licence, dates) |
| `prov:` | `http://www.w3.org/ns/prov#` | W3C provenance: in the catalog, the source each release was made from and when it was extracted |

The dataset as a whole is `https://nationalcurriculum.uk/id/dataset/2028`, described in
`catalog.ttl`.

## Overview

The dataset has four parts.

| Part | What it says | Classes |
|---|---|---|
| Programme structure | The curriculum as a whole, and what each subject teaches, in which key stage and year | `Curriculum`, `SubjectGroup`, `Subject`, `Aim`, `SubjectPracticeGroup`, `SubjectPractice`, `SubjectPracticeStatement`, `Scheme`, `ContentGroup` |
| Temporal structure | How school years are organised | `Phase`, `KeyStage`, `YearGroup` |
| Knowledge taxonomy | The knowledge itself, as a SKOS hierarchy | `KnowledgeTaxonomy`, `Discipline`, `Strand`, `SubStrand`, `ContentDescriptor`, `SubContentDescriptor`, `WordList`, `WordListItem`, `Phoneme`, `SupportingGuidance`, `Example`, `ContentSelectionGuidance`, `PupilTier`, `StatutoryStatus` |
| Glossaries | The key terms of a subject's programme of study, with their definitions | `Glossary`, `GlossaryTerm` |

A **content group** is where these meet: it belongs to a scheme (a subject in a key stage),
includes one strand or sub-strand of the knowledge taxonomy and some of its content descriptors,
and may name the year groups in which they are taught.

The diagram below shows how the main classes fit together, under three headings: the temporal
structure, the programme structure and the knowledge taxonomy. Its arrows show how many of
each class link, not the direction in which the data states a link.
[Object properties](#object-properties) lists every link, in the direction the data states
it, and the SKOS links within the knowledge taxonomy and the glossaries.

The diagram's lines and arrows:

- A line with no head joins two classes that are one to one: a subject group and its
  discipline, and a subject and its glossary.
- An arrow with one head runs from the one to the many: a subject has several schemes, and a
  scheme one subject.
- An arrow with a head at each end joins two classes that are many to many: a subject covers
  several strands, and the sciences share a strand.
- A dashed line or arrow is optional: some entities have none. For example, a content
  descriptor may have no sub-content descriptors, and a strand holds either sub-strands or
  content descriptors. A content group includes either one strand or one sub-strand.

The summary diagram leaves out aims, subject practices, guidance on selecting content,
pupil tier and statutory status.

![Diagram of the main classes of the data model and how many of each link. Object properties, below, lists every link.](images/data-model.svg)

## Programme structure

| Class | What it is | Example |
|---|---|---|
| `Curriculum` | The curriculum as a whole | `nat:national-curriculum` |
| `SubjectGroup` | A group of subjects that share one discipline of the knowledge taxonomy | `nat:subjectgroup-the-sciences` |
| `Subject` | A subject as taught | `nat:subject-biology` |
| `Aim` | One of a subject's aims, as stated in the curriculum | `nat:aim-history-aa6c36dd` |
| `SubjectPracticeGroup` | A subject's practices that apply across all of its content | `nat:subjectpracticegroup-mathematics` |
| `SubjectPractice` | One practice of a group | `nat:subjectpractice-mathematics-mathematical-thinking` |
| `SubjectPracticeStatement` | One statement of a practice | `nat:subjectpracticestatement-cf204c83` |
| `Scheme` | A subject in one key stage | `nat:scheme-ks3-geography` |
| `ContentGroup` | The content of one strand or sub-strand that a scheme teaches, in a key stage or year groups | `nat:contentgroup-ks2-mathematics-year-5-probability-f3a9f839` |

Each release's JSON change log, `change-log.json`, gives the number of entities of each class in
each file, in `counts`.

- **The curriculum.** `nat:national-curriculum` is the top of the programme structure, and
  every subject group is part of it (`natcurric:isSubjectGroupOf`). It states only its label,
  "National curriculum in England (2028)". It is written for this dataset, in `curriculum.ttl`.
- **Subject groups and subjects.** Most subject groups hold one subject. Three hold several:
  *The sciences* (biology, chemistry, physics), *English* (English, drama) and *Design and
  technology* (design and technology, food and nutrition). A subject group covers exactly one
  discipline, whose preferred label is the subject group's label.
- **Aims.** A subject has several aims; the text of each is its `rdfs:label`. They keep the
  source order: `natcurric:aimPosition` counts from 1 within the subject.
- **Subject practices.** English, languages, mathematics and physical education each set out
  practices that apply across all of the subject's content. Each has one practice group, linked
  by `natcurric:hasSubjectPracticeGroup`: its `rdfs:label` is its title ("Literacy, oracy and
  English", "Minimum core content", "Mathematical practices", "Physical activity areas"), and
  its `dcterms:description` its introduction. The group lists its practices
  (`natcurric:hasSubjectPractice`), such as "Mathematical thinking", and each practice its
  statements (`natcurric:hasSubjectPracticeStatement`), such as "use counterexamples
  appropriately to disprove a general statement". Both lists keep the source order:
  `natcurric:subjectPracticePosition` and `natcurric:subjectPracticeStatementPosition` count
  from 1. A statement's text is its `dcterms:description` and its label its position,
  e.g. "Statement - 2". Practices are not linked to content: the source has no such link.
- **Schemes.** A subject has one scheme for each key stage in which it has content
  (`nat:scheme-ks1-…` to `nat:scheme-ks4-…`): history, for example, has key stages 1 to 3, and
  drama key stage 3 only. A scheme may have a `dcterms:description`, and every scheme has at
  least one content group.
- **Content groups.** A content group includes exactly one strand or sub-strand, the one that
  holds its content descriptors, and the content descriptors of it taught in its key stage or
  year groups. A content group belongs to one subject: where several subjects teach a strand
  or sub-strand, as the three sciences share "Thinking and working scientifically in the
  sciences", each has its own content groups, which may include the same content descriptors.
  When a content group is taught depends on its schemes and its year groups:
  - **No year groups**: the content is taught at some point during the key stage. This is the
    case for most subjects.
  - **One year group**: the content is taught in that year (for example mathematics, English
    and the sciences).
  - **Consecutive year groups**: the content is taught during those years. This applies
    to English in years 3 and 4 and in years 5 and 6.
  - **Two schemes**: relationships, sex and health education (RSHE) content that is taught once
    across key stages 1 and 2, or across key stages 3 and 4, has one content group that belongs to
    both schemes and has no year groups.

  A content group's label is `{subject} {key stage or year groups} - {strand or sub-strand}`,
  for example "Mathematics Year 5 - Probability", "English Years 3 and 4 - Composition" or
  "Relationships, sex and health education Key Stages 1 and 2 - Being safe".

## Temporal structure

The temporal structure is written for this dataset, in `temporal-structure.ttl`.

| Class | Entities | Example |
|---|---|---|
| `Phase` | Primary (ages 5 to 11), Secondary (ages 11 to 16) | `nat:phase-primary` |
| `KeyStage` | Key stages 1 to 4, each part of one phase | `nat:key-stage-3` |
| `YearGroup` | Years 1 to 11, each part of one key stage | `nat:year-7` |

Each has an `rdfs:label`, an `rdfs:comment`, and a `natcurric:lowerAgeBoundary` and
`natcurric:upperAgeBoundary` in years. Both are ages on 31 August, the date on which a child's
age sets their year group for the school year that begins the next day: the lower boundary is
the age of the pupils who enter, and the upper boundary their age at the end. Year 1 is 5 to 6,
key stage 1 is 5 to 7. A key stage states its
phase (`isKeyStageOf`), and a year group its key stage (`isYearGroupOf`). Key stages and year
groups also have a `skos:notation`, their code ("KS3", "Y7"); phases have none. There are no
combined year groups, and key stages and year groups have no position: to put them in order,
sort by `lowerAgeBoundary`.

## Knowledge taxonomy

The knowledge of every subject is in one SKOS concept scheme, `nat:knowledge-taxonomy`
(classes `natcurric:KnowledgeTaxonomy` and `skos:ConceptScheme`). Every concept in it has a
`skos:prefLabel` and `skos:inScheme nat:knowledge-taxonomy`, and is typed both with its own
class and with `skos:Concept`.

| Class | Parent (`skos:broader`) | Example |
|---|---|---|
| `Discipline` | none: a top concept of the scheme | `nat:discipline-geography` |
| `Strand` | a discipline | `nat:strand-geography-substantive-knowledge-in-geography` |
| `SubStrand` | a strand | `nat:substrand-probability-f3a9f839` |
| `ContentDescriptor` | a sub-strand, or a strand that has no sub-strands | `nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9` |
| `SubContentDescriptor` | a content descriptor | `nat:subcontentdescriptor-using-further-prefixes-4acc5786` |

- **Disciplines** are the top concepts (`skos:topConceptOf` and `skos:hasTopConcept`). There
  is one discipline per subject group.
- **Strands and sub-strands** may have a `skos:definition`.
- **A strand holds sub-strands or content descriptors, never both**, as the programme of study
  sets it out. For example, `nat:strand-the-sciences-forces-and-motion` holds content
  descriptors such as
  `nat:contentdescriptor-compare-contact-and-non-contact-forces-c7710941` directly, while
  `nat:strand-english-reading` holds sub-strands, which hold the content descriptors. "Strand"
  and "sub-strand" say where content sits,
  not how detailed it is. So compare content across subjects by its content descriptors, not by
  whether it sits under a strand or a sub-strand.
- **Content descriptors** are the statements of what is taught.
- **Sub-content descriptors** elaborate a content descriptor. They are published only where
  they add content, and many content descriptors have none.
- **Word lists** are content descriptors of their own kind, `WordList`, and their
  entries sub-content descriptors of the kind `WordListItem` (see
  [Word lists](#word-lists)).
- **Phonemes** are content descriptors of their own kind, `Phoneme`: the speech sounds taught
  in French, Spanish and German (see [Phonemes](#phonemes)).
- **A strand can be covered by several subjects of one group.** For example, *Thinking and
  working scientifically in the sciences* is covered by biology, chemistry and physics.

### Supporting guidance and examples

A content descriptor or sub-content descriptor can have two ordered lists of non-statutory
content:

- **Supporting guidance**: notes on what to teach and how. Each entry is a
  `natcurric:SupportingGuidance` resource, linked from its descriptor by
  `natcurric:hasSupportingGuidance`, with its position in `natcurric:guidancePosition`.
- **Examples**: sample words, questions, worked examples and illustrative content. Each is a
  `natcurric:Example` resource, linked from its descriptor by `natcurric:hasExample`, with its
  position in `natcurric:examplePosition`.

Each entry has its text in `dcterms:description` and a short label naming its list and
position, such as "Guidance - 1" or "Example - 2", so that RDF browsers can show it. Each list
is numbered from 1; sort by the position to read it in its authored order. Guidance entries
often form one list: an introduction followed by items. For example, the sub-content
descriptor *the /ɪ/ sound spelt y elsewhere than at the end of words* has the guidance "These
words should be learnt as needed." and the example "Example words: myth, gym, Egypt, pyramid,
mystery."

Text is in English, except the examples on languages content, which are in French, Spanish and
German, tagged `@fr`, `@es` and `@de`. A languages content descriptor with examples has one in
each language; a phoneme has one in each language that has its sound (see
[Phonemes](#phonemes)). For example, *say where things are and where people go by using
prepositional phrases* has the examples "devant la maison / derrière l'école"@fr, "delante de la
casa / detrás del colegio"@es and "vor dem Haus / hinter der Schule \nTo be taught in context as a chunk"@de.

Query them by the `natcurric:` properties, `natcurric:hasSupportingGuidance` and
`natcurric:hasExample`.
Guidance entries and examples are not SKOS concepts.

### Word lists

Languages content includes word lists: words and phrases that pupils are taught in
French, Spanish and German. A list is a content descriptor whose label is a heading, such as
"Question words", not a teaching statement; each word or phrase is one of its sub-content
descriptors. Both are typed with their own class as well as the descriptor class, because the
data is loaded without inference. These extracts show only some of each entity's statements:

```turtle
nat:contentdescriptor-question-words-005916c5
  a natcurric:ContentDescriptor , natcurric:WordList , skos:Concept ;
  skos:prefLabel "Question words"@en .

nat:subcontentdescriptor-of-course-0004398b
  a natcurric:SubContentDescriptor , natcurric:WordListItem , skos:Concept ;
  skos:prefLabel "bien sûr"@fr , "natürlich"@de , "of course"@en , "por supuesto"@es .
```

Each entry has one `skos:prefLabel` per language: the English, and its French, Spanish and
German, the standard SKOS way to name one concept in several languages. There are 105 lists,
with 799 entries. The translations are as the source writes them, often with a grammatical gender,
such as "Sohn (m)", and sometimes with a short example, such as "alles e.g. Alles ist bereit".

A query that reads a sub-content descriptor's label should ask for the language it wants,
for example `FILTER (LANG(?label) = "en")`; without it, an entry gives four rows. This query
lists the French of each word in one list:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?english ?french WHERE {
  ?list a natcurric:WordList ;
    skos:prefLabel "Question words"@en ;
    skos:narrower ?word .
  ?word skos:prefLabel ?english , ?french .
  FILTER (LANG(?english) = "en" && LANG(?french) = "fr")
}
ORDER BY ?english
```

### Phonemes

Languages content includes phonics: the speech sounds (phonemes) pupils are taught in French,
Spanish and German, in the six sub-strands of the strand "Phonology and phonics". A phoneme is a
content descriptor typed `natcurric:Phoneme` as well. Its label is the sound as the source
writes it, in phonetic notation, sometimes with a second line such as "(explicit focus)".

Each language that has the sound gives two things, paired by their language tag:

- its **graphemes**, the letters that spell the sound in that language, in
  `natcurric:graphemes`, one value per language;
- its **example words**, one `natcurric:Example` per language (see
  [Supporting guidance and examples](#supporting-guidance-and-examples)).

This extract shows only some of the phoneme's statements, and one of its examples:

```turtle
nat:contentdescriptor-b-0c5b22c0
  a natcurric:ContentDescriptor , natcurric:Phoneme , skos:Concept ;
  natcurric:graphemes "b"@fr , "b, bb"@de , "b, v"@es ;
  natcurric:hasExample nat:example-27a20302 , nat:example-0fc42630 , nat:example-fe9da967 ;
  skos:prefLabel "/b/"@en .

nat:example-0fc42630
  a natcurric:Example ;
  dcterms:description "bueno, abuelo"@es ;
  natcurric:examplePosition "2"^^xsd:positiveInteger .
```

There are 77 phonemes. A phoneme has one to three languages: /b/ has all three, the German
diphthongs German only. The texts are as the source writes them, not split into words, and
sometimes carry a note in English, such as "Hobby (loanword)". This query lists each phoneme's
Spanish spellings and example words:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?phoneme ?graphemes ?examples WHERE {
  ?p a natcurric:Phoneme ;
    skos:prefLabel ?phoneme ;
    natcurric:graphemes ?graphemes ;
    natcurric:hasExample ?example .
  ?example dcterms:description ?examples .
  FILTER (LANG(?graphemes) = "es" && LANG(?examples) = "es")
}
ORDER BY ?phoneme
```

### Which pupils content is for

Every content descriptor and sub-content descriptor states which pupils it is for with
`natcurric:hasPupilTier`. It has one of two values, both declared in the ontology as
`natcurric:PupilTier` concepts:

| Value | Label | Used for |
|---|---|---|
| `natcurric:ContentForAllPupils` | Content for all pupils | Content the programme of study does not restrict to a group of pupils |
| `natcurric:AdditionalContentForHigherAttainingPupils` | Additional content for higher-attaining pupils | Content the programme of study indicates as additional content for higher-attaining pupils |

Today only key stage 4 mathematics specifies higher-attaining content. A sub-content descriptor states
its own value, so a higher-attaining sub-content descriptor can sit under a content descriptor
for all pupils.

### Statutory and non-statutory content

Every kind of curriculum content states whether it is statutory, with
`natcurric:hasStatutoryStatus`. The status covers everything the resource holds, such as a
descriptor's connector and its pupil tier.

| Kind of content | Status |
|---|---|
| `Subject`, `Aim`, `Scheme`, `SubjectPracticeGroup`, `SubjectPractice`, `SubjectPracticeStatement`, `Strand`, `SubStrand`, `ContentDescriptor` (word lists and phonemes included), `ContentSelectionGuidance` | Statutory |
| `SubContentDescriptor` (word list items included) | Statutory or Non-statutory |
| `SupportingGuidance`, `Example`, `GlossaryTerm` | Non-statutory |

The resources that only organise the content, or that the build makes, state no status: the
curriculum, subject groups, disciplines, the knowledge taxonomy, glossaries as a whole,
content groups, and the phases, key stages and year groups.

The property has one of four values, all declared in the ontology as `natcurric:StatutoryStatus`
concepts. While the curriculum is a draft, the data uses only the two draft values; the final
values replace them when the curriculum is final, at version 1.0.0.

| Value | Label | Definition |
|---|---|---|
| `natcurric:DraftStatutoryContent` | Draft statutory content | Content that is shown as statutory in the draft curriculum: schools would be legally required to teach it if it is statutory when the curriculum comes into force. The status may change before the final curriculum is published. |
| `natcurric:DraftNonStatutoryContent` | Draft non-statutory content | Content that is shown as non-statutory in the draft curriculum: guidance that schools could choose whether to use if it is non-statutory when the curriculum comes into force. The status may change before the final curriculum is published. |
| `natcurric:StatutoryContent` | Statutory content | Statutory curriculum content is what schools are legally required to teach. |
| `natcurric:NonStatutoryContent` | Non-statutory content | Non-statutory curriculum content is guidance that schools can choose whether to use. |

The statuses are the publisher's proposal for the draft: the source holds no field that says
whether content is statutory, so each follows from where its text is authored.

Example: the history period studies, such as *Britain's invaders and settlers from the Iron Age to the 11th century*, are
statutory content descriptors, but their sub-content descriptors, such as *Roman Britain:
invasion and conquest …*, are topics from which teachers select. Each study links with
`natcurric:hasContentSelectionGuidance` to one shared `natcurric:ContentSelectionGuidance`,
whose `dcterms:description` explains how to select: "The non-statutory guidance illustrates the
type of content which could be used to meet the statutory requirements. …". In that text, "the
non-statutory guidance" is the sub-content descriptors and "the statutory content descriptors"
are the content descriptors. This extract shows only the statements about status and guidance:

```turtle
nat:contentdescriptor-britains-invaders-and-settlers-from-the-iron-age-to-the-1041ae64
  natcurric:hasContentSelectionGuidance nat:contentselectionguidance-history-substantive-knowledge-in-history ;
  natcurric:hasStatutoryStatus natcurric:DraftStatutoryContent .

nat:subcontentdescriptor-britain-during-the-iron-age-b5b47076
  natcurric:hasStatutoryStatus natcurric:DraftNonStatutoryContent .
```

This query lists each study, its non-statutory topics and the guidance on selecting them:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?study ?topic ?guidance WHERE {
  ?cd natcurric:hasContentSelectionGuidance ?g ;
      skos:prefLabel ?study ;
      skos:narrower ?scd .
  ?scd natcurric:hasStatutoryStatus natcurric:DraftNonStatutoryContent ;
       skos:prefLabel ?topic .
  ?g dcterms:description ?guidance .
}
ORDER BY ?study ?topic
```

This query finds everything shown as statutory in the draft, whatever its kind, and counts it by
kind:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
SELECT ?kind (COUNT(?item) AS ?items) WHERE {
  ?item natcurric:hasStatutoryStatus natcurric:DraftStatutoryContent ;
        a ?kind .
  FILTER (STRSTARTS(STR(?kind), STR(natcurric:)))
}
GROUP BY ?kind
ORDER BY ?kind
```

And this one finds everything shown as non-statutory:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
SELECT ?kind (COUNT(?item) AS ?items) WHERE {
  ?item natcurric:hasStatutoryStatus natcurric:DraftNonStatutoryContent ;
        a ?kind .
  FILTER (STRSTARTS(STR(?kind), STR(natcurric:)))
}
GROUP BY ?kind
ORDER BY ?kind
```

To write a query that keeps working when the curriculum is final, match both values of a pair,
for example `VALUES ?status { natcurric:DraftStatutoryContent natcurric:StatutoryContent }`.

### Reading a statement

The programme of study writes each statement as one sentence: the stem, the descriptor's
connector, then the descriptor's text. The data keeps the three parts where the
source keeps them:

- `natcurric:descriptorStem` on the strand or sub-strand that holds the content descriptors:
  "Pupils should be taught" or "Curriculum content:" (in the data today, only sub-strands have
  one);
- `natcurric:descriptorConnector` on a content descriptor or sub-content descriptor: "to",
  "how to" or "about", which says whether pupils are taught to do something or about it;
- the descriptor's `skos:prefLabel`.

For example, in English, the Comprehension sub-strand has the stem "Pupils should be taught",
and one of its content descriptors has the connector "to" and the label "understand the texts
they read and those read to them by:". Its sub-content descriptors, such as "drawing on what
they already know…", have no connector of their own: they continue their parent's sentence.

Both properties are optional. A descriptor has no connector where it continues its parent's
sentence, or where the stem takes none ("Curriculum content:" in RSHE). Some strands,
sub-strands and descriptors have no stem or connector because the source has none; the data
does not fill them in. A sub-content descriptor's connector is its own and can differ from its
parent's.

This query reads back the statements of one sub-strand; it works the same for a strand that
holds content descriptors:

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?statement WHERE {
  ?descriptor a natcurric:ContentDescriptor ;
    skos:broader ?parent ;
    skos:prefLabel ?label .
  ?parent skos:prefLabel "Comprehension"@en .
  OPTIONAL { ?parent natcurric:descriptorStem ?stem }
  OPTIONAL { ?descriptor natcurric:descriptorConnector ?connector }
  BIND (CONCAT(COALESCE(CONCAT(STR(?stem), " "), ""),
               COALESCE(CONCAT(STR(?connector), " "), ""),
               STR(?label)) AS ?statement)
}
ORDER BY ?statement
```

## Glossaries

The programme of study defines the key terms of some subjects in a glossary: today, English
and computing. Each subject's glossary is a flat SKOS concept scheme of its own,
`nat:glossary-{subject slug}` (classes `natcurric:Glossary` and `skos:ConceptScheme`), labelled
"English glossary" or "Computing glossary", in its own file beside the subject's programme
structure. The subject links to it with `natcurric:hasGlossary`.

Each term (`natcurric:GlossaryTerm`, `skos:Concept`) is a top concept of its glossary. Its name
is its `skos:prefLabel` and its meaning its `skos:definition`, both as the source writes them:
a name such as "Modify, modifier" or "Hallucination (AI)" is one label. Names are unique within
a glossary but not across glossaries: "Repetition" is a term of both English (a literary device)
and computing (repeating instructions in a program), so look a term up within its subject's
glossary.

A term may have examples, modelled as a descriptor's are (see
[Supporting guidance and examples](#supporting-guidance-and-examples)): `natcurric:Example`
resources linked by `natcurric:hasExample`, numbered from 1 by `natcurric:examplePosition`. Their
order matters: for the English term *Adverb*, the examples follow the definition's order (an
adverb modifying a verb, then an adjective, then another adverb, then a whole clause) and end
with examples of what is not an adverb. Only English terms have examples today.

The data does not link a term to the content that uses it: the source has no such link.

## Object properties

Every link is stated in **one direction** in the data, shown in the "Stated" column. The
ontology also defines the inverse of each (`owl:inverseOf`), except `natcurric:hasPupilTier` and
`natcurric:hasStatutoryStatus`, which have none. The inverse is **not** in the data, and a
SPARQL endpoint without inference will not find it. Follow the stated property, or follow it
backwards with a SPARQL inverse path (`^natcurric:isSchemeOf`).

| Stated | From | To | Inverse (defined, not in the data) |
|---|---|---|---|
| `natcurric:isSubjectGroupOf` | SubjectGroup | Curriculum | `natcurric:hasSubjectGroup` |
| `natcurric:isKeyStageOf` | KeyStage | Phase | `natcurric:hasKeyStage` |
| `natcurric:isYearGroupOf` | YearGroup | KeyStage | `natcurric:hasYearGroup` |
| `natcurric:isSubjectOf` | Subject | SubjectGroup | `natcurric:hasSubject` |
| `natcurric:hasAim` | Subject | Aim | `natcurric:isAimOf` |
| `natcurric:hasGlossary` | Subject | Glossary | `natcurric:isGlossaryOf` |
| `natcurric:hasSubjectPracticeGroup` | Subject | SubjectPracticeGroup | `natcurric:isSubjectPracticeGroupOf` |
| `natcurric:hasSubjectPractice` | SubjectPracticeGroup | SubjectPractice | `natcurric:isSubjectPracticeOf` |
| `natcurric:hasSubjectPracticeStatement` | SubjectPractice | SubjectPracticeStatement | `natcurric:isSubjectPracticeStatementOf` |
| `natcurric:isSchemeOf` | Scheme | Subject | `natcurric:hasScheme` |
| `natcurric:isContentGroupOf` | ContentGroup | Scheme (one, or two for RSHE) | `natcurric:hasContentGroup` |
| `natcurric:coversKeyStage` | Scheme | KeyStage | `natcurric:isKeyStageCoveredBy` |
| `natcurric:coversYearGroup` | ContentGroup | YearGroup (none, one or several) | `natcurric:isYearGroupCoveredBy` |
| `natcurric:coversDiscipline` | SubjectGroup | Discipline | `natcurric:isDisciplineCoveredBy` |
| `natcurric:coversStrand` | Subject | Strand | `natcurric:isStrandCoveredBy` |
| `natcurric:includesStrandOrSubStrand` | ContentGroup | Strand or SubStrand: the one that holds its content descriptors | `natcurric:isStrandOrSubStrandIncludedBy` |
| `natcurric:includesContentDescriptor` | ContentGroup | ContentDescriptor | `natcurric:isContentDescriptorIncludedBy` |
| `natcurric:hasSupportingGuidance` | ContentDescriptor or SubContentDescriptor | SupportingGuidance | `natcurric:isSupportingGuidanceOf` |
| `natcurric:hasExample` | ContentDescriptor, SubContentDescriptor or GlossaryTerm | Example | `natcurric:isExampleOf` |
| `natcurric:hasContentSelectionGuidance` | ContentDescriptor | ContentSelectionGuidance | `natcurric:isContentSelectionGuidanceOf` |
| `natcurric:hasPupilTier` | ContentDescriptor or SubContentDescriptor | PupilTier | none |
| `natcurric:hasStatutoryStatus` | Every kind of curriculum content (see [Statutory and non-statutory content](#statutory-and-non-statutory-content)) | StatutoryStatus | none |

The SKOS links are the exception: they are stated in **both** directions, so either can be
queried.

| SKOS property | From | To |
|---|---|---|
| `skos:broader` | A concept | Its parent concept |
| `skos:narrower` | A concept | Each of its child concepts |
| `skos:topConceptOf` | A discipline or glossary term | Its concept scheme |
| `skos:hasTopConcept` | A concept scheme | Each of its disciplines or glossary terms |
| `skos:inScheme` | A concept | Its concept scheme |

## Datatype properties

All text is in English, tagged `@en`, except the French, Spanish and German on languages
content:
examples (see [Supporting guidance and examples](#supporting-guidance-and-examples)), the
translations of word list items (see [Word lists](#word-lists)) and phoneme graphemes (see
[Phonemes](#phonemes)).

| Property | On | Value |
|---|---|---|
| `rdfs:label` | Programme and temporal entities: Curriculum, SubjectGroup, Subject, Aim, SubjectPracticeGroup, SubjectPractice, SubjectPracticeStatement, Scheme, ContentGroup, Phase, KeyStage, YearGroup; SupportingGuidance, Example, ContentSelectionGuidance | The name; for an aim, its text; for a practice group, its title; for a guidance entry, example or practice statement, its list and position, e.g. "Example - 2", "Statement - 1"; for the guidance on selecting content, "Content selection guidance - " and the strand it is for |
| `skos:prefLabel` | SKOS concepts and concept schemes | The name, or for a descriptor, its text; a sub-content descriptor may also have one in French, Spanish and German (see [Word lists](#word-lists)) |
| `skos:definition` | Strand, SubStrand (optional), GlossaryTerm | A description; for a glossary term, its meaning |
| `rdfs:comment` | Phase, KeyStage, YearGroup | A description |
| `dcterms:description` | Scheme (optional), the knowledge taxonomy and each glossary; SubjectPracticeGroup; SupportingGuidance, Example, SubjectPracticeStatement, ContentSelectionGuidance | A description; for a practice group, its introduction; for a guidance entry, example, practice statement or guidance on selecting content, its text (an example on languages content is in French, Spanish or German) |
| `skos:note` | SubjectPracticeGroup (optional) | Further notes, as the source gives them (mathematics only) |
| `skos:notation` | KeyStage, YearGroup | The code, e.g. "KS3", "Y7" |
| `natcurric:subjectRationale` | Subject | Why the subject is taught |
| `natcurric:technologicalToolsAndDataSets` | Subject (optional) | Guidance on the use of technological tools and data sets, such as calculators and digital tools (mathematics only) |
| `natcurric:lowerAgeBoundary` | Phase, KeyStage, YearGroup | Age on 31 August of pupils who enter, `xsd:nonNegativeInteger` |
| `natcurric:upperAgeBoundary` | Phase, KeyStage, YearGroup | Age on 31 August of pupils who complete it, `xsd:positiveInteger` |
| `natcurric:aimPosition` | Aim | The position of the aim in its subject's aims, from 1, `xsd:positiveInteger` |
| `natcurric:guidancePosition` | SupportingGuidance | The position of the entry in its descriptor's guidance, from 1, `xsd:positiveInteger` |
| `natcurric:examplePosition` | Example | The position of the example in its descriptor's or glossary term's examples, from 1, `xsd:positiveInteger` |
| `natcurric:subjectPracticePosition` | SubjectPractice | The position of the practice in its group, from 1, `xsd:positiveInteger` |
| `natcurric:subjectPracticeStatementPosition` | SubjectPracticeStatement | The position of the statement in its practice, from 1, `xsd:positiveInteger` |
| `natcurric:descriptorStem` | Strand or SubStrand that holds content descriptors (optional) | The words that begin each statement, e.g. "Pupils should be taught" (see [Reading a statement](#reading-a-statement)) |
| `natcurric:descriptorConnector` | ContentDescriptor, SubContentDescriptor (optional) | "to", "how to" or "about" (see [Reading a statement](#reading-a-statement)) |
| `natcurric:graphemes` | Phoneme | The letters that spell the phoneme in one language, one value per language, tagged `@fr`, `@es` or `@de` (see [Phonemes](#phonemes)) |

## IRIs

Every entity of the curriculum, and every file header, has its IRI in the `nat:` namespace.
Most are built from the source's slug for the entity when the entity is first published. The
catalog's own resources, the dataset, its releases and its files, have IRIs under the dataset's,
`https://nationalcurriculum.uk/id/dataset/2028`.

| Entity | Pattern | Example |
|---|---|---|
| Phase | `nat:phase-{slug}` | `nat:phase-secondary` |
| Key stage | `nat:key-stage-{n}` | `nat:key-stage-2` |
| Year group | `nat:year-{n}` | `nat:year-10` |
| Subject group | `nat:subjectgroup-{slug}` | `nat:subjectgroup-english` |
| Subject | `nat:subject-{slug}` | `nat:subject-food-and-nutrition` |
| Aim | `nat:aim-{subject slug}-{8 hex digits of a hash of its parent and text}` | `nat:aim-geography-a3e85cd2` |
| Scheme | `nat:scheme-ks{n}-{subject slug}` | `nat:scheme-ks4-mathematics` |
| Content group, key stage | `nat:contentgroup-{scheme slug}-{sub-strand slug}` | `nat:contentgroup-ks3-mathematics-probability-f3a9f839` |
| Content group, years | `nat:contentgroup-{scheme slug}-year-{n}[-{m}]-{sub-strand slug}` | `nat:contentgroup-ks2-english-year-3-4-composition-237d545e` |
| Content group, two schemes | `nat:contentgroup-{primary or secondary}-{subject slug}-{sub-strand slug}` | `nat:contentgroup-primary-relationships-sex-and-health-education-being-safe-53570f07` |
| Content group of content held by a strand | As above, with `strand-{discipline slug}-{strand slug}` in place of the sub-strand slug | `nat:contentgroup-ks3-biology-strand-the-sciences-life-cycles-and-inheritance` |
| Knowledge taxonomy | fixed | `nat:knowledge-taxonomy` |
| Discipline | `nat:discipline-{slug}` | `nat:discipline-the-sciences` |
| Strand | `nat:strand-{discipline slug}-{strand slug}` | `nat:strand-english-writing` |
| Sub-strand | `nat:substrand-{slug}` | `nat:substrand-transcription-21344673` |
| Content descriptor | `nat:contentdescriptor-{slug}` | `nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9` |
| Sub-content descriptor | `nat:subcontentdescriptor-{slug}` | `nat:subcontentdescriptor-using-further-prefixes-4acc5786` |
| Supporting guidance entry | `nat:guidance-{8 hex digits of a hash of its parent and text}` | `nat:guidance-e0758387` |
| Example | `nat:example-{8 hex digits of a hash of its parent and text}` | `nat:example-bc1ba137` |
| Glossary | `nat:glossary-{subject slug}` | `nat:glossary-english` |
| Glossary term | `nat:glossaryterm-{subject slug}-{first 8 hex digits of the source id}` | `nat:glossaryterm-english-a5b2efe8` |
| Subject practice group | `nat:subjectpracticegroup-{subject slug}` | `nat:subjectpracticegroup-english` |
| Subject practice | `nat:subjectpractice-{subject slug}-{name in lower case, hyphenated}` | `nat:subjectpractice-physical-education-health-and-wellbeing` |
| Subject practice statement | `nat:subjectpracticestatement-{8 hex digits of a hash of its practice and text}` | `nat:subjectpracticestatement-cf204c83` |
| File header | `nat:{file name without .ttl}` | `nat:history-knowledge-taxonomy` |

Many source slugs end in a short hexadecimal tag that keeps them unique.

**IRIs may change before final publication, and are permanent from it.** During the draft, an
IRI may still change. From final publication, an IRI is recorded and reused, even if the
entity's title, slug or source id later changes. Do not parse an IRI for meaning: read the
entity's labels and links instead.

## Files

The data is in `data/natcurric-2028/`. The folder holds three files, `catalog.ttl`,
`curriculum.ttl` and `temporal-structure.ttl`, and a `subjects/` folder with one folder for each
subject group. Each subject group's folder holds its knowledge taxonomy file, a programme
structure file for each of its subjects, and a glossary file for each subject that has a
glossary. Beside any of a subject group's files there may also be a withdrawn file, which holds
the entities withdrawn from it. As a tree:

```text
data/natcurric-2028/
├── catalog.ttl                      the dataset catalog (DCAT)
├── curriculum.ttl                   the curriculum as a whole
├── temporal-structure.ttl           phases, key stages and year groups
└── subjects/
    └── {subject-group-slug}/
        ├── {subject-group-slug}-knowledge-taxonomy.ttl
        ├── {subject-slug}-programme-structure.ttl    (one per subject)
        ├── {subject-slug}-glossary.ttl               (one per subject with a glossary)
        └── {file name}-withdrawn.ttl                 (beside a file that has withdrawn entities)
```

- There is one folder per subject group. For example, `subjects/the-sciences/` holds
  `the-sciences-knowledge-taxonomy.ttl` and the biology, chemistry and physics programme
  structures; `subjects/english/` holds the English knowledge taxonomy and the English and
  drama programme structures.
- A **knowledge taxonomy file** holds one discipline and everything under it, with its
  supporting guidance and examples. It also repeats the statements of
  `nat:knowledge-taxonomy` itself (its types, label and description) and states its own
  discipline as a top concept.
- A **programme structure file** holds one subject, its aims, its subject practices (if it has
  any), schemes and content groups, and repeats its subject group's own statements.
- `curriculum.ttl` and `temporal-structure.ttl` are written for this dataset; the build never
  writes them.
- A **glossary file** (`english-glossary.ttl`, `computing-glossary.ttl`) holds a subject's
  glossary, its terms and their examples.
- Each file begins with a header: an `owl:Ontology` node named `nat:{file name}`, with a title,
  description, version (`owl:versionInfo`, `owl:versionIRI`), licence (Open Government Licence
  v3.0), rights (Crown copyright; the catalog's is Oak National Academy's) and `owl:imports`
  (none in the catalog). A programme structure file imports the ontology, its group's knowledge
  taxonomy, the curriculum, the temporal structure and its subject's glossary, if it has one;
  every other file but the catalog imports the ontology only.
- `catalog.ttl` describes the dataset `https://nationalcurriculum.uk/id/dataset/2028` (DCAT):
  its version, status, publisher, licence and source, and names the curriculum it describes
  (`dcterms:subject nat:national-curriculum`). It also lists each release, the components it
  holds and each file with its SHA-256 checksum.
- A released entity that leaves the curriculum is moved to a **withdrawn file** beside its old
  file (`{file name}-withdrawn.ttl`). It keeps its IRI, class and label (supporting
  guidance and examples keep their text instead), gains
  `owl:deprecated true` and a note naming the release that withdrew it, and loses its links. It
  does not say what replaces it: the source does not record that. A withdrawn file exists only
  where a component has withdrawn entities, and its header's title ends ", withdrawn entities".
  If a whole subject is withdrawn, its withdrawn files stay at the paths of its old files, with
  no current file beside them. If you load withdrawn files, filter on `owl:deprecated` to leave
  them out.

Each release publishes the dataset in several formats. The RDF formats are its canonical form:
the Turtle files, and the same statements in N-Triples, TriG, N-Quads and compact JSON-LD. The
TriG file has one named graph per dataset component, and the N-Quads file holds the same graphs
one statement per line. Each data file but the catalog is one component, with its withdrawn file
if it has one: a programme structure, a knowledge taxonomy, a glossary, the curriculum or the
temporal structure. Each graph is named
`https://nationalcurriculum.uk/id/dataset/2028/{component}`, after the file, and the catalog is
the default graph.

Two other formats are for tools that do not read RDF. Each holds the curriculum in a shape of
its own and adds nothing the RDF does not state, but neither is an exact copy of the RDF:

- The **property graph** CSV files hold the entities as nodes and the links between them as
  relationships, for graph databases. [Property graph format](../property-graph-format.md)
  describes them.
- The **SQLite database**, and the SQL schemas for a database of your own, hold the current
  curriculum as tables, without the catalog, the file headers or the withdrawn entities. Word
  lists and phonemes are rows of the `content_descriptor` table, and word list items rows of the
  `sub_content_descriptor` table; the `type` column gives the kind of each row. A word list
  item's labels are in `name` (English), `name_fr`, `name_es` and `name_de`, and a phoneme's
  graphemes in `graphemes_fr`, `graphemes_es` and `graphemes_de`.

## Why the data looks as it does

### SKOS for knowledge and glossaries

The knowledge taxonomy and the glossaries use
[SKOS](https://www.w3.org/TR/skos-reference/), so SKOS tools can browse them. Their classes
are subclasses of `skos:Concept` and `skos:ConceptScheme`, and every concept is also typed
`skos:Concept` explicitly, so queries need no inference. The programme and temporal structures
are not SKOS: they use `rdfs:label` and the `natcurric:` properties.

### One direction stated

Each link is stated once, on the entity that owns it and in that entity's file; the SKOS
hierarchy links are stated in both directions. The data is not loaded with inference, so a
query must use the stated property, or the inverse path `^property`, and not the inverse
property named in the ontology. For example, to find the schemes of a subject use
`?scheme natcurric:isSchemeOf nat:subject-history`, or
`nat:subject-history ^natcurric:isSchemeOf ?scheme`; `natcurric:hasScheme` returns nothing.

### Text as in the source

Labels, descriptions and guidance are published as the source gives them. Descriptor texts
are full statements, often starting with a lower-case letter or ending in "by:" or
"including:", where the sub-content descriptors continue the sentence. Line breaks in the text
are kept (written `\n` in the files). Some mathematics content uses Unicode mathematical
letters (𝑦) or LaTeX notation between double dollar signs (`$$a^n$$`).

### Deterministic files

The files are generated (except `curriculum.ttl` and `temporal-structure.ttl`) and written in a
fixed order: entities sorted by IRI, properties sorted, values sorted. There are no blank nodes
and no per-entity timestamps. The same source data always gives byte-identical files, so a
change between two versions is a real change in the data.

### Ontology and constraints

The ontology (`ontology/national-curriculum-ontology.ttl`) defines the classes and properties.
The SHACL shapes (`ontology/national-curriculum-constraints.ttl`) say what valid data must
contain, for example that a content group includes exactly one strand or sub-strand. See
[Validation](validation.md).

## Further reading

- [SPARQL examples](sparql-examples.md)
- [Property graph format](../property-graph-format.md)
- [Validation](validation.md)
- [SKOS Reference (W3C)](https://www.w3.org/TR/skos-reference/)
- [SKOS Primer (W3C)](https://www.w3.org/TR/skos-primer/)
