# Security policy

Oak National Academy has built and is maintaining this repository on behalf of the Department for
Education. If you find a security vulnerability, please tell us privately so that we can fix it.

**Do not report a security vulnerability in a public GitHub issue, pull request or discussion.**

## How to report a vulnerability

Report it in either of these ways:

- in the public repository, use **Report a vulnerability** in the
  [Security tab](https://github.com/oaknational/national-curriculum-dataset/security), which
  sends a private report to the maintainers;
- email <security@thenational.academy>.

In your first report, include:

- the repository and the file, workflow or release where the vulnerability is;
- a short description of the type of vulnerability, for example "exposed credential" or
  "cross-site scripting".

If the vulnerability can still be exploited, do not include full steps to reproduce it or a
working exploit in your first report. We will ask for more detail over encrypted email. You can
encrypt your messages with our
[PGP public key](https://www.thenational.academy/.well-known/pgp-key.txt).

Where possible, give us a proof of concept that is harmless and changes nothing. It helps us
assess your report quickly and accurately.

## Supported versions

The dataset is a draft. Only the latest release, and the code in this repository at that release,
receive fixes, including fixes for security vulnerabilities.

| Version | Supported |
|---|---|
| The latest release | Yes |
| Earlier releases | No |

## What is in scope

We would like to hear about vulnerabilities in:

- the code, configuration and scripts in this repository;
- the GitHub Actions workflows and the other build and release processes of this repository;
- the release files attached to each GitHub release, for example a file that does not match its
  published checksum;
- third-party dependencies, where the vulnerability affects how this repository uses them;
- secrets, credentials or tokens committed to this repository by mistake;
- personal data exposed through this repository.

## What is out of scope

Please do not report errors in the draft national curriculum data: they are not security
issues. Open an issue instead, as
[Getting help](https://github.com/oaknational/national-curriculum-dataset/blob/main/SUPPORT.md)
describes.

## When you are testing

Please:

- access only the minimum data you need to show the vulnerability;
- do not change or delete data that is not yours;
- do not share details of the vulnerability with anyone else until we have confirmed that it is
  fixed;
- securely delete any data you retrieve once you no longer need it.

## What happens next

We aim to acknowledge your report within 48 hours. We will then:

1. assess the report, and tell you if we need more information, or if it is out of scope or a
   duplicate;
2. prioritise a fix, based on its impact and how easy it is to exploit;
3. tell you when it is fixed, and ask you to confirm that the fix works.

Fixes can take time. You are welcome to ask for an update, but please do not ask more than once
every 14 days.
