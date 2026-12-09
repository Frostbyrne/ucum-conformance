#!/usr/bin/env bash
# Run every runner of one toolchain over its corpora (GitHub Actions; see .github/workflows/run.yml).
#   ci/run.sh <java|node|dotnet|python|rust|go>
# Writes out/<impl>/<corpus>.jsonl and out/versions-<toolchain>.txt (resolved dependency versions).
set -euo pipefail
TC="$1"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
C="$ROOT/corpus"
O="$ROOT/out"
mkdir -p "$O"
V="$O/versions-$TC.txt"
: > "$V"

# corpora per runner kind
LIB="functional clinical canonical"     # UCUM libraries
FP="clinical fhirpath"                  # FHIRPath engines (convert -> toQuantity(unit), commensurable -> convertsToQuantity(unit))

run() {  # run <impl> "<corpora>" <command...>   (command gets IN OUT appended)
  local impl="$1" corpora="$2"; shift 2
  mkdir -p "$O/$impl"
  for c in $corpora; do
    echo "== $impl / $c"
    "$@" "$C/$c.jsonl" "$O/$impl/$c.jsonl"
    test "$(wc -l < "$O/$impl/$c.jsonl")" -eq "$(wc -l < "$C/$c.jsonl")" || { echo "line count mismatch $impl/$c"; exit 1; }
  done
}

case "$TC" in
java)
  java -version 2>&1 | tee -a "$V"
  (cd "$ROOT/runners/ucum-java" && sh fetch.sh) | tee -a "$V"
  run ucum-java "$LIB" java -Ducum.version=1.0.12 -cp "$ROOT/runners/ucum-java/ucum-1.0.12.jar" "$ROOT/runners/ucum-java/Run.java"
  for p in hapi hl7core; do
    (cd "$ROOT/runners/$p" && mvn -B -q compile dependency:build-classpath -Dmdep.outputFile=target/cp.txt \
      && mvn -B -q dependency:list -DoutputFile=target/deps.txt -DincludeScope=runtime && { echo "## $p"; sort target/deps.txt; } >> "$V")
  done
  HCP="$ROOT/runners/hapi/target/classes:$(cat "$ROOT/runners/hapi/target/cp.txt")"
  CCP="$ROOT/runners/hl7core/target/classes:$(cat "$ROOT/runners/hl7core/target/cp.txt")"
  run hapi-ucumutil "canonical" java -cp "$HCP" RunHapi ucumutil
  run hapi-fhirpath-r4 "$FP" java -cp "$HCP" RunHapi fhirpath-r4
  run hl7core-fhirpath-r5 "$FP" java -cp "$CCP" RunCore
  ;;
node)
  node --version | tee -a "$V"
  for r in ucum-lhc fhirpath-js medplum; do
    (cd "$ROOT/runners/$r" && npm ci --no-audit --no-fund --ignore-scripts >/dev/null && { echo "## $r"; npm ls --all; } >> "$V")
  done
  run ucum-lhc "$LIB" node "$ROOT/runners/ucum-lhc/run.js"
  run fhirpath-js "$FP" node "$ROOT/runners/fhirpath-js/run.js"
  run medplum "$FP" node "$ROOT/runners/medplum/run.js"
  ;;
dotnet)
  dotnet --info | head -20 | tee -a "$V"
  for r in fhir-metrics firely-fhirpath; do
    dotnet build -c Release -o "$ROOT/build/$r" "$ROOT/runners/$r" >/dev/null
    { echo "## $r"; dotnet list "$ROOT/runners/$r" package --include-transitive; } >> "$V"
  done
  run fhir-metrics "$LIB compare" dotnet "$ROOT/build/fhir-metrics/fhir-metrics-runner.dll"
  run firely-fhirpath "$FP" dotnet "$ROOT/build/firely-fhirpath/firely-fhirpath-runner.dll"
  ;;
python)
  python -m venv "$ROOT/build/venv"
  P="$ROOT/build/venv/bin/python"
  "$P" -m pip install -q -c "$ROOT/runners/python-constraints.txt" -r "$ROOT/runners/ucumvert/requirements.txt" -r "$ROOT/runners/fhirpathpy/requirements.txt"
  { "$P" --version; "$P" -m pip freeze; } >> "$V"
  run ucumvert "$LIB" "$P" -I "$ROOT/runners/ucumvert/run.py"
  run fhirpathpy "$FP" "$P" -I "$ROOT/runners/fhirpathpy/run.py"
  ;;
rust)
  { rustc --version; cargo --version; } | tee -a "$V"
  (cd "$ROOT/runners/rust" && cargo build --release --locked -q && cargo tree --depth 1 >> "$V")
  B="$ROOT/runners/rust/target/release"
  run octofhir-ucum "$LIB" "$B/run-octofhir"
  run ucum-units "$LIB" "$B/run-ucum-units"
  ;;
go)
  go version | tee -a "$V"
  (cd "$ROOT/runners/go" && go build -o "$ROOT/build/gorunners" . && go list -m all >> "$V")
  for i in gofhir mu iimos; do run "$i" "$LIB" "$ROOT/build/gorunners" "$i"; done
  ;;
*) echo "unknown toolchain $TC"; exit 2 ;;
esac
echo "done: $TC"
