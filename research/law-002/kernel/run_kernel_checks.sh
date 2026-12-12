#!/usr/bin/env bash
# RLT-LAW-002 / 002E (from RLT-LAW-001B / B03) — kernel re-verification layers.
# Usage: research/law-002/kernel/run_kernel_checks.sh <tools_dir> <work_dir> <out_dir>
#   tools_dir must contain lean4checker/, lean4export/, nanoda_lib/ (pinned, see tools.lock)
#   and optionally nanoda_patched/ (exploratory; never gates).
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
T=$1; W=$2; O=$3
mkdir -p "$W/olean" "$O"
cd "$REPO"
L4C=$T/lean4checker/.lake/build/bin/lean4checker
L4E=$T/lean4export/.lake/build/bin/lean4export
NAN=$T/nanoda_lib/target/release/nanoda_bin
LP=$(lake env printenv LEAN_PATH)
K=research/law-002/kernel

cfg() { # $1=export file $2=out json
  cat > "$2" <<EOF
{"export_file_path": "$1", "use_stdin": false, "num_threads": 1, "stack_size_bytes": 268435456,
 "permitted_axioms": ["propext", "Classical.choice", "Quot.sound"],
 "unpermitted_axiom_hard_error": true, "nat_extension": true, "string_extension": true,
 "print_success_message": true}
EOF
}

echo "## layer 2a: lean4checker replay of each TrLaw module against its imports"
lake env "$L4C" -v TrLaw > "$W/l4c_imports.raw" 2>&1 && sort "$W/l4c_imports.raw" > "$O/lean4checker_imports.log" && echo "lean4checker_imports PASS $(grep -c replaying "$O/lean4checker_imports.log") modules" | tee "$O/layer2.txt"

echo "## layer 2b: lean4checker --fresh (all constants incl. Init replayed from empty env)"
for m in LawFreshRoot LawTamperCanary; do lake env lean "$K/$m.lean" -o "$W/olean/$m.olean"; done
LEAN_PATH=$LP:$W/olean "$L4C" --fresh -v LawFreshRoot > "$O/lean4checker_fresh.log" 2>&1 && echo "lean4checker_fresh PASS" | tee -a "$O/layer2.txt"

echo "## sensitivity canary (must be REJECTED)"
if LEAN_PATH=$LP:$W/olean "$L4C" LawTamperCanary > "$O/lean4checker_canary.log" 2>&1; then
  echo "lean4checker_canary FAIL(accepted forged decl)" | tee -a "$O/layer2.txt"; exit 1
else echo "lean4checker_canary PASS(rejected)" | tee -a "$O/layer2.txt"; fi

echo "## layer 3: lean4export + nanoda (separately implemented kernel, Rust)"
python3 - "$REPO/research/law-002/theorem_inventory.json" "$W/pub.txt" <<'PY'
import json,sys
i=json.load(open(sys.argv[1]))
open(sys.argv[2],'w').write("\n".join(t["name"] for t in i["theorems"] if t["class"]=="user" and not t["private"])+"\n")
PY
lake env "$L4E" TrLaw -- $(cat "$W/pub.txt") > "$W/closure.ndjson"
LEAN_PATH=$LP:$W/olean "$L4E" LawTamperCanary -- LawTamperCanary.forged_cbk_over_kanun > "$W/canary.ndjson"
printf "%s  closure.ndjson\n" "$(sha256sum < "$W/closure.ndjson" | cut -d' ' -f1)" | tee "$O/closure.sha256"
printf "checker\ttarget\tresult\tdetail\n" > "$O/nanoda_results.tsv"
run_nan() { # $1=bin $2=label $3=export $4=target
  cfg "$3" "$W/n.json"
  local out; out=$("$1" "$W/n.json" 2>&1 || true)
  if grep -q "with no typechecker errors" <<<"$out"; then
    printf "%s\t%s\tACCEPT\t%s\n" "$2" "$4" "$(grep -o 'Checked [0-9]* declarations' <<<"$out")" >> "$O/nanoda_results.tsv"
  else
    printf "%s\t%s\tREJECT\t%s\n" "$2" "$4" "$(grep -m1 -E 'panicked|Error' <<<"$out" | tr '\t' ' ' | sed -E 's/ \([0-9]+\)//' | cut -c1-160)" >> "$O/nanoda_results.tsv"
  fi
}
run_nan "$NAN" nanoda@pinned "$W/canary.ndjson" CANARY
run_nan "$NAN" nanoda@pinned "$W/closure.ndjson" FULL_CLOSURE
while read -r thm; do
  lake env "$L4E" TrLaw -- "$thm" > "$W/one.ndjson"
  run_nan "$NAN" nanoda@pinned "$W/one.ndjson" "$thm"
done < "$W/pub.txt"
if [ -x "$T/nanoda_patched/target/release/nanoda_bin" ]; then
  P=$T/nanoda_patched/target/release/nanoda_bin
  run_nan "$P" nanoda+string_mk_patch "$W/canary.ndjson" CANARY
  run_nan "$P" nanoda+string_mk_patch "$W/closure.ndjson" FULL_CLOSURE
fi
awk -F'\t' 'NR>1{c[$1" "$3]++} END{for(k in c) print k, c[k]}' "$O/nanoda_results.tsv" | sort
