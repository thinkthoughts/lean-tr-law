#!/usr/bin/env bash
# RLT-LAW-002 — full deterministic replay of the upstream-evolution reassessment.
#
#   research/law-002/replay.sh [--check] [WORK_DIR]
#
# Regenerates every artifact listed in research/law-002/SHA256SUMS from the registered source
# commit, the pinned external tools and (read-only, by commit) the RLT-LAW-001B tools. With
# --check, finishes with `sha256sum -c SHA256SUMS`.
# Requirements: git, elan (toolchain from lean-toolchain), cargo/rustc, poppler-utils (pdftotext),
# curl, Python 3.10.12 with pytest 8.3.4 (PYTHON env var; default python3).
# Network: github.com (pinned tools; origin/rlt-law-001 and the upstream ref if absent locally),
# treaties.un.org / documents.un.org / echr.coe.int (six source PDFs, SHA-256 checked).
set -euo pipefail
CHECK=0; if [ "${1:-}" = "--check" ]; then CHECK=1; shift; fi
WORK=${1:-/tmp/rlt-law-002}
PYBIN="${PYTHON:-python3}"
PY="$PYBIN -B"
export PYTHONDONTWRITEBYTECODE=1 LC_ALL=C.UTF-8
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PIN=5b76ad730745121fca4562f63d661b8e0169c7e9     # registered source (starting HEAD of rlt-law-002)
PRIOR=f4612836a857dbeb182e958987fbe898bc8335a9   # RLT-LAW-001 source
R001=fe056b62d6c1f99886f844a6fc78d25df3aa963e    # RLT-LAW-001B research commit (tools reused read-only)
LATER=8e1c4e2361b85a8fb7eba60155f03964e198734a   # upstream main observed after registration (drift only)
TOOLS=$WORK/tools
mkdir -p "$WORK" "$TOOLS" "$HERE/raw/kernel" "$HERE/raw/law001_replay" "$HERE/corpus"
cd "$REPO"
export PATH=$HOME/.elan/bin:$PATH
step() { printf '\n=== %s\n' "$*"; }
have() { git cat-file -e "$1^{commit}" 2>/dev/null; }

step "S0 registered commit, toolchain, Python"
git merge-base --is-ancestor $PIN HEAD
have $R001 || git fetch -q origin rlt-law-001
have $LATER || git fetch -q https://github.com/pCwOrM/lean-tr-law $LATER
[ "$(cat lean-toolchain)" = "leanprover/lean4:v4.21.0" ]
{ lean --version; $PYBIN --version; lake --version; pdftotext -v 2>&1 | head -1; } | tee "$HERE/raw/versions.txt"

step "002A source registration"
$PY -I "$HERE/audit/source_registration.py" . $PIN $PRIOR "$HERE/raw/source_registration.json" $LATER

step "S1 build library + evaluator; replay upstream Verify.lean"
lake build
lake build trlaw_eval
lake env lean TrLaw/Verify.lean > "$HERE/raw/upstream_verify.out"

step "002C environment inventory (Inventory.lean/inventory.py unchanged from RLT-LAW-001B)"
LAW_INV_OUT="$HERE/raw/env_dump.jsonl" lake env lean "$HERE/audit/Inventory.lean"
$PY -I "$HERE/audit/inventory.py" --env "$HERE/raw/env_dump.jsonl" --catalog docs/theorem_catalog.json \
    --verify "$HERE/raw/upstream_verify.out" --repo . --out "$HERE/theorem_inventory.json"

step "002C exhaustive axiom gate (written theorems, public + private)"
$PY -I "$HERE/audit/gen_all_axioms.py" "$HERE/theorem_inventory.json" "$HERE/audit/AllAxioms.lean"
lake env lean "$HERE/audit/AllAxioms.lean" > "$HERE/raw/all_axioms.out"
$PY -I "$HERE/audit/axiom_gate.py" --inventory "$HERE/theorem_inventory.json" \
    --upstream-verify "$HERE/raw/upstream_verify.out" --exhaustive "$HERE/raw/all_axioms.out" \
    --out "$HERE/axiom_inventory.json"

step "regression tests (stdlib unittest)"
(cd "$HERE" && $PY -m unittest discover -s tests -v) 2> "$WORK/unittest.log" || { cat "$WORK/unittest.log"; exit 1; }
tail -3 "$WORK/unittest.log"

