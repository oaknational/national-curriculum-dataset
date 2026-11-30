# Scripts

These scripts build the release files of the dataset from its Turtle files, check them, and
load the data into a database. Each release's files on GitHub were built with them, so you
can rebuild any release file yourself, check it against the release's checksums, or adapt a
script for a format of your own.

## Before you start

You need:

| Tool | Version | Needed for |
|---|---|---|
| [git](https://git-scm.com/) | 2.40 or later | A copy of this repository, at the release you want (for example `git checkout natcurric-2028/v0.1.0`) |
| [uv](https://docs.astral.sh/uv/) | 0.13 or later | Every script: it installs Python 3.12 and the scripts' dependencies, locked in `uv.lock` |
| [PostgreSQL](https://www.postgresql.org/) | 18 or later | Only loading the data into PostgreSQL |
| Java and [Apache Jena](https://jena.apache.org/download/) | Java 21; Jena 6.1.0 | Only rebuilding the release files |

Loading the data into SQLite needs no other tool: the SQLite database engine is part of
Python, which uv installs.

From the repository's root folder, install the dependencies once:

```bash
uv sync --locked
```

Run every command below from the root folder. To see every option of a script you run, add
`--help`, for example `uv run python scripts/load_rdf_to_sqlite.py --help`.

## Load the data into SQLite

```bash
uv run python scripts/generate_sql_schema.py --dialect sqlite -o schema-sqlite.sql
uv run python scripts/load_rdf_to_sqlite.py --schema schema-sqlite.sql --db national-curriculum-2028.sqlite
```

The first command writes the SQLite schema from the ontology; you can use the release's
`national-curriculum-schema-sqlite.sql` instead. The second reads the ontology and every data
file in `data/natcurric-2028/`, creates the database and loads the data. To load a release's
data instead, add `--data national-curriculum-2028.ttl`, the release's Turtle file. A SQLite
database or an empty file already at that path is replaced. Any other file there is left as it
is, and the loader stops with an error, so a mistyped path cannot overwrite it. Each release
also has the finished database, `national-curriculum-2028.sqlite`.

## Load the data into PostgreSQL

You need a PostgreSQL server and a database to load into. Each run drops and recreates the
curriculum's tables, those the schema creates, with anything that depends on them; other tables
are left alone. A database of its own is still the safest place for the data.

```bash
uv run python scripts/generate_sql_schema.py --dialect postgres -o schema-postgres.sql
uv run python scripts/load_rdf_to_postgres.py --schema schema-postgres.sql \
    --dsn "postgresql://{user}@localhost:5432/curriculum"
```

`--dsn` names the database to load into, as a PostgreSQL connection string:
`postgresql://{user}@{host}:{port}/{database}`, with your PostgreSQL user name in place of
`{user}`. Anything it leaves out comes from the standard PostgreSQL environment variables
(`PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`) and the password file, `.pgpass`.
Without `--dsn`, these give every setting. Keep the password in `PGPASSWORD` or `.pgpass` rather
than in the connection string: other users of the computer can see the arguments a command was
run with, and your shell keeps them in its history.

The scripts do not read a `.env` file: set the variables in your shell before you run the
loader, for example:

```bash
export PGHOST=localhost PGPORT=5432 PGDATABASE=curriculum PGUSER={user}
uv run python scripts/load_rdf_to_postgres.py --schema schema-postgres.sql
```

## Rebuild every release file

You also need Java 21 and [Apache Jena](https://jena.apache.org/download/) 6.1.0, with its
`bin` folder on your `PATH` (the script uses Jena's `riot`).

```bash
./scripts/build_static_data.sh
```

The files are written to `distributions/natcurric-2028/`. They are built the same way every
time, so each one has the checksum given in the release's `checksums-sha256.txt`. The build
ends by checking that the files agree with each other (see below), and stops if they do not.

## Check a release

To check a release you have downloaded, first check that every file arrived complete and
unchanged. Each release has `checksums-sha256.txt`, which gives each file's SHA-256 checksum, a
code worked out from the file's contents that changes if any byte changes. In the folder you
downloaded the files to, run:

```bash
sha256sum -c --ignore-missing checksums-sha256.txt
```

It prints `OK` for each file whose checksum matches, and `FAILED` for any that does not;
download a failed file again. `--ignore-missing` skips the files you did not download.

Then run the checks below. Each check prints a line for each thing it checks, and exits with an
error if any fails.

| Command | What it checks |
|---|---|
| `uv run python scripts/check_release_files.py --dir distributions/natcurric-2028` | The release files agree: the same triples in Turtle, N-Triples, TriG and JSON-LD, and the same statements in the same graphs in N-Quads as in TriG; one row for each entity in the SQLite tables and the property graph; the CSV on the Web metadata names every column; no SHACL violation |
| `uv run python scripts/check_release_version.py --version 1.0.0` | Every file at a release tag gives the version it should: the ontology, the shapes, the catalog and the README's release badge give the release's; each data file gives its component's current version, as the catalog lists it |
| `uv run python scripts/user_guide_queries.py --data national-curriculum-2028.ttl` | Every query of the user guide returns what the guide says, on a Turtle file of the data |
| `uv run python scripts/check_downloaded_release.py --dir {folder} --postgres {connection}` | A release you have downloaded works: the user guide's queries on its Turtle file, its SQLite database, and loading the data into SQLite and PostgreSQL with its schemas. Give `--postgres` an empty database set aside for the check: the load drops and recreates the curriculum's tables, and any other table in the database's `public` schema makes the check fail. As for the loader, keep the password in `PGPASSWORD` or `.pgpass` rather than in the connection string; if the string holds one, the check warns, and passes the password to the loader in `PGPASSWORD`. Leave out `--postgres` to skip PostgreSQL |
| `uv run python scripts/check_change_log.py --old {earlier}/national-curriculum-2028.trig --new {later}/national-curriculum-2028.trig --change-log {later}/change-log.json` | A release's change log lists exactly the entities whose triples differ from the release before, each in the right list and with the properties that changed. It compares the TriG files of the two releases on its own, without the code that wrote the change log |

## Check the data with the SHACL shapes

```bash
uv run python scripts/validate_shacl.py --data data/natcurric-2028 --report report.nt
```

See [Validation](../docs/user-guide/validation.md) for what the shapes check.

## Test the scripts

The tests, in `tests/`, check that every script you run shows its options with `--help`, that
the schema script writes the SQL schemas, and that the data loads into SQLite, with a second
load replacing the first. They need nothing beyond the dependencies installed above. From the
root folder:

```bash
uv run pytest
```

The same tests run on every pull request and every push to `main`.

## The scripts

| Script | What it does |
|---|---|
| `build_static_data.sh` | Builds every release file, and the SHACL validation report |
| `generate_ntriples.py` | The data as sorted N-Triples |
| `generate_trig.py` | The data as TriG, one named graph per dataset component |
| `generate_nquads.py` | The TriG file as sorted N-Quads, one statement and its graph per line |
| `generate_jsonld.py` | The data as compact JSON-LD, with its context |
| `generate_graph_csv.py` | The property graph files: nodes and relationships as CSV, with CSV on the Web metadata |
| `generate_sql_schema.py` | The SQL schema, for PostgreSQL or SQLite, from the ontology |
| `load_rdf_to_sqlite.py` | Loads the data into a SQLite database |
| `load_rdf_to_postgres.py` | Loads the data into a PostgreSQL database |
| `rdf_loader.py` | Shared by the two loaders |
| `validate_shacl.py` | Checks the data with the SHACL shapes, and writes the validation report |
| `generate_distribution_summary.py` | Writes the checksums and the build information of the release files, with the version of every tool the build used |
| `check_release_files.py` | Checks that the release files agree with each other |
| `check_release_version.py` | Checks that every file at a release tag gives the version it should: the release's, or for a data file its component's |
| `user_guide_queries.py` | Runs every query of the user guide on a Turtle file of the data |
| `check_downloaded_release.py` | Uses a downloaded release as a data user would, and checks it |
| `check_change_log.py` | Checks a release's change log against the data of that release and the one before |
| `dataset_helpers.py` | What the other scripts share: the ontology's namespace, read from the ontology file, the names of the release files, which data files are current, canonical N-Triples, the table name of each class, the type of a JSON value, and a read-only connection to a SQLite database |
