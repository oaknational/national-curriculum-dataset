# Workflows

This repository has four GitHub Actions workflows. Each release arrives as one commit and a
tag, made by the copy from the dataset's development repository; the workflows check that
commit, build the release files from it, and publish them.

| Workflow | File | Runs on | What it does |
|---|---|---|---|
| CI | `ci.yml` | Every push to `main`, every pull request, and by hand | Checks the data against its SHACL shapes, and the scripts with ruff and their tests |
| Link check | `link-check.yml` | Every Monday, and by hand | Checks every link in the Markdown files, with the rules in `lychee.toml` |
| Release | `release.yml` | A release tag `natcurric-2028/v{version}`, and by hand with a tag | Builds the release files, and publishes the GitHub release |
| Smoke test | `smoke-test.yml` | After each release, from the Release workflow, and by hand with a tag | Downloads the release and uses it as a data user would |

"By hand" means from the **Actions** tab: choose the workflow, then **Run workflow**.

No workflow has a path filter: each release changes the data, the scripts and the
documentation together, so every check is needed on every commit.

## CI

| Job | What it runs |
|---|---|
| The data passes its SHACL shapes | `scripts/validate_shacl.py` over `data/natcurric-2028/` |
| The scripts pass lint and their tests | `ruff check`, `ruff format --check` and `pytest`, over `scripts/` and `tests/` |

## Release

The workflow has two jobs. The first builds the release with a token that can only read; the
second signs and publishes it, and runs only GitHub's own actions and the `gh` command, so
nothing the build installs or runs can sign an attestation or change a release.

The build job:

1. Checks that the tag has the form `natcurric-2028/v{major}.{minor}.{patch}`, and that its
   commit is on `main`.
2. Stops if the release exists already: a published release never changes.
3. Installs Java 21, Apache Jena (checking its SHA-512 checksum) and the scripts' locked
   dependencies, with no cache: the release is built from its commit and the lockfile alone.
4. Checks that every file gives the version it should (`scripts/check_release_version.py`): the
   ontology, the shapes, the catalog and the README's release badge give the tag's; each data file gives its component's current version, as the catalog lists it.
5. Runs `scripts/build_static_data.sh`, which builds every release file, validates the data
   with the SHACL shapes and stops on any violation, then checks that the files agree
   (`scripts/check_release_files.py`).
6. Adds the release's change log in JSON and its JSON Schema, as `change-log.json` and
   `change-log.schema.json`, so that a tool that downloads the release can read what changed.
7. Checks every RDF file with Jena's `riot --validate`, and counts the triples.
8. Writes `checksums-sha256.txt` and `distribution-info.json`, which records the commit, the
   tag, the build time, the number of triples and the version of every tool the build used.
9. Passes the files to the publish job.

The publish job:

1. Attests the build provenance of every file, so that anyone can check where a file came
   from with `gh attestation verify`, when the repository is public.
2. Creates the GitHub release with every file attached, the release's change log's heading
   as its title and the rest of the change log as its notes. It is the latest release unless
   a release with a higher version exists.

Then the smoke test runs on the release.

If a release run fails, a maintainer fixes it without changing the release's commit or tag,
which are public: if a download timed out or GitHub failed, they run the workflow again by
hand with the same tag; if the release files cannot be built, they cut a new release with
the next patch version.

## Smoke test

1. Checks out the tag, and installs the scripts' locked dependencies, with no cache.
2. Downloads every file of the GitHub release, and checks them against
   `checksums-sha256.txt`.
3. Checks the build provenance of every file with `gh attestation verify`: that the Release
   workflow itself signed it, on one of GitHub's own runners. It does so when the
   repository is public.
4. Runs `scripts/check_downloaded_release.py`: every query of the user guide on the release's
   Turtle file, then on its SQLite database; then loads the data into SQLite, and into a
   PostgreSQL database on the machine that runs the workflow, with the release's schemas,
   and checks that each table has the same rows.
5. Writes the result on the run's page.

## Security of the workflows

- Each workflow's token can only read the repository, except the token of the Release
  workflow's publish job, which can also create the release and its attestations.
- Every action is pinned to a full commit, with its version in a comment.
- Every tool a workflow downloads is checked before it runs: uv, at one pinned version, against
  the checksum setup-uv holds for it; Apache Jena and lychee against checksums committed in
  their actions.
- No workflow needs a secret.