step "002C corpus tables (TreatyAudit, ResmiGazeteAudit) + independent PDF grounding"
LAW_CORPUS_OUT="$HERE/raw/corpus.jsonl" lake env lean "$HERE/corpus/CorpusDump.lean"
$PY -I "$HERE/corpus/corpus_check.py" "$HERE/raw/corpus.jsonl" . "$HERE/corpus/corpus_check.json"
mkdir -p "$WORK/pdfs"
$PY -I - "$REPO/data/treaty_corpus_audit.json" "$WORK/pdfs" <<'PY'
import json, subprocess, sys, hashlib, os
for s in json.load(open(sys.argv[1]))["sources"]:
    p = os.path.join(sys.argv[2], s["id"] + ".pdf")
    if not (os.path.exists(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() == s["sha256"]):
        subprocess.run(["curl", "-sSL", "--max-time", "180", "-o", p, s["url"]], check=True)
PY
$PY -I "$HERE/corpus/pdf_grounding.py" "$HERE/raw/corpus.jsonl" . "$WORK/pdfs" "$HERE/corpus/pdf_grounding.json"

step "002C Official Gazette table: pinned HF revision, upstream builder reproduction, independent re-derivation"
HFREV=03b69066e0bb0d651a336ed24620bdbe43ed866d   # morfagen/ResmiGazete_Jsonl revision live when $PIN was committed
mkdir -p "$WORK/rg"
for y in 2022 2023 2024 2025 2026; do
  [ -s "$WORK/rg/$y.jsonl" ] || curl -sSL --max-time 900 -o "$WORK/rg/$y.jsonl" \
    "https://huggingface.co/datasets/morfagen/ResmiGazete_Jsonl/resolve/$HFREV/data/$y.jsonl"
done
rm -rf "$WORK/rgb"; mkdir -p "$WORK/rgb"; git archive $PIN | tar -x -C "$WORK/rgb"
mkdir -p "$WORK/rgb/.cache_pdfs/rg_jsonl"; cp "$WORK"/rg/*.jsonl "$WORK/rgb/.cache_pdfs/rg_jsonl/"
(cd "$WORK/rgb" && $PY tools/build_rg_corpus_audit.py > /dev/null)
{ echo "# upstream tools/build_rg_corpus_audit.py at $PIN, run on morfagen/ResmiGazete_Jsonl@$HFREV"
  for f in data/rg_corpus_audit.json docs/rg_corpus_audit.json TrLaw/Corpus/ResmiGazeteAudit.lean; do
    cmp -s "$WORK/rgb/$f" "$f" && echo "IDENTICAL $f" || echo "DIFFERS $f"; done; } > "$HERE/raw/rg_builder_reproduction.txt"
cat "$HERE/raw/rg_builder_reproduction.txt"
$PY -I "$HERE/corpus/rg_rederive.py" "$WORK/rg" "$HERE/raw/corpus.jsonl" . $HFREV "$HERE/corpus/rg_rederive.json"

step "002D Lean controls: 27 upstream NCs + 27 adversarial (18 replayed from RLT-LAW-001B, 9 new)"
$PY -I "$HERE/controls/run_controls.py" "$REPO" "$HERE/controls/generated" "$HERE/negative_control_results.tsv"

step "002D axiom-gate controls (17 report mutations x 4 channels)"
rm -rf "$WORK/gate"; mkdir -p "$WORK/gate/upstream" "$WORK/gate/patched"
git archive $PIN | tar -x -C "$WORK/gate/upstream"
git archive $PIN | tar -x -C "$WORK/gate/patched"
(cd "$WORK/gate/patched" && git apply "$HERE/contribution/axiom_report_gate.patch")
$PY -I "$HERE/controls/gate_controls.py" "$WORK/gate/upstream" "$WORK/gate/patched" "$HERE/theorem_inventory.json" \
    "$HERE/raw/upstream_verify.out" "$HERE/axiom_gate_control_results.tsv" "$HERE/controls/gate_controls.json"

step "002D end-to-end: real wrapped report hiding sorryAx"
"$HERE/controls/e2e_wrapped_sorry.sh" "$REPO" $PIN "$WORK/e2e" "$HERE/raw/e2e_wrapped_sorry.txt" "$PYBIN"

step "002F contribution: regression tests before/after the patch"
rm -rf "$WORK/contrib"; mkdir -p "$WORK/contrib"
git archive $PIN | tar -x -C "$WORK/contrib"
cp -r .lake "$WORK/contrib/"
{
  echo "# axiom_report_gate.patch on $PIN"
  cd "$WORK/contrib"
  git apply --include='tests/*' "$HERE/contribution/axiom_report_gate.patch"
  echo "## BEFORE: upstream tools/lean_audit.py + new tests/test_axiom_report_gate.py"
  $PY -m pytest -p no:cacheprovider -q -rf tests/test_axiom_report_gate.py 2>&1 | grep -E "^FAILED|passed|failed" | sed -E 's/ - .*//; s/ in [0-9.]+s//' || true
  git apply --exclude='tests/*' "$HERE/contribution/axiom_report_gate.patch"
  echo "## AFTER: patched tools/lean_audit.py; new tests + upstream tests/test_lean_tr_law.py (real Lean output)"
  $PY -m pytest -p no:cacheprovider -q tests/test_axiom_report_gate.py tests/test_lean_tr_law.py 2>&1 | tail -1 | sed -E 's/ in [0-9.]+s//'
  echo "## later upstream $LATER: patch applies cleanly"
  rm -rf "$WORK/later"; mkdir -p "$WORK/later"; git -C "$REPO" archive $LATER | tar -x -C "$WORK/later"
  (cd "$WORK/later" && git apply --check "$HERE/contribution/axiom_report_gate.patch" && echo "git apply --check: OK" \
     && git apply "$HERE/contribution/axiom_report_gate.patch" \
     && $PY -m pytest -p no:cacheprovider -q tests/test_axiom_report_gate.py 2>&1 | tail -1 | sed -E 's/ in [0-9.]+s//')
} > "$HERE/contribution/before_after.txt"
cd "$REPO"; cat "$HERE/contribution/before_after.txt"

