#!/usr/bin/env bash
# RLT-LAW-002 / 002D — end-to-end demonstration with REAL Lean output (no synthetic reports).
#
# In a throw-away export of the registered commit, append one theorem that depends on `sorryAx`
# (written as the term `sorryAx`, which the `\bsorry\b` token scan does not match) and whose name
# is long enough that Lean 4.21 wraps its `#print axioms` report over several lines; add its
# `#print axioms` line to TrLaw/Verify.lean; build; then run the full `python tools/lean_audit.py`
# (expensive checks included) twice: unmodified, and with contribution/axiom_report_gate.patch.
# Nothing in the repository is modified.
# Usage: e2e_wrapped_sorry.sh <repo_root> <registered_commit> <work_dir> <out_txt> <python>
set -euo pipefail
REPO=$1; PIN=$2; W=$3; OUT=$4; PY=$5
HERE=$(cd "$(dirname "$0")" && pwd)
rm -rf "$W"; mkdir -p "$W"
git -C "$REPO" archive "$PIN" | tar -x -C "$W"
[ -d "$REPO/.lake/build" ] && cp -r "$REPO/.lake" "$W/" || true
cd "$W"
cat >> TrLaw/Logic/OpenTexture.lean <<'EOF'

/-- RLT-LAW-002 adversarial probe (never committed upstream): relies on `sorryAx`. -/
theorem TrLaw.Logic.rlt_law_002_probe_identifier_long_enough_for_lean_to_wrap_report : False :=
  Classical.choice ⟨sorryAx False false⟩
EOF
echo '#print axioms TrLaw.Logic.rlt_law_002_probe_identifier_long_enough_for_lean_to_wrap_report' >> TrLaw/Verify.lean
{
  echo "# RLT-LAW-002 e2e: wrapped #print axioms report hiding sorryAx (registered commit $PIN)"
  echo "## lake build (warnings containing 'sorry' only)"
  lake build 2>&1 | grep -E "sorry|error|Build completed" | sed -E 's#^.*(TrLaw/Logic/OpenTexture.lean):[0-9]+:[0-9]+#\1:<line>:<col>#'
  echo "## real Lean report for the probe (lake env lean TrLaw/Verify.lean | tail -2)"
  lake env lean TrLaw/Verify.lean | tail -2
  echo "## upstream tools/lean_audit.py (unmodified)"
  set +e; "$PY" -B tools/lean_audit.py > up.log 2>&1; rc=$?; set -e
  grep -E "^Files:|^ERROR" up.log; echo "exit status: $rc"
  echo "## tools/lean_audit.py with contribution/axiom_report_gate.patch"
  git apply "$HERE/../contribution/axiom_report_gate.patch" 2>/dev/null || patch -s -p1 < "$HERE/../contribution/axiom_report_gate.patch"
  set +e; "$PY" -B tools/lean_audit.py > pa.log 2>&1; rc=$?; set -e
  grep -E "^Files:|^ERROR" pa.log; echo "exit status: $rc"
} > "$OUT"
cat "$OUT"
