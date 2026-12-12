#!/usr/bin/env python3
"""RLT-LAW-001B / B05 — read-only replay and independence audit of the upstream 365 golden vectors.

* Replays `lake exe trlaw_eval` and compares with tools/verify_golden.expected_vectors() WITHOUT
  calling verify_golden_vectors() (which rewrites the tracked docs/golden_vectors_report.json).
* Classifies every expected value by how it was produced on the Python side:
    literal      — a hard-coded string constant (no reference computation at all)
    inline_expr  — an arithmetic expression transcribed next to the literal (e.g. "(200*3)//2")
    py_function  — produced by a Python helper or loop
* Records shared-assumption evidence between the two implementations.
Usage: golden_audit.py <repo_root> <out_json>
"""
from __future__ import annotations
import ast, importlib.util, json, re, subprocess, sys
from collections import Counter
from pathlib import Path


def main():
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    src = (repo / "tools/verify_golden.py").read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("vg", repo / "tools/verify_golden.py")
    vg = importlib.util.module_from_spec(spec); spec.loader.exec_module(vg)
    exp = vg.expected_vectors()
    p = subprocess.run(["lake", "exe", "trlaw_eval"], cwd=repo, capture_output=True, text=True)
    lean = {i["id"]: i["output"] for i in json.loads(p.stdout)["vectors"]}
    mism = [k for k in exp if lean.get(k) != exp[k]]
    extra = sorted(set(lean) - set(exp))

    # --- provenance of expected values -------------------------------------------------
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "expected_vectors")
    prov = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    if isinstance(v, ast.Constant):
                        prov[k.value] = "literal"
                    elif isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "str" and v.args \
                            and isinstance(v.args[0], ast.Call) and isinstance(v.args[0].func, ast.Name) and v.args[0].func.id.startswith("py_"):
                        prov[k.value] = "py_function"
                    else:
                        prov[k.value] = "inline_expr"
    prov = {k: v for k, v in prov.items() if k in exp}   # drop helper dicts (e.g. sakli_vals)
    for k in exp:
        prov.setdefault(k, "py_function")       # loop-generated families
    fam = lambda k: re.sub(r"_?\d+$", "", k)
    by_family = {}
    for k, how in prov.items():
        by_family.setdefault(fam(k), Counter())[how] += 1

    eval_src = (repo / "TrLaw/Eval.lean").read_text(encoding="utf-8")
    age_body = eval_src[eval_src.index("def ageVectors"):eval_src.index("def ihbarVectors")]
    age_uses_library = bool(re.search(r"\b(m31AgeLaw|TCK5237|m62|indirim)\b", age_body))

    shared = [
        {"family": "age_00..age_25", "evidence": "TrLaw/Eval.lean ageVectors computes `if age < 12 … (36*1)/2 … (afterAge*5)/6` inline; "
         f"it references no TrLaw definition (library call found: {age_uses_library}). verify_golden.py repeats the same "
         "formula. The 26 vectors therefore compare two transcriptions of one formula and exercise no proved definition."},
        {"family": "hmkb_00..hmkb_29", "evidence": "verify_golden.py py_hmk copies the model's fixed day-of-year holiday set "
         "(1,113,121,139,196,242,302) and the `d % 7 in (0,6)` weekend rule, so it shares the calendar assumption shown wrong "
         "for 11 of 13 years by the independent calendar oracle."},
        {"family": "miras_00..miras_19", "evidence": "verify_golden.py hard-codes the reserved-share fractions (5/8,5/8,9/16,3/4), "
         "the same constants as TMK4721Miras.sakliPayOrani; agreement does not test their derivation (the independent oracle "
         "re-derives them from TMK m.499/m.506 and agrees)."},
        {"family": "m90grid_00..m90grid_15", "evidence": "Python re-encodes the decision table of m90OkumaDegerlendir as nested ifs; "
         "it is a transcription of the Lean case split, not an independent legal source."},
        {"family": "literal families (ot, m90, tb, hr, yg, …)", "evidence": "expected value is a literal string chosen by the "
         "authors; parity shows the Lean evaluator reproduces those literals, i.e. a regression snapshot, not a differential test."},
    ]
    res = {
        "schema": "rlt-law-001b/golden_audit/v1",
        "total_expected": len(exp), "lean_vectors": len(lean), "passed": len(exp) - len(mism),
        "mismatches": mism, "extra_ids": extra,
        "provenance_counts": dict(Counter(prov.values())),
        "provenance_by_family": {k: dict(v) for k, v in sorted(by_family.items())},
        "docstring_claims": re.findall(r"compares all (\d+) outputs", src),
        "shared_assumptions": shared,
    }
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"golden {res['passed']}/{res['total_expected']} | provenance {res['provenance_counts']} | docstring says {res['docstring_claims']}")
    return 0 if not mism and not extra else 1


if __name__ == "__main__":
    sys.exit(main())
