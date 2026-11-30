# Getting help

This page says where to ask a question or report a problem with the draft national curriculum in
England (2028) dataset, what happens next, and how long it takes.

## What you can ask about here

[Open an issue](https://github.com/oaknational/national-curriculum-dataset/issues/new/choose)
about how this dataset represents the curriculum: the data files and formats, the model, the
identifiers, the scripts, the documentation, or a place where the data does not match the
published programme of study.

This repository does not change what the draft national curriculum itself says. The
[contributing guide](CONTRIBUTING.md) describes how you can give feedback on the draft
curriculum content.

## Opening an issue

Check the existing issues first: your question may already be answered.

Choose the form that fits:

- **Problem with the data or files:** something is wrong, missing, or does not load. Give the
  identifier or the file, and the release version.
- **Feedback on the documentation:** an example that does not work, or an explanation that is
  unclear.
- **Question about the model:** how to use a class or a relationship, or something you need
  that the model cannot express.

Please do not include personal data in an issue: everything in an issue is public.

## Reporting privately

Some reports must not go in a public issue:

- **A security vulnerability:** follow the [security policy](SECURITY.md), and do not put any
  detail of it in an issue.
- **Content that should not be here** (such as personal data or material that infringes
  someone's rights): tell the maintainers through one of the private routes in the
  [security policy](SECURITY.md), as
  [Corrections and takedown](README.md#corrections-and-takedown) explains.
- **Behaviour that breaks the code of conduct:** follow
  [Reporting a problem](CODE_OF_CONDUCT.md#reporting-a-problem).

## What we cannot help with

- General help with the standards the dataset uses, such as RDF, SPARQL, SHACL and JSON-LD: the
  communities and documentation of those standards are the best places to ask.
- Setting up or running a database or a triple store: see the documentation of the product
  you use.
- Pull requests: they are not accepted during the draft (see the
  [contributing guide](CONTRIBUTING.md)).

## How long it takes

- Every issue is acknowledged within **10 working days**.
- A correction to the data or the files is made in the **next release**. A published release
  never changes.
- If a release is found to be seriously wrong, a pinned issue says so straight away, until the
  release that corrects it is out.

## How issues are labelled

Each label says where an issue is in the process, or what it is about.

| Label | What it means |
|---|---|
| `needs triage` | New: a maintainer has not looked at it yet |
| `data error` | Something in the data or the release files is wrong, missing or does not load |
| `documentation` | The documentation is wrong, unclear or missing something |
| `model question` | A question or a request about the model: its classes, relationships and identifiers |
| `curriculum content` | Feedback on what the curriculum itself says, which this repository does not change |
| `confirmed` | A maintainer has checked it, and it will be fixed |
| `fixed in next release` | The fix is made and will be in the next release |
| `duplicate` | The same as another issue, which is linked |
| `won't fix` | It will not be changed, for the reason given in the issue |

## What happens to an issue

A maintainer reads every new issue, replies and labels it. Feedback on the curriculum itself is
pointed to the route in the [contributing guide](CONTRIBUTING.md) and closed. Duplicates, and
issues that will not be changed, are closed with the reason. Anything that needs a fix is fixed
in the next release, and the issue is closed when that release is published, with a link to its
change log.
