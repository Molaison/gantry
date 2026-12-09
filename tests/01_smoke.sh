#!/bin/sh
# Run against the installed "gantry" command, not a source-tree import.
set -eu
work=$(mktemp -d "${TMPDIR:-/tmp}/gantry-smoke.XXXXXX")
trap 'rm -rf "$work"' EXIT
cd "$work"
printf '>demo\nA\n' > input.fasta
gantry prepare --input input.fasta --output workspace
method=$(gantry methods external)
test "$method" = external-pdb
printf '%s\n' "$method"
run() { gantry run "$method" --input workspace --output predictions "$@"; }
run --dry-run
status=$(gantry status predictions)
printf '%s\n' "$status"
printf '%s\n' "$status" | grep -q '"state": "planned"'
printf '%s\n' "$status" | grep -q '"attempt_count": 0'
catalog=$(gantry catalog predictions)
test "$catalog" = '[]'
printf '%s\n' "$catalog"

# Transport fixture only: check the adapter arguments and staged input.
mkdir "$work/bin"
export PATH="$work/bin:$PATH"
cat > "$work/bin/gantry-predict" <<'ADAPTER'
#!/bin/sh
set -eu
test "$#" -eq 6 && test "$1 $3 $5 $6" = '--input --out-dir --device cpu' || exit 2
test "$(cat "$2")" = "$(printf '>demo\nA')"
if test "$4" = attempts/1; then
    echo 'fixture: first attempt failed' >&2
    exit 7
fi
mkdir -p "$4/demo"
echo 'ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00  0.00           C' > "$4/demo/structure.pdb"
ADAPTER
chmod +x "$work/bin/gantry-predict"

if run; then exit 1; fi
status=$(gantry status predictions --tasks)
printf '%s\n' "$status" | grep -q '"state": "failed"'
printf '%s\n' "$status" | grep -q '"returncode": 7'
test "$(gantry catalog predictions)" = '[]'

run
status=$(gantry status predictions)
printf '%s\n' "$status"
printf '%s\n' "$status" | grep -q '"state": "succeeded"'
printf '%s\n' "$status" | grep -q '"attempt_count": 2'
test "$(cat predictions/attempts/1/adapter.log)" = 'fixture: first attempt failed'
gantry catalog predictions --format tsv > coordinates.tsv
test "$(cat coordinates.tsv)" = "$(printf 'task\tmethod\tpath\ndemo\texternal-pdb\tattempts/2/demo/structure.pdb')"
cat coordinates.tsv
echo 'Gantry CLI smoke passed.'
