#!/usr/bin/env bash
# RLT-LAW-001B — full deterministic replay of the independent verification.
#
#   research/law-001/replay.sh [--check] [WORK_DIR]
#
# Regenerates every artifact under research/law-001/ from the pinned source commit and
# pinned external tools. With --check, finishes with `sha256sum -c SHA256SUMS` so that any
# non-deterministic or divergent output is reported.
# Requirements: git, elan (toolchain from lean-toolchain), cargo/rustc, Python >= 3.10
# (PYTHON env var; default python3). Network access to github.com is needed once to fetch tools.
set -euo pipefail
CHECK=0; if [ "${1:-}" = "--check" ]; then CHECK=1; shift; fi
WORK=${1:-/tmp/rlt-law-001b}
PY="${PYTHON:-python3} -B"
export PYTHONDONTWRITEBYTECODE=1
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PIN=f4612836a857dbeb182e958987fbe898bc8335a9
TOOLS=$WORK/tools
mkdir -p "$WORK" "$TOOLS" "$HERE/raw/kernel"
cd "$REPO"
export PATH=$HOME/.elan/bin:$PATH
step() { printf '\n=== %s\n' "$*"; }

step "S0 pinned commit, toolchain, Python"
git merge-base --is-ancestor $PIN HEAD
[ "$(cat lean-toolchain)" = "leanprover/lean4:v4.21.0" ]
lean --version | tee "$HERE/raw/versions.txt"
$PY --version | tee -a "$HERE/raw/versions.txt"
lake --version | tee -a "$HERE/raw/versions.txt"

step "S1 build library + evaluator; replay upstream Verify.lean"
lake build
lake build trlaw_eval
lake env lean TrLaw/Verify.lean > "$HERE/raw/upstream_verify.out"

step "B01 environment inventory"
LAW_INV_OUT="$HERE/raw/env_dump.jsonl" lake env lean "$HERE/audit/Inventory.lean"
$PY -I "$HERE/audit/inventory.py" --env "$HERE/raw/env_dump.jsonl" --catalog docs/theorem_catalog.json \
    --verify "$HERE/raw/upstream_verify.out" --repo . --out "$HERE/theorem_inventory.json"

step "B02 exhaustive axiom gate"
$PY -I "$HERE/audit/gen_all_axioms.py" "$HERE/theorem_inventory.json" "$HERE/audit/AllAxioms.lean"
lake env lean "$HERE/audit/AllAxioms.lean" > "$HERE/raw/all_axioms.out"
$PY -I "$HERE/audit/axiom_gate.py" --inventory "$HERE/theorem_inventory.json" \
    --upstream-verify "$HERE/raw/upstream_verify.out" --exhaustive "$HERE/raw/all_axioms.out" \
    --out "$HERE/axiom_inventory.json"

step "regression tests (stdlib unittest)"
(cd "$HERE" && $PY -m unittest discover -s tests -v) 2> "$WORK/unittest.log" || { cat "$WORK/unittest.log"; exit 1; }
tail -3 "$WORK/unittest.log"

step "B03 fetch + build pinned external tools"
fetch() { # dir url sha
  if [ ! -d "$TOOLS/$1/.git" ]; then
    git init -q "$TOOLS/$1"; git -C "$TOOLS/$1" fetch -q --depth 1 "$2" "$3"; git -C "$TOOLS/$1" checkout -q FETCH_HEAD
  fi
  [ "$(git -C "$TOOLS/$1" rev-parse HEAD)" = "$3" ]
}
fetch lean4checker https://github.com/leanprover/lean4checker ad292fe49208e0cbacf3c75533fdf81f42754f3f
fetch lean4export  https://github.com/leanprover/lean4export  c77b4f275cb7e7f43bf015f90ff56d721ac3ddd5
fetch nanoda_lib   https://github.com/ammkrn/nanoda_lib       7aa17cf6d5aca6a298db935f5a317076db2d1e25
(cd "$TOOLS/lean4checker" && lake build -q)
(cd "$TOOLS/lean4export" && lake build -q)
(cd "$TOOLS/nanoda_lib" && cargo build -q --release --locked)
if [ ! -d "$TOOLS/nanoda_patched" ]; then
  cp -r "$TOOLS/nanoda_lib" "$TOOLS/nanoda_patched"
  git -C "$TOOLS/nanoda_patched" apply "$HERE/kernel/nanoda_string_mk.patch"
fi
(cd "$TOOLS/nanoda_patched" && cargo build -q --release --locked)

step "B03 kernel layers"
"$HERE/kernel/run_kernel_checks.sh" "$TOOLS" "$WORK/kernel" "$HERE/raw/kernel"

step "B04 negative / positive / adversarial controls"
$PY -I "$HERE/controls/run_controls.py" "$REPO" "$HERE/controls/generated" "$HERE/negative_control_results.tsv"

step "B05 golden-vector audit + independent oracle"
$PY -I "$HERE/differential/golden_audit.py" "$REPO" "$HERE/differential/golden_audit.json"
$PY -I "$HERE/differential/run_differential.py" "$REPO" "$HERE/differential/generated" \
    "$HERE/differential_results.json" "$HERE/differential/golden_audit.json"

step "B06 source anchors"
$PY -I "$HERE/correspondence/anchors.py" "$REPO" "$HERE/source_correspondence.tsv"

step "B08 original tracked-source preservation"
$PY -I "$HERE/audit/preservation.py" "$REPO" $PIN "$HERE/raw/preservation.json"

if [ $CHECK = 1 ]; then
  step "determinism check against SHA256SUMS"
  (cd "$HERE" && sha256sum -c --quiet SHA256SUMS) && echo "SHA256SUMS: all artifacts reproduced bit-for-bit"
fi
echo "replay complete"
