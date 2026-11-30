# SPARQL examples

This document gives example SPARQL queries over the dataset of the draft national curriculum
in England (2028). Read [Data model](data-model.md) first for the classes and links.

For SPARQL itself, see the
[SPARQL 1.1 Query Language specification (W3C)](https://www.w3.org/TR/sparql11-query/).

## Contents

- [Before you start](#before-you-start)
- [Running the queries](#running-the-queries)
- [The curriculum](#the-curriculum)
- [Subjects and schemes](#subjects-and-schemes)
- [Temporal structure](#temporal-structure)
- [Knowledge taxonomy](#knowledge-taxonomy)
- [Aims, supporting guidance and examples](#aims-supporting-guidance-and-examples)
- [Content for a subject in a key stage or year group](#content-for-a-subject-in-a-key-stage-or-year-group)
- [Content groups over several years or key stages](#content-groups-over-several-years-or-key-stages)
- [Glossaries](#glossaries)
- [Subject practices](#subject-practices)
- [Paths through the hierarchy](#paths-through-the-hierarchy)
- [Counts](#counts)
- [Data-quality checks](#data-quality-checks)

## Before you start

Every query on this page is run on the data before each release, and returns what the page
says it returns. The sample output is real, trimmed to a few rows, and long text is cut short
with "…". The [data model](data-model.md) has more queries: on
[word lists](data-model.md#word-lists), [phonemes](data-model.md#phonemes),
[statutory and non-statutory content](data-model.md#statutory-and-non-statutory-content) and
[reading a statement](data-model.md#reading-a-statement).

### Prefixes

Every query below uses these prefixes. Add them to the start of each query.

```sparql
PREFIX natcurric: <https://nationalcurriculum.uk/def/natcurric/>
PREFIX nat: <https://nationalcurriculum.uk/id/2028/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
```

### Follow the stated direction

Each link is stated in **one direction** in the data (see
[Object properties](data-model.md#object-properties)). The ontology defines an inverse for every
link but `natcurric:hasPupilTier` and `natcurric:hasStatutoryStatus`, but the inverse is not in
the data and no store used here infers it. So:

- use the stated property, for example `?scheme natcurric:isSchemeOf nat:subject-history`;
- or follow it backwards with an inverse path,
  `nat:subject-history ^natcurric:isSchemeOf ?scheme`;
- do not use the inverse property: `nat:subject-history natcurric:hasScheme ?scheme` returns
  nothing.

The SKOS links (`skos:broader` and `skos:narrower`, `skos:topConceptOf` and
`skos:hasTopConcept`) are stated in both directions.

### Labels

Programme and temporal entities (subjects, schemes, content groups, key stages and so on),
supporting guidance entries, examples and the guidance on selecting content have an
`rdfs:label`. SKOS concepts (disciplines, strands, descriptors, glossary terms) and the concept
schemes (the knowledge taxonomy and the glossaries) have a `skos:prefLabel`.

## Running the queries

### Locally with Python (rdflib)

The simplest way is to load a release's merged Turtle file, `national-curriculum-2028.ttl`,
which holds every data file and the ontology, then run a query:

```python
from pathlib import Path

from rdflib import Graph

graph = Graph().parse("national-curriculum-2028.ttl")
for row in graph.query(Path("query.rq").read_text()):
    print(row)
```

In a copy of this repository, you can instead load the data files and the ontology into one
graph:

```python
from pathlib import Path

from rdflib import Graph

graph = Graph()
graph.parse("ontology/national-curriculum-ontology.ttl")
for path in sorted(Path("data/natcurric-2028").rglob("*.ttl")):
    graph.parse(path)

for row in graph.query(Path("query.rq").read_text()):
    print(row)
```

### Locally with Apache Jena

With [Apache Jena](https://jena.apache.org/download/) installed, query a release's merged
Turtle file with `arq`:

```bash
arq --data=national-curriculum-2028.ttl --query=query.rq
```

In a copy of this repository, you can instead merge the files into one, then query it:

```bash
riot --output=NT ontology/national-curriculum-ontology.ttl \
  data/natcurric-2028/*.ttl data/natcurric-2028/subjects/*/*.ttl > natcurric-2028.nt
arq --data=natcurric-2028.nt --query=query.rq
```

### On your own SPARQL endpoint

Load the release's merged Turtle file into a SPARQL server, for example
[Apache Jena Fuseki](https://jena.apache.org/documentation/fuseki2/), and send the query in the
request body:

```bash
fuseki-server --file=national-curriculum-2028.ttl /national-curriculum-2028
curl -H "Content-Type: application/sparql-query" \
  -H "Accept: application/sparql-results+json" \
  --data-binary @query.rq \
  http://localhost:3030/national-curriculum-2028/sparql
```

There is no public SPARQL endpoint for this dataset.

## The curriculum

### List the subject groups of the curriculum

Each subject group states the curriculum it is part of, so follow `natcurric:isSubjectGroupOf`
backwards from the curriculum.

```sparql
SELECT ?group ?groupLabel WHERE {
  ?group natcurric:isSubjectGroupOf nat:national-curriculum ;
         rdfs:label ?groupLabel .
}
ORDER BY ?groupLabel
```

Sample output (13 rows):

```text
group                              | groupLabel
-----------------------------------|----------------------
nat:subjectgroup-art-and-design    | Art and design
nat:subjectgroup-citizenship       | Citizenship
nat:subjectgroup-computing         | Computing
```

## Subjects and schemes

### List the subjects and their subject groups

```sparql
SELECT ?subject ?subjectLabel ?groupLabel WHERE {
  ?subject a natcurric:Subject ;
           rdfs:label ?subjectLabel ;
           natcurric:isSubjectOf ?group .
  ?group rdfs:label ?groupLabel .
}
ORDER BY ?groupLabel ?subjectLabel
```

Sample output (17 rows):

```text
subject                           | subjectLabel          | groupLabel
----------------------------------|-----------------------|----------------------
nat:subject-design-and-technology | Design and technology | Design and technology
nat:subject-food-and-nutrition    | Food and nutrition    | Design and technology
nat:subject-drama                 | Drama                 | English
nat:subject-english               | English               | English
nat:subject-biology               | Biology               | The sciences
```

### List the schemes of a subject

A scheme is a subject in one key stage.

```sparql
SELECT ?scheme ?label ?keyStage WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-mathematics ;
          rdfs:label ?label ;
          natcurric:coversKeyStage ?keyStage .
}
ORDER BY ?keyStage
```

Sample output (4 rows):

```text
scheme                      | label            | keyStage
----------------------------|------------------|----------------
nat:scheme-ks1-mathematics  | KS1 Mathematics  | nat:key-stage-1
nat:scheme-ks2-mathematics  | KS2 Mathematics  | nat:key-stage-2
nat:scheme-ks3-mathematics  | KS3 Mathematics  | nat:key-stage-3
nat:scheme-ks4-mathematics  | KS4 Mathematics  | nat:key-stage-4
```

## Temporal structure

### List the key stages with their phase and ages

```sparql
SELECT ?keyStage ?label ?phase ?lower ?upper WHERE {
  ?keyStage a natcurric:KeyStage ;
            rdfs:label ?label ;
            natcurric:isKeyStageOf ?phase ;
            natcurric:lowerAgeBoundary ?lower ;
            natcurric:upperAgeBoundary ?upper .
}
ORDER BY ?lower
```

Sample output (4 rows):

```text
keyStage         | label        | phase                | lower | upper
-----------------|--------------|----------------------|-------|------
nat:key-stage-1  | Key Stage 1  | nat:phase-primary    | 5     | 7
nat:key-stage-2  | Key Stage 2  | nat:phase-primary    | 7     | 11
nat:key-stage-3  | Key Stage 3  | nat:phase-secondary  | 11    | 14
nat:key-stage-4  | Key Stage 4  | nat:phase-secondary  | 14    | 16
```

### List the year groups of a key stage

Year groups have no position: sort them by age.

```sparql
SELECT ?year ?label ?lower ?upper WHERE {
  ?year natcurric:isYearGroupOf nat:key-stage-2 ;
        rdfs:label ?label ;
        natcurric:lowerAgeBoundary ?lower ;
        natcurric:upperAgeBoundary ?upper .
}
ORDER BY ?lower
```

Sample output (4 rows):

```text
year        | label   | lower | upper
------------|---------|-------|------
nat:year-3  | Year 3  | 7     | 8
nat:year-4  | Year 4  | 8     | 9
nat:year-5  | Year 5  | 9     | 10
nat:year-6  | Year 6  | 10    | 11
```

### Count the year groups in each key stage

```sparql
SELECT ?phaseLabel ?keyStageLabel (COUNT(?year) AS ?yearGroups) WHERE {
  ?keyStage natcurric:isKeyStageOf ?phase ;
            rdfs:label ?keyStageLabel .
  ?phase rdfs:label ?phaseLabel .
  ?year natcurric:isYearGroupOf ?keyStage .
}
GROUP BY ?phaseLabel ?keyStageLabel
ORDER BY ?keyStageLabel
```

Sample output (4 rows):

```text
phaseLabel | keyStageLabel | yearGroups
-----------|---------------|-----------
Primary    | Key Stage 1   | 2
Primary    | Key Stage 2   | 4
Secondary  | Key Stage 3   | 3
Secondary  | Key Stage 4   | 2
```

## Knowledge taxonomy

### List the disciplines

The disciplines are the top concepts of the knowledge taxonomy.

```sparql
SELECT ?discipline ?label WHERE {
  nat:knowledge-taxonomy skos:hasTopConcept ?discipline .
  ?discipline skos:prefLabel ?label .
}
ORDER BY ?label
```

Sample output (13 rows):

```text
discipline                     | label
-------------------------------|------------------------
nat:discipline-art-and-design  | Art and design
nat:discipline-citizenship     | Citizenship
nat:discipline-computing       | Computing
…
nat:discipline-the-sciences    | The sciences
```

### List the strands and sub-strands of a discipline

```sparql
SELECT ?strandLabel ?subStrandLabel WHERE {
  ?strand skos:broader nat:discipline-geography ;
          skos:prefLabel ?strandLabel .
  ?subStrand skos:broader ?strand ;
             skos:prefLabel ?subStrandLabel .
}
ORDER BY ?strandLabel ?subStrandLabel
```

Sample output (8 rows):

```text
strandLabel                         | subStrandLabel
------------------------------------|----------------------------------
Disciplinary knowledge in geography | Fieldwork
Disciplinary knowledge in geography | Geographical concepts
Disciplinary knowledge in geography | Geographical enquiry
Disciplinary knowledge in geography | Geographical skills
Substantive knowledge in geography  | Human geography
Substantive knowledge in geography  | People – environment interactions
Substantive knowledge in geography  | Physical geography
Substantive knowledge in geography  | Place knowledge
```

### List the content descriptors of a sub-strand, with how many sub-content descriptors each has

Many content descriptors have no sub-content descriptors, so an `OPTIONAL` gives them a count
of 0.

```sparql
SELECT ?descriptor ?label (COUNT(?sub) AS ?subContentDescriptors) WHERE {
  ?descriptor a natcurric:ContentDescriptor ;
              skos:broader nat:substrand-transcription-21344673 ;
              skos:prefLabel ?label .
  OPTIONAL { ?descriptor skos:narrower ?sub }
}
GROUP BY ?descriptor ?label
ORDER BY DESC(?subContentDescriptors) ?label
```

Sample output (24 rows):

```text
descriptor                                                          | label                                                         | subContentDescriptors
--------------------------------------------------------------------|---------------------------------------------------------------|----------------------
nat:contentdescriptor-learn-additional-ways-to-spell-particular-sounds-including-0d483bc4 | learn additional ways to spell particular sounds, including: | 17
nat:contentdescriptor-increase-the-legibility-consistency-and-quality-of-their-0e47a416 | increase the legibility, consistency and quality of their handwriting by: | 7
nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9         | use prefixes and suffixes, by:                                | 5
…
nat:contentdescriptor-write-from-memory-simple-sentences-dictated-by-the-teacher-19c7f26b | write from memory simple sentences dictated by the teacher … | 0
```

### List the sub-content descriptors of a content descriptor

```sparql
SELECT ?sub ?label WHERE {
  nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9 skos:narrower ?sub .
  ?sub skos:prefLabel ?label .
  # Keep the English label: a word list item also has French, Spanish and German ones.
  FILTER (LANG(?label) = "en")
}
ORDER BY ?label
```

Sample output (5 rows):

```text
sub                                                                 | label
--------------------------------------------------------------------|----------------------------------------------
nat:subcontentdescriptor-adding-suffixes-beginning-with-vowel-letters-to-words-of-11714f75 | adding suffixes beginning with vowel letters to words of more than one syllable
nat:subcontentdescriptor-using-further-prefixes-4acc5786            | using further prefixes
nat:subcontentdescriptor-using-the-suffix-ation-to-form-nouns-from-verbs-89f852ee | using the suffix –ation to form nouns from verbs
nat:subcontentdescriptor-using-the-suffix-ly-to-form-adverbs-from-adjectives-0acd5a94 | using the suffix –ly to form adverbs from adjectives
nat:subcontentdescriptor-using-the-suffix-ous-338b736e              | using the suffix –ous
```

### Find strands covered by more than one subject

```sparql
SELECT ?strandLabel ?subjectLabel WHERE {
  ?subject natcurric:coversStrand ?strand ;
           rdfs:label ?subjectLabel .
  ?strand skos:prefLabel ?strandLabel .
  {
    SELECT ?strand WHERE { ?anySubject natcurric:coversStrand ?strand }
    GROUP BY ?strand
    HAVING (COUNT(?anySubject) > 1)
  }
}
ORDER BY ?strandLabel ?subjectLabel
```

Sample output (3 rows):

```text
strandLabel                                         | subjectLabel
----------------------------------------------------|-------------
Thinking and working scientifically in the sciences | Biology
Thinking and working scientifically in the sciences | Chemistry
Thinking and working scientifically in the sciences | Physics
```

## Aims, supporting guidance and examples

### List the aims of a subject in order

The text of an aim is its `rdfs:label`; sort by `aimPosition` to read a subject's aims in the
order the curriculum gives them.

```sparql
SELECT ?position ?text WHERE {
  nat:subject-geography natcurric:hasAim ?aim .
  ?aim natcurric:aimPosition ?position ;
       rdfs:label ?text .
}
ORDER BY ?position
```

Sample output (5 rows):

```text
position | text
---------|----------------------------------------------------------------------------------
1        | develop knowledge about the location and geographical characteristics of places …
2        | develop and use speaking, listening, reading and writing to explore geographical …
3        | understand how processes give rise to the world’s key physical and human features, …
```

### Read the supporting guidance of a descriptor in order

Supporting guidance is a list of entries; sort by `guidancePosition` to read it in its
authored order. Each entry's text is its `dcterms:description`.

```sparql
SELECT ?position ?text WHERE {
  nat:subcontentdescriptor-using-further-prefixes-4acc5786 natcurric:hasSupportingGuidance ?entry .
  ?entry natcurric:guidancePosition ?position ;
         dcterms:description ?text .
}
ORDER BY ?position
```

Sample output (9 rows):

```text
position | text
---------|-----------------------------------------------------------------------------------
1        | Most prefixes are added to the beginning of root words without any changes in spelling, …
2        | Like un–, the prefixes dis– and mis– have negative meanings. Example words: …
3        | The prefix in– can mean both ‘not’ and ‘in’/‘into’. …
…
9        | auto– means ‘self’ or ‘own’. Example words: autobiography, autograph.
```

### Read the examples of a descriptor in order

Examples are a list of their own; sort by `examplePosition` to read them in their authored
order. Each example's text is its `dcterms:description`.

```sparql
SELECT ?position ?text WHERE {
  nat:subcontentdescriptor-cause-consequence-change-and-continuity-similarity-and-52b6a8c6 natcurric:hasExample ?example .
  ?example natcurric:examplePosition ?position ;
           dcterms:description ?text .
}
ORDER BY ?position
```

Sample output (10 rows):

```text
position | text
---------|-----------------------------------------------------------------------------------
1        | How did farming begin? (cause)
2        | How did Alexander the Great build such a vast empire? (cause)
3        | Why did Baghdad become a centre of learning? (cause)
…
10       | What was the impact of Christianity on the peoples of the Roman Empire? (consequence)
```

## Content for a subject in a key stage or year group

### Content for a subject in a key stage

Go from the subject to its scheme for the key stage, then to the scheme's content groups and the
content descriptors they include.

```sparql
SELECT ?parentLabel ?descriptor ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-geography ;
          natcurric:coversKeyStage nat:key-stage-3 .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:includesStrandOrSubStrand ?parent ;
                natcurric:includesContentDescriptor ?descriptor .
  ?parent skos:prefLabel ?parentLabel .
  ?descriptor skos:prefLabel ?label .
}
ORDER BY ?parentLabel ?label
```

Sample output (15 rows):

```text
parentLabel           | descriptor                                                                  | label
----------------------|-----------------------------------------------------------------------------|----------------------------------
Fieldwork             | nat:contentdescriptor-undertake-fieldwork-throughout-this-key-stage-in-locations-f1411db4 | undertake fieldwork throughout this key stage …
Geographical concepts | nat:contentdescriptor-understand-and-apply-concepts-such-as-place-scale-diversity-81a09460 | understand and apply concepts such as place, scale, …
Geographical skills   | nat:contentdescriptor-analyse-and-interpret-different-sets-of-geographical-data-ffd9f90c | analyse and interpret different sets of geographical data, including by:
```

### Content for a subject in a year group

Only some subjects give year groups (mathematics, English and the sciences); the others give
key stages only.

```sparql
SELECT ?contentGroupLabel ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-mathematics .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:coversYearGroup nat:year-5 ;
                rdfs:label ?contentGroupLabel ;
                natcurric:includesContentDescriptor ?descriptor .
  ?descriptor skos:prefLabel ?label .
}
ORDER BY ?contentGroupLabel ?label
```

Sample output (59 rows):

```text
contentGroupLabel                | label
---------------------------------|---------------------------------------------------------------
Mathematics Year 5 - Calculation | add and subtract decimals, including combinations of whole numbers and decimals, …
Mathematics Year 5 - Probability | classify future outcomes as more, less, or equally likely, and justify these
Mathematics Year 5 - Time        | compare the duration of events
```

## Content groups over several years or key stages

### List the content groups taught over several year groups

A content group with several year groups is taught during those years.

```sparql
SELECT ?contentGroup ?label ?year WHERE {
  ?contentGroup natcurric:coversYearGroup ?year ;
                rdfs:label ?label .
  {
    SELECT ?contentGroup WHERE { ?contentGroup natcurric:coversYearGroup ?anyYear }
    GROUP BY ?contentGroup
    HAVING (COUNT(?anyYear) > 1)
  }
}
ORDER BY ?label ?year
```

Sample output (36 rows, two for each of 18 content groups):

```text
contentGroup                                                 | label                                 | year
-------------------------------------------------------------|---------------------------------------|-----------
nat:contentgroup-ks2-english-year-3-4-composition-237d545e   | English Years 3 and 4 - Composition   | nat:year-3
nat:contentgroup-ks2-english-year-3-4-composition-237d545e   | English Years 3 and 4 - Composition   | nat:year-4
nat:contentgroup-ks2-english-year-3-4-comprehension-32fd76b5 | English Years 3 and 4 - Comprehension | nat:year-3
```

### Content taught during a year group, including multi-year content groups

Asking for one year group also finds the content groups that span it: here, years 3 and 4.

```sparql
SELECT ?contentGroupLabel ?label WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-english .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:coversYearGroup nat:year-4 ;
                rdfs:label ?contentGroupLabel ;
                natcurric:includesContentDescriptor ?descriptor .
  ?descriptor skos:prefLabel ?label .
}
ORDER BY ?contentGroupLabel ?label
```

Sample output (28 rows):

```text
contentGroupLabel                     | label
--------------------------------------|----------------------------------------------------------
English Years 3 and 4 - Composition   | check their redraft is accurate and coherent (edit) by:
English Years 3 and 4 - Composition   | create clearly structured narratives, poems, information and persuasive texts
English Years 3 and 4 - Comprehension | understand the texts they read and those read to them by:
```

### List the RSHE content groups that belong to two schemes

Relationships, sex and health education content taught once across key stages 1 and 2, or
across key stages 3 and 4, has one content group that belongs to both schemes and has no year
groups.

```sparql
SELECT ?contentGroup ?label (MIN(?keyStageLabel) AS ?from) (MAX(?keyStageLabel) AS ?to) WHERE {
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                rdfs:label ?label .
  ?scheme natcurric:coversKeyStage/rdfs:label ?keyStageLabel .
  {
    SELECT ?contentGroup WHERE { ?contentGroup natcurric:isContentGroupOf ?anyScheme }
    GROUP BY ?contentGroup
    HAVING (COUNT(?anyScheme) > 1)
  }
}
GROUP BY ?contentGroup ?label
ORDER BY ?label
```

Sample output (26 rows):

```text
contentGroup                                                                          | label                                                                   | from        | to
--------------------------------------------------------------------------------------|-------------------------------------------------------------------------|-------------|------------
nat:contentgroup-primary-relationships-sex-and-health-education-being-safe-53570f07   | Relationships, sex and health education Key Stages 1 and 2 - Being safe | Key Stage 1 | Key Stage 2
nat:contentgroup-secondary-relationships-sex-and-health-education-being-safe-53570f07 | Relationships, sex and health education Key Stages 3 and 4 - Being safe | Key Stage 3 | Key Stage 4
```

### Content for RSHE in one key stage

Asking for key stage 2 finds the content groups that span key stages 1 and 2. Their content is
taught at some point during that span, so it is also returned for key stage 1.

```sparql
SELECT ?contentGroupLabel (COUNT(?descriptor) AS ?descriptors) WHERE {
  ?scheme natcurric:isSchemeOf nat:subject-relationships-sex-and-health-education ;
          natcurric:coversKeyStage nat:key-stage-2 .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                rdfs:label ?contentGroupLabel ;
                natcurric:includesContentDescriptor ?descriptor .
}
GROUP BY ?contentGroupLabel
ORDER BY ?contentGroupLabel
```

Sample output (13 rows):

```text
contentGroupLabel                                                               | descriptors
--------------------------------------------------------------------------------|------------
Relationships, sex and health education Key Stages 1 and 2 - Being safe         | 7
Relationships, sex and health education Key Stages 1 and 2 - Caring friendships | 7
Relationships, sex and health education Key Stages 1 and 2 - Developing bodies  | 3
```

## Glossaries

### List the glossaries, with how many terms each has

```sparql
SELECT ?subjectLabel ?glossaryLabel (COUNT(?term) AS ?terms) WHERE {
  ?subject natcurric:hasGlossary ?glossary ;
           rdfs:label ?subjectLabel .
  ?glossary skos:prefLabel ?glossaryLabel .
  ?term skos:topConceptOf ?glossary .
}
GROUP BY ?subjectLabel ?glossaryLabel
ORDER BY ?subjectLabel
```

Sample output (2 rows):

```text
subjectLabel | glossaryLabel      | terms
-------------|--------------------|------
Computing    | Computing glossary | 104
English      | English glossary   | 108
```

### Look up a term in every glossary

A name is unique within a glossary, but two subjects can define the same name differently.

```sparql
SELECT ?subjectLabel ?definition WHERE {
  ?term skos:prefLabel "Repetition"@en ;
        skos:definition ?definition ;
        skos:inScheme ?glossary .
  ?subject natcurric:hasGlossary ?glossary ;
           rdfs:label ?subjectLabel .
}
ORDER BY ?subjectLabel
```

Sample output (2 rows):

```text
subjectLabel | definition
-------------|------------------------------------------------------------------------------------------
Computing    | Repeating instructions within an algorithm or program.
English      | A literary device where a word, phrase or sound is used multiple times to create an effect.
```

### Read the examples of a glossary term in order

```sparql
SELECT ?position ?text WHERE {
  ?term skos:inScheme nat:glossary-english ;
        skos:prefLabel "Adverb"@en ;
        natcurric:hasExample ?example .
  ?example natcurric:examplePosition ?position ;
           dcterms:description ?text .
}
ORDER BY ?position
```

Sample output (7 rows):

```text
position | text
---------|------------------------------------------------------------------------------------
1        | Usha soon started snoring loudly. [adverbs modifying the verbs started and snoring]
2        | That match was really exciting! [adverb modifying the adjective exciting]
3        | We don’t get to play games very often. [adverb modifying the other adverb, often]
…
7        | Not adverbs: …
```

## Subject practices

### List the subject practice groups, with their practices and statements

```sparql
SELECT ?subjectLabel ?groupLabel (COUNT(DISTINCT ?practice) AS ?practices)
       (COUNT(?statement) AS ?statements) WHERE {
  ?subject natcurric:hasSubjectPracticeGroup ?group ;
           rdfs:label ?subjectLabel .
  ?group rdfs:label ?groupLabel ;
         natcurric:hasSubjectPractice ?practice .
  ?practice natcurric:hasSubjectPracticeStatement ?statement .
}
GROUP BY ?subjectLabel ?groupLabel
ORDER BY ?subjectLabel
```

Sample output (4 rows):

```text
subjectLabel       | groupLabel                  | practices | statements
-------------------|-----------------------------|-----------|-----------
English            | Literacy, oracy and English | 3         | 3
Languages          | Minimum core content        | 5         | 26
Mathematics        | Mathematical practices      | 4         | 18
Physical education | Physical activity areas     | 4         | 4
```

### Read a subject's practices and statements in order

```sparql
SELECT ?practicePosition ?practiceLabel ?statementPosition ?text WHERE {
  nat:subject-mathematics natcurric:hasSubjectPracticeGroup ?group .
  ?group natcurric:hasSubjectPractice ?practice .
  ?practice natcurric:subjectPracticePosition ?practicePosition ;
            rdfs:label ?practiceLabel ;
            natcurric:hasSubjectPracticeStatement ?statement .
  ?statement natcurric:subjectPracticeStatementPosition ?statementPosition ;
             dcterms:description ?text .
}
ORDER BY ?practicePosition ?statementPosition
```

Sample output (18 rows):

```text
practicePosition | practiceLabel              | statementPosition | text
-----------------|----------------------------|-------------------|------------------------------------------------------------------
1                | Mathematical thinking      | 1                 | form, test and refine conjectures, selecting examples purposefully …
1                | Mathematical thinking      | 2                 | use counterexamples appropriately to disprove a general statement
…
4                | Mathematical justification | 3                 | explain how conclusions depend on the assumptions made and definitions used
```

## Paths through the hierarchy

### From a descriptor up to its discipline

Where a content descriptor sits under a sub-strand, each step up can be named. A strand that has
no sub-strands holds its content descriptors itself, so to reach the strand at either depth, use
[Find the strand of a content descriptor](#find-the-strand-of-a-content-descriptor).

```sparql
SELECT ?disciplineLabel ?strandLabel ?subStrandLabel ?descriptorLabel WHERE {
  nat:subcontentdescriptor-using-further-prefixes-4acc5786 skos:broader ?descriptor .
  ?descriptor skos:broader ?subStrand ;
              skos:prefLabel ?descriptorLabel .
  ?subStrand skos:broader ?strand ;
             skos:prefLabel ?subStrandLabel .
  ?strand skos:broader ?discipline ;
          skos:prefLabel ?strandLabel .
  ?discipline skos:prefLabel ?disciplineLabel .
}
```

Sample output (1 row):

```text
disciplineLabel | strandLabel | subStrandLabel | descriptorLabel
----------------|-------------|----------------|-------------------------------
English         | Writing     | Transcription  | use prefixes and suffixes, by:
```

### All the ancestors of a concept

The property path `skos:broader+` follows one or more steps up.

```sparql
SELECT ?ancestor ?class ?label WHERE {
  nat:subcontentdescriptor-using-further-prefixes-4acc5786 skos:broader+ ?ancestor .
  ?ancestor a ?class ;
            skos:prefLabel ?label .
  FILTER(STRSTARTS(STR(?class), STR(natcurric:)))
}
```

Sample output (4 rows):

```text
ancestor                                                    | class                       | label
------------------------------------------------------------|-----------------------------|-------------------------------
nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9 | natcurric:ContentDescriptor | use prefixes and suffixes, by:
nat:substrand-transcription-21344673                        | natcurric:SubStrand         | Transcription
nat:strand-english-writing                                  | natcurric:Strand            | Writing
nat:discipline-english                                      | natcurric:Discipline        | English
```

### Find the strand of a content descriptor

A content descriptor sits under a sub-strand, or directly under a strand that has no
sub-strands, as the programme of study sets it out. Follow `skos:broader` one or more times to
reach its strand at either depth:

```sparql
SELECT ?descriptor ?strandLabel WHERE {
  VALUES ?descriptor {
    nat:contentdescriptor-compare-contact-and-non-contact-forces-c7710941
    nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9
  }
  ?descriptor skos:broader+ ?strand .
  ?strand a natcurric:Strand ;
          skos:prefLabel ?strandLabel .
}
ORDER BY ?descriptor
```

Sample output (2 rows): the first descriptor is directly under its strand, the second under a
sub-strand of its strand.

```text
descriptor                                                            | strandLabel
----------------------------------------------------------------------|------------------
nat:contentdescriptor-compare-contact-and-non-contact-forces-c7710941 | Forces and motion
nat:contentdescriptor-use-prefixes-and-suffixes-by-ce95c7a9           | Writing
```

### From a strand or sub-strand to the content groups that include it

The link is stated on the content group (`includesStrandOrSubStrand`), and works the same for a
strand that holds content descriptors as for a sub-strand. Start from the content group; this
returns **5 rows**:

```sparql
SELECT ?contentGroup ?schemeLabel WHERE {
  ?contentGroup natcurric:includesStrandOrSubStrand nat:substrand-probability-f3a9f839 ;
                natcurric:isContentGroupOf ?scheme .
  ?scheme rdfs:label ?schemeLabel .
}
ORDER BY ?contentGroup
```

Or start from the sub-strand and follow the link backwards with `^`:

```sparql
SELECT ?contentGroup ?schemeLabel WHERE {
  nat:substrand-probability-f3a9f839 ^natcurric:includesStrandOrSubStrand ?contentGroup .
  ?contentGroup natcurric:isContentGroupOf/rdfs:label ?schemeLabel .
}
ORDER BY ?contentGroup
```

Sample output (5 rows), the same for both queries:

```text
contentGroup                                                 | schemeLabel
-------------------------------------------------------------|----------------
nat:contentgroup-ks2-mathematics-year-4-probability-f3a9f839 | KS2 Mathematics
nat:contentgroup-ks2-mathematics-year-5-probability-f3a9f839 | KS2 Mathematics
nat:contentgroup-ks2-mathematics-year-6-probability-f3a9f839 | KS2 Mathematics
nat:contentgroup-ks3-mathematics-probability-f3a9f839        | KS3 Mathematics
nat:contentgroup-ks4-mathematics-probability-f3a9f839        | KS4 Mathematics
```

The inverse property is not in the data, so this query returns **no rows**:

```sparql
SELECT ?parent ?contentGroup WHERE {
  ?parent natcurric:isStrandOrSubStrandIncludedBy ?contentGroup .
}
```

## Counts

### Content descriptors per subject and key stage

Content in an RSHE content group that spans two key stages is counted in both. Biology,
chemistry and physics share some content descriptors, such as those of the strand "Thinking and
working scientifically", so a shared descriptor is counted for each subject that includes it,
and the counts add up to more than the number of content descriptors. To count each content
descriptor once, count by discipline: the three sciences are one discipline.

```sparql
SELECT ?subjectLabel ?keyStage (COUNT(DISTINCT ?descriptor) AS ?contentDescriptors) WHERE {
  ?scheme natcurric:isSchemeOf ?subject ;
          natcurric:coversKeyStage ?keyStage .
  ?subject rdfs:label ?subjectLabel .
  ?contentGroup natcurric:isContentGroupOf ?scheme ;
                natcurric:includesContentDescriptor ?descriptor .
}
GROUP BY ?subjectLabel ?keyStage
ORDER BY ?subjectLabel ?keyStage
```

Sample output (57 rows):

```text
subjectLabel | keyStage        | contentDescriptors
-------------|-----------------|-------------------
Mathematics  | nat:key-stage-1 | 64
Mathematics  | nat:key-stage-2 | 180
Mathematics  | nat:key-stage-3 | 101
Mathematics  | nat:key-stage-4 | 92
```

### Entities per class

```sparql
SELECT ?class (COUNT(?entity) AS ?entities) WHERE {
  ?entity a ?class .
  FILTER(STRSTARTS(STR(?class), STR(natcurric:)))
  FILTER(STRSTARTS(STR(?entity), STR(nat:)))
}
GROUP BY ?class
ORDER BY DESC(?entities)
```

Sample output (26 rows):

```text
class                             | entities
----------------------------------|---------
natcurric:ContentDescriptor       | 2055
natcurric:Example                 | 1614
natcurric:SubContentDescriptor    | 1596
natcurric:SupportingGuidance      | 1420
natcurric:WordListItem            | 799
natcurric:ContentGroup            | 482
natcurric:GlossaryTerm            | 212
natcurric:SubStrand               | 116
natcurric:WordList                | 105
natcurric:Aim                     | 93
natcurric:Phoneme                 | 77
natcurric:Strand                  | 63
…
natcurric:KnowledgeTaxonomy       | 1
```

### The data files and their versions

Each file has a header node named after the file.

```sparql
SELECT ?file ?title ?version WHERE {
  ?file a owl:Ontology ;
        <http://purl.org/dc/elements/1.1/title> ?title ;
        owl:versionInfo ?version .
  FILTER(STRSTARTS(STR(?file), STR(nat:)))
}
ORDER BY ?file
```

Sample output (35 rows: the 34 data files and `catalog.ttl`), without the version column:

```text
file                                   | title
---------------------------------------|---------------------------------------------------------------------------------
nat:art-and-design-knowledge-taxonomy  | Draft national curriculum in England (2028) - Art and design knowledge taxonomy
nat:art-and-design-programme-structure | Draft national curriculum in England (2028) - Art and design programme structure
nat:biology-programme-structure        | Draft national curriculum in England (2028) - Biology programme structure
```

## Data-quality checks

The dataset is validated with SHACL before it is published (see [Validation](validation.md)).
These queries show how to make similar checks yourself. Each one says what it returns today.
The release's Turtle file also holds the withdrawn entities, which have lost their links, so
the queries about content leave them out with
`FILTER NOT EXISTS { ?entity owl:deprecated true }`.

### Content descriptors in no content group

Expected result: **no rows**. Every content descriptor is included in a content group.

```sparql
SELECT ?descriptor WHERE {
  ?descriptor a natcurric:ContentDescriptor .
  FILTER NOT EXISTS { ?contentGroup natcurric:includesContentDescriptor ?descriptor }
  FILTER NOT EXISTS { ?descriptor owl:deprecated true }
}
```

### Year groups outside their content group's key stages

Expected result: **no rows**. A content group's year groups lie within the key stages of its
schemes.

```sparql
SELECT ?contentGroup ?year WHERE {
  ?contentGroup natcurric:coversYearGroup ?year .
  ?year natcurric:isYearGroupOf ?keyStage .
  FILTER NOT EXISTS {
    ?contentGroup natcurric:isContentGroupOf/natcurric:coversKeyStage ?keyStage
  }
}
```

### Positions that are not 1, 2, 3 and so on

Expected result: **no rows**. Each subject's aims, each descriptor's guidance entries, the
examples of each descriptor and glossary term, each group's subject practices and each
practice's statements are numbered from 1 with no gaps or repeats.

```sparql
SELECT ?parent ?list (COUNT(?entry) AS ?entries) (MIN(?position) AS ?first) (MAX(?position) AS ?last) WHERE {
  { ?parent natcurric:hasAim ?entry .
    ?entry natcurric:aimPosition ?position .
    BIND("aims" AS ?list) }
  UNION
  { ?parent natcurric:hasSupportingGuidance ?entry .
    ?entry natcurric:guidancePosition ?position .
    BIND("guidance" AS ?list) }
  UNION
  { ?parent natcurric:hasExample ?entry .
    ?entry natcurric:examplePosition ?position .
    BIND("examples" AS ?list) }
  UNION
  { ?parent natcurric:hasSubjectPractice ?entry .
    ?entry natcurric:subjectPracticePosition ?position .
    BIND("practices" AS ?list) }
  UNION
  { ?parent natcurric:hasSubjectPracticeStatement ?entry .
    ?entry natcurric:subjectPracticeStatementPosition ?position .
    BIND("statements" AS ?list) }
}
GROUP BY ?parent ?list
HAVING (MIN(?position) != 1 || MAX(?position) != COUNT(DISTINCT ?position) || COUNT(?entry) != COUNT(DISTINCT ?position))
```

### Broader links without the matching narrower link

Expected result: **no rows**. The SKOS hierarchy is stated in both directions.

```sparql
SELECT ?concept WHERE {
  ?concept skos:broader ?parent .
  FILTER NOT EXISTS { ?parent skos:narrower ?concept }
}
```

### Entities without a label

Expected result: **no rows**.

```sparql
SELECT ?entity ?class WHERE {
  ?entity a ?class .
  FILTER(STRSTARTS(STR(?class), STR(natcurric:)))
  FILTER NOT EXISTS { ?entity rdfs:label|skos:prefLabel ?label }
  FILTER NOT EXISTS { ?entity owl:deprecated true }
}
```

### Sub-strands with no content descriptors

Expected result: **no rows**.

```sparql
SELECT ?subStrand ?label WHERE {
  ?subStrand a natcurric:SubStrand ;
             skos:prefLabel ?label .
  FILTER NOT EXISTS { ?subStrand skos:narrower ?child }
  FILTER NOT EXISTS { ?subStrand owl:deprecated true }
}
```

## Further reading

- [Data model](data-model.md)
- [Validation](validation.md)
- [SPARQL 1.1 Query Language (W3C)](https://www.w3.org/TR/sparql11-query/)
- [SPARQL 1.1 property paths (W3C)](https://www.w3.org/TR/sparql11-query/#propertypaths)
