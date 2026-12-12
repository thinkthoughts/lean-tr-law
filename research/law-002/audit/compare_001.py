#!/usr/bin/env python3
"""RLT-LAW-002 / 002B — mechanical comparison of RLT-LAW-001B evidence with the replay on the
registered source. RLT-LAW-001B artifacts are read from git objects at <r001> (never modified).
Usage: compare_001.py <repo> <r001_commit> <law002_dir> <out_json>
"""
from __future__ import annotations
import csv, io, json, subprocess, sys
from pathlib import Path


def show(repo, rev, path):
    return subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True, check=True).stdout.decode()


def tsv(text):
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def main() -> int:
    repo, r001, here, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
    p1 = "research/law-001/"
    inv1 = json.loads(show(repo, r001, p1 + "theorem_inventory.json"))
    inv2 = json.loads((here / "theorem_inventory.json").read_text(encoding="utf-8"))
    A = {t["name"]: t for t in inv1["theorems"] if t["class"] == "user"}
    B = {t["name"]: t for t in inv2["theorems"] if t["class"] == "user"}
    stmt = {
        "law001_written": len(A), "law002_written": len(B),
        "unchanged_statements": sum(1 for n in A if n in B and A[n]["type"] == B[n]["type"]),
        "changed_statements": sorted(n for n in A if n in B and A[n]["type"] != B[n]["type"]),
        "removed": sorted(set(A) - set(B)),
        "added": len(set(B) - set(A)),
        "added_private": sorted(n for n in set(B) - set(A) if B[n]["private"]),
    }
    d1 = json.loads(show(repo, r001, p1 + "differential_results.json"))["domains"]
    d2 = json.loads((here / "raw/law001_replay/differential_results.json").read_text(encoding="utf-8"))["domains"]
    diff = {k: {"law001": d1[k]["classes"], "law002": d2.get(k, {}).get("classes"),
                "identical": d1[k]["classes"] == d2.get(k, {}).get("classes")} for k in d1}
    g1 = json.loads(show(repo, r001, p1 + "differential/golden_audit.json"))
    g2 = json.loads((here / "raw/law001_replay/golden_audit.json").read_text(encoding="utf-8"))
    golden = {k: {"law001": g1[k], "law002": g2[k]} for k in ("total_expected", "passed", "provenance_counts", "docstring_claims")}
    a1 = show(repo, r001, p1 + "source_correspondence.tsv")
    a2 = (here / "raw/law001_replay/source_correspondence.tsv").read_text(encoding="utf-8")
    n1 = {r["case"]: r["verdict"] for r in tsv(show(repo, r001, p1 + "negative_control_results.tsv"))}
    n2 = {r["case"]: r["verdict"] for r in tsv((here / "negative_control_results.tsv").read_text(encoding="utf-8"))}
    nc = {"changed_verdicts": {c: {"law001": n1[c], "law002": n2.get(c)} for c in sorted(n1) if n1[c] != n2.get(c)},
          "new_cases": sorted(set(n2) - set(n1))}
    ax1 = json.loads(show(repo, r001, p1 + "axiom_inventory.json"))["upstream_channel"]
    ax2 = json.loads((here / "axiom_inventory.json").read_text(encoding="utf-8"))["upstream_channel"]
    upstream_verify = {k: {"law001": ax1[k], "law002": ax2[k]} for k in ("report_lines", "unique_names", "duplicates", "missing_count")}
    res = {"schema": "rlt-law-002/compare_001/v1", "r001": r001, "statements": stmt, "differential": diff,
           "golden": golden, "anchors_table_identical": a1 == a2, "controls": nc, "upstream_verify": upstream_verify}
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"statements: {stmt['unchanged_statements']} unchanged, {len(stmt['changed_statements'])} changed, "
          f"{len(stmt['removed'])} removed, {stmt['added']} added | differential identical "
          f"{sum(v['identical'] for v in diff.values())}/{len(diff)} | anchors identical {a1 == a2} | "
          f"control verdict changes {list(nc['changed_verdicts'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
