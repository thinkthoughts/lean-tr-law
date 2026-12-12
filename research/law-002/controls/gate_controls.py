#!/usr/bin/env python3
"""RLT-LAW-002 / 002D — adversarial controls for the upstream `#print axioms` gate.

Every case is a `lake env lean TrLaw/Verify.lean` stdout derived from the REAL captured output
(raw/upstream_verify.out) by one documented mutation. Each case is fed, without running Lean, to:

  upstream_lean_audit  tools/lean_audit.py at the registered commit, unmodified; `subprocess.run`
                       is replaced only for the Verify.lean call (run_expensive_checks=False)
  upstream_count_pin   the pinned count in tests/test_lean_tr_law.py (verified_axiom_checks == 433)
  independent_gate     research/law-002/audit/axiom_gate.py against the environment-derived
                       inventory of PUBLIC written theorems (exhaustive identity reconciliation)
  patched_lean_audit   tools/lean_audit.py with contribution/axiom_report_gate.patch applied

A channel REJECTS a case when it reports any axiom/Verify violation (or, for the count pin, a
count mismatch). `reason_ok` records whether the rejection names the intended defect.
Usage: gate_controls.py <upstream_root> <patched_root> <inventory.json> <verify.out> <out_tsv> <out_json>
"""
from __future__ import annotations
import importlib.util, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "audit"))
from axiom_gate import gate  # noqa: E402

PIN = 433
LONG_SORRY = ("depends on axioms: [Classical.choice,\n propext,\n sorryAx]")