step "002E fetch + build pinned external tools"
fetch() { # dir url sha
  if [ ! -d "$TOOLS/$1/.git" ]; then
    git init -q "$TOOLS/$1"; git -C "$TOOLS/$1" fetch -q --depth 1 "$2" "$3"; git -C "$TOOLS/$1" checkout -q FETCH_HEAD
  fi
  [ "$(git -C "$TOOLS/$1" rev-parse HEAD)" = "$3" ]
}
fetch lean4checker https://github.com/leanprover/lean4checker ad292fe49208e0cbacf3c75533fdf81f42754f3f
fetch lean4export  https://github.com/leanprover/lean4export  c77b4f275cb7e7f43bf015f90ff56d721ac3ddd5
fetch nanoda_lib   https://github.com/ammkrn/nanoda_lib       7aa17cf6d5aca6a298db935f5a317076db2d1e25
[ "$(git ls-remote https://github.com/ammkrn/nanoda_lib HEAD | cut -f1)" = 7aa17cf6d5aca6a298db935f5a317076db2d1e25 ] \
  && echo "nanoda_lib HEAD unchanged since RLT-LAW-001B" || echo "NOTE: nanoda_lib HEAD has moved; re-investigate"
(cd "$TOOLS/lean4checker" && lake build -q)
(cd "$TOOLS/lean4export" && lake build -q)
(cd "$TOOLS/nanoda_lib" && cargo build -q --release --locked)
if [ ! -d "$TOOLS/nanoda_patched" ]; then
  cp -r "$TOOLS/nanoda_lib" "$TOOLS/nanoda_patched"
  git -C "$TOOLS/nanoda_patched" apply "$HERE/kernel/nanoda_string_mk.patch"
fi
(cd "$TOOLS/nanoda_patched" && cargo build -q --release --locked)

step "002E kernel layers"
"$HERE/kernel/run_kernel_checks.sh" "$TOOLS" "$WORK/kernel" "$HERE/raw/kernel"

step "002B replay of RLT-LAW-001B differential oracle and anchor audit (tools read from $R001, unchanged)"
L1="$WORK/law001"; rm -rf "$L1"; mkdir -p "$L1"
git archive $R001 research/law-001/differential research/law-001/correspondence | tar -x -C "$L1"
$PY -I "$L1/research/law-001/differential/golden_audit.py" "$REPO" "$HERE/raw/law001_replay/golden_audit.json"
$PY -I "$L1/research/law-001/differential/run_differential.py" "$REPO" "$WORK/diffgen" \
    "$HERE/raw/law001_replay/differential_results.json" "$HERE/raw/law001_replay/golden_audit.json"
$PY -I "$L1/research/law-001/correspondence/anchors.py" "$REPO" "$HERE/raw/law001_replay/source_correspondence.tsv"
$PY -I "$HERE/audit/compare_001.py" "$REPO" $R001 "$HERE" "$HERE/raw/law001_replay/comparison.json"

step "002G original tracked-source preservation"
$PY -I "$HERE/audit/preservation.py" "$REPO" $PIN "$HERE/raw/preservation.json"

if [ $CHECK = 1 ]; then
  step "determinism check against SHA256SUMS"
  (cd "$HERE" && sha256sum -c --quiet SHA256SUMS) && echo "SHA256SUMS: all artifacts reproduced bit-for-bit"
fi
echo "replay complete"
