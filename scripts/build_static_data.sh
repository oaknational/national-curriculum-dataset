#!/usr/bin/env bash
# Build the release files of the 2028 dataset from the ontology and the data, then check them:
# Turtle, N-Triples, TriG, N-Quads, compact JSON-LD and its context, the property graph as CSV with
# CSVW metadata, the SQL schemas, SQLite, the ontology, the SHACL shapes and the SHACL validation
# report. The merged Turtle file holds the ontology and every data file, the catalog and the files
# of withdrawn entities included. The build fails if the data does not conform to the shapes or
# the files disagree.
set -euo pipefail

USAGE="Usage: scripts/build_static_data.sh

Builds every release file in distributions/natcurric-2028/, then checks that the files agree.
It takes no options, and runs in the repository's root folder wherever it is started from."

if [[ $# -gt 0 ]]; then
    if [[ $# -eq 1 && ("$1" == "-h" || "$1" == "--help") ]]; then
        echo "$USAGE"
        exit 0
    fi
    echo "$USAGE" >&2
    exit 2
fi

require() {
    local tool="$1" advice="$2"
    if ! command -v "$tool" > /dev/null; then
        echo "Error: $tool not found; $advice" >&2
        exit 1
    fi
}
require uv "install it from https://docs.astral.sh/uv/"
require riot "install Apache Jena and put its bin folder on your PATH"

cd "$(dirname "$0")/.."

DATASET="natcurric-2028"
PREFIX="national-curriculum-2028"
OUT="distributions/$DATASET"
rm -rf "$OUT"
mkdir -p "$OUT"

# The ontology, then the data files in a fixed order; find, not a ** glob, so the script also
# runs on the bash 3.2 that macOS ships
SOURCES=("ontology/national-curriculum-ontology.ttl")
while IFS= read -r file; do SOURCES+=("$file"); done < <(
    find "data/$DATASET" -maxdepth 1 -name '*.ttl' | LC_ALL=C sort
    find "data/$DATASET/subjects" -name '*.ttl' | LC_ALL=C sort
)
echo "Building the release files of $DATASET from ${#SOURCES[@]} files"

riot --formatted=TTL "${SOURCES[@]}" > "$OUT/$PREFIX.ttl"
uv run --locked python scripts/generate_jsonld.py "$OUT/$PREFIX.ttl" "$OUT"
uv run --locked python scripts/generate_ntriples.py "$OUT/$PREFIX.ttl" "$OUT/$PREFIX.nt"
uv run --locked python scripts/generate_trig.py --data "data/$DATASET" --output "$OUT/$PREFIX.trig"
uv run --locked python scripts/generate_nquads.py "$OUT/$PREFIX.trig" "$OUT/$PREFIX.nq"
uv run --locked python scripts/generate_graph_csv.py "$OUT/$PREFIX.ttl" "$OUT"
for dialect in postgres sqlite; do
    uv run --locked python scripts/generate_sql_schema.py --dialect "$dialect" \
        -o "$OUT/national-curriculum-schema-$dialect.sql"
done
uv run --locked python scripts/load_rdf_to_sqlite.py --db "$OUT/$PREFIX.sqlite" \
    --schema "$OUT/national-curriculum-schema-sqlite.sql"
cp ontology/national-curriculum-ontology.ttl ontology/national-curriculum-constraints.ttl "$OUT/"
uv run --locked python scripts/validate_shacl.py --data "data/$DATASET" \
    --report "$OUT/$PREFIX-validation-report.nt"
uv run --locked python scripts/check_release_files.py --dir "$OUT"

du -h "$OUT"/*
echo "Done: the release files are in $OUT."