def load(root: Path, tag: str):
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(f"lean_audit_{tag}", root / "tools" / "lean_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.path.remove(str(root))
    return mod


def run_audit(mod, stdout: str, rc: int = 0):
    real = mod.subprocess.run

    def fake(args, **kw):
        if list(args)[-1] == "TrLaw/Verify.lean":
            return subprocess.CompletedProcess(args, rc, stdout, "" if rc == 0 else "error")
        return real(args, **kw)

    mod.subprocess.run = fake
    try:
        res = mod.audit_lean_files(run_expensive_checks=False)
    finally:
        mod.subprocess.run = real
    v = [x for x in res["violations"] if "xiom" in x or "Verify.lean" in x]
    return v, res["verified_axiom_checks"]


def cases(base: list[str]):
    n = [l.split("'")[1] for l in base]
    c = []
    def add(cid, kind, desc, lines, expect="REJECT", rc=0, reason=()):
        c.append(dict(id=cid, kind=kind, desc=desc, stdout="\n".join(lines) + ("\n" if lines else ""),
                      rc=rc, expect=expect, reason=reason))
    add("G00", "baseline", "real Verify.lean output, unmodified", base, "ACCEPT")
    k = next(i for i, l in enumerate(base) if l.endswith("[propext, Classical.choice, Quot.sound]"))
    w = list(base); w[k] = f"'{n[k]}' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]"
    add("G01", "benign_multiline", "a real 3-axiom report re-wrapped in Lean's multiline shape (same axioms)", w, "ACCEPT")
    d = list(base); d[1] = d[0]
    add("G02", "duplicate_identity", "report 0 duplicated over report 1 (count preserved)", d,
        reason=("duplicate", "no report", "duplicates", "incomplete_coverage"))
    m = list(base); del m[7]
    add("G03", "missing_declaration", "one report removed", m, reason=("no report", "incomplete_coverage"))
    u = list(base); u[2] = f"'TrLaw.Logic.not_a_checked_theorem' {u[2].split(chr(39) + ' ', 1)[1]}"
    add("G04", "unexpected_identity", "report renamed to an undeclared TrLaw name (count preserved)", u,
        reason=("not_a_checked_theorem", "unknown_names"))
    f = list(base); f[2] = "'Nat.add_comm' depends on axioms: [propext]"
    add("G05", "foreign_identity", "report replaced by a non-TrLaw constant (count preserved)", f,
        reason=("Nat.add_comm", "unknown_names"))
    s = list(base); s[0] = f"'{n[0]}' {LONG_SORRY}"
    add("G06", "multiline_forbidden", "wrapped list hiding sorryAx (exact Lean 4.21 wrapping shape)", s,
        reason=("sorryAx", "unexpected_axioms"))
    s1 = list(base); s1[0] = f"'{n[0]}' depends on axioms: [propext, sorryAx]"
    add("G07", "single_line_forbidden", "single-line sorryAx (positive control for upstream)", s1,
        reason=("sorryAx", "unexpected_axioms"))
    cu = list(base); cu[0] = f"'{n[0]}' depends on axioms: [TrLaw.Evil.ax, propext]"
    add("G08", "single_line_custom_axiom", "single-line custom axiom", cu, reason=("TrLaw.Evil.ax", "unexpected_axioms"))
    t = list(base); t[-1] = f"'{n[-1]}' depends on axioms: [propext, Quot.so"
    add("G09", "truncated_report", "last report cut mid-list", t, reason=("truncated", "parse_errors"))
    add("G10", "truncated_stream", "output cut after half the reports (rc 0)", base[: len(base) // 2],
        reason=("no report", "incomplete_coverage"))
    add("G11", "empty_output", "empty stdout (rc 0)", [], reason=("no report", "incomplete_coverage"))
    mf = list(base); mf[5] = f"'{n[5]}' does not depend on any axioms except sorryAx"
    add("G12", "malformed_axiom_free", "axiom-free report with trailing text", mf, reason=("axiom-free", "parse_errors"))
    mf2 = list(base); mf2[5] = f"{n[5]} does not depend on any axioms"
    add("G13", "malformed_unquoted", "axiom-free report without the quoted name", mf2,
        reason=("unrecognised", "parse_errors"))
    ex = list(base); ex.insert(10, "sorryAx")
    add("G14", "stray_line", "unrecognised stray line inside the report stream", ex, reason=("unrecognised", "parse_errors"))
    ea = list(base); ea[4] = f"'{n[4]}' depends on axioms: []"
    add("G15", "malformed_empty_list", "empty axiom list", ea, reason=("malformed", "parse_errors"))
    add("G16", "nonzero_exit", "real output but Lean exit status 1", base, rc=1, reason=("Verify.lean failed",))
    return c


def main() -> int:
    up_root, pa_root, inv_p, ver_p, out_tsv, out_json = map(Path, sys.argv[1:7])
    base = [l for l in ver_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    inv = json.loads(inv_p.read_text(encoding="utf-8"))
    pub_inv = {"theorems": [t for t in inv["theorems"] if not (t["class"] == "user" and t["private"])]}
    up, pa = load(up_root, "upstream"), load(pa_root, "patched")
    rows = []
    for c in cases(base):
        uv, ucount = run_audit(up, c["stdout"], c["rc"])
        pv, pcount = run_audit(pa, c["stdout"], c["rc"])
        ig, _ = gate(pub_inv, c["stdout"], "case", True)
        ig_reject = ig["status"] == "FAIL" or c["rc"] != 0
        ig_reasons = ig["failures"] + (["nonzero_exit"] if c["rc"] else [])
        verdicts = {
            "upstream_lean_audit": "REJECT" if uv else "ACCEPT",
            "upstream_count_pin": "REJECT" if ucount != PIN else "ACCEPT",
            "independent_gate": "REJECT" if ig_reject else "ACCEPT",
            "patched_lean_audit": "REJECT" if pv else "ACCEPT",
        }
        verdicts["upstream_combined"] = "REJECT" if "REJECT" in (verdicts["upstream_lean_audit"], verdicts["upstream_count_pin"]) else "ACCEPT"

        def reason_ok(texts):
            if c["expect"] == "ACCEPT":
                return ""
            return str(any(r in t for r in c["reason"] for t in texts)) if texts else "False"
        rows.append(dict(case=c["id"], kind=c["kind"], expected=c["expect"],
                         upstream_lean_audit=verdicts["upstream_lean_audit"], upstream_count=ucount,
                         upstream_count_pin=verdicts["upstream_count_pin"], upstream_combined=verdicts["upstream_combined"],
                         independent_gate=verdicts["independent_gate"], independent_reasons=",".join(ig_reasons),
                         independent_reason_ok=reason_ok(ig_reasons) if c["rc"] == 0 else "True",
                         patched_lean_audit=verdicts["patched_lean_audit"], patched_count=pcount,
                         patched_reason_ok=reason_ok(pv), patched_first_violation=(pv[0][:140] if pv else ""),
                         description=c["desc"]))
    cols = list(rows[0])
    out_tsv.write_text("\t".join(cols) + "\n" + "".join(
        "\t".join(str(r[k]).replace("\t", " ").replace("\n", " ") for k in cols) + "\n" for r in rows), encoding="utf-8")

    def score(ch):
        return sum(r[ch] == r["expected"] for r in rows)
    summary = {ch: f"{score(ch)}/{len(rows)}" for ch in
               ("upstream_lean_audit", "upstream_count_pin", "upstream_combined", "independent_gate", "patched_lean_audit")}
    summary["patched_reason_ok"] = f"{sum(r['patched_reason_ok'] == 'True' for r in rows)}/{sum(r['expected'] == 'REJECT' for r in rows)}"
    summary["independent_reason_ok"] = f"{sum(r['independent_reason_ok'] == 'True' for r in rows)}/{sum(r['expected'] == 'REJECT' for r in rows)}"
    out_json.write_text(json.dumps({"schema": "rlt-law-002/gate_controls/v1", "count_pin": PIN,
                                    "cases_correctly_classified": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print("correct classifications:", summary)
    return 0 if score("patched_lean_audit") == score("independent_gate") == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
