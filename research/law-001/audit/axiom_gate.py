#!/usr/bin/env python3
"""RLT-LAW-001B / B02 — independent exhaustive axiom gate.

Two independent evidence channels are checked against the environment-derived
user-theorem inventory (theorem_inventory.json):

  A. Environment channel: axiom sets computed inside Lean by BOTH
     `Lean.collectAxioms` and an independently written worklist collector
     (Inventory.lean `indepAxioms`). They must agree for every theorem.
  B. Report channel: textual `#print axioms` output (upstream Verify.lean, and
     the generated exhaustive file AllAxioms.lean). Parsed by a strict,
     multiline-aware parser that rejects anything it cannot account for.

Gate rules (any violation => FAIL):
  * every user theorem has exactly one report in the exhaustive channel
  * no report is malformed, duplicated, or names an unknown declaration
  * every axiom set is a subset of {propext, Classical.choice, Quot.sound}
  * env-channel and report-channel axiom sets are identical per theorem
"""
from __future__ import annotations
import argparse, json, re, collections, sys
from pathlib import Path

ALLOWED = frozenset({"propext", "Classical.choice", "Quot.sound"})

# A report begins with an (optional) Lean message prefix, then a quoted name.
# Lean 4 quotes the name with ASCII apostrophes; names may contain «» and '.
_START = re.compile(r"^(?:[^\s:]+\.lean:\d+:\d+:\s*(?:info|warning):\s*)?'(?P<name>.+?)' (?P<rest>(?:depends on axioms:|does not depend on any axioms).*)$")
_NOAX = "does not depend on any axioms"
_AX = re.compile(r"^depends on axioms:\s*\[(?P<body>[^\[\]]*)\]\s*$", re.S)
_IDENT = re.compile(r"^[A-Za-z_À-ɏ«][\w.'«»À-ɏ]*$")


def parse_reports(text: str):
    """Return (reports, errors). Each report: {name, axioms (sorted list), line}.

    Multiline axiom lists (Lean wraps long lists across lines) are joined until the
    closing bracket. A report that starts but never closes is an error, as is any
    non-blank line that is neither a report start nor a continuation.
    """
    reports, errors = [], []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        if not raw.strip():
            i += 1
            continue
        m = _START.match(raw.rstrip())
        if not m:
            errors.append({"line": i + 1, "error": "unrecognised line", "text": raw[:200]})
            i += 1
            continue
        name, rest, start = m["name"], m["rest"], i + 1
        if rest.startswith(_NOAX):
            if rest.strip() != _NOAX:
                errors.append({"line": start, "error": "trailing text after axiom-free report", "text": raw[:200]})
            else:
                reports.append({"name": name, "axioms": [], "line": start})
            i += 1
            continue
        buf = rest
        while "]" not in buf and i + 1 < len(lines) and not _START.match(lines[i + 1].rstrip()):
            i += 1
            buf += " " + lines[i].strip()
        am = _AX.match(buf.strip())
        if not am:
            errors.append({"line": start, "error": "malformed or unterminated axiom list", "text": buf[:200]})
            i += 1
            continue
        items = [x.strip() for x in am["body"].split(",")]
        if any(not x for x in items) or any(not _IDENT.match(x) for x in items):
            errors.append({"line": start, "error": "malformed axiom identifier", "text": buf[:200]})
        elif len(set(items)) != len(items):
            errors.append({"line": start, "error": "duplicate axiom in list", "text": buf[:200]})
        else:
            reports.append({"name": name, "axioms": sorted(items), "line": start})
        i += 1
    return reports, errors


def gate(inventory: dict, report_text: str, label: str, require_exhaustive: bool):
    user = {t["name"]: t for t in inventory["theorems"] if t["class"] == "user"}
    known = {t["name"] for t in inventory["theorems"]}
    reports, errors = parse_reports(report_text)
    names = collections.Counter(r["name"] for r in reports)
    res = {
        "channel": label,
        "report_lines": len(reports),
        "unique_names": len(names),
        "parse_errors": errors,
        "duplicates": sorted(n for n, c in names.items() if c > 1),
        "unknown_names": sorted(n for n in names if n not in known),
        "missing_user_theorems": sorted(set(user) - set(names)) if require_exhaustive else None,
        "missing_count": len(set(user) - set(names)),
        "unexpected_axioms": [],
        "env_mismatch": [],
    }
    for r in reports:
        extra = set(r["axioms"]) - ALLOWED
        if extra:
            res["unexpected_axioms"].append({"name": r["name"], "extra": sorted(extra)})
        t = user.get(r["name"])
        if t is not None and sorted(t["axioms"]) != r["axioms"]:
            res["env_mismatch"].append({"name": r["name"], "report": r["axioms"], "env": t["axioms"]})
    fails = []
    if errors: fails.append("parse_errors")
    if res["duplicates"]: fails.append("duplicates")
    if res["unknown_names"]: fails.append("unknown_names")
    if res["unexpected_axioms"]: fails.append("unexpected_axioms")
    if res["env_mismatch"]: fails.append("env_mismatch")
    if require_exhaustive and res["missing_count"]: fails.append("incomplete_coverage")
    res["failures"] = fails
    res["status"] = "PASS" if not fails else "FAIL"
    return res, reports


def env_channel(inventory: dict):
    user = [t for t in inventory["theorems"] if t["class"] == "user"]
    disagree = [t["name"] for t in user if sorted(t["axioms"]) != sorted(t.get("axioms_indep", t["axioms"]))]
    bad = [{"name": t["name"], "extra": sorted(set(t["axioms"]) - ALLOWED)} for t in user if set(t["axioms"]) - ALLOWED]
    sets = collections.Counter(tuple(sorted(t["axioms"])) for t in user)
    return {
        "channel": "environment(collectAxioms+indepAxioms)",
        "user_theorems": len(user),
        "collectors_disagree": disagree,
        "unexpected_axioms": bad,
        "axiom_set_histogram": {("|".join(k) or "<none>"): v for k, v in sorted(sets.items())},
        "status": "PASS" if not disagree and not bad else "FAIL",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--upstream-verify", required=True, help="stdout of TrLaw/Verify.lean")
    ap.add_argument("--exhaustive", required=True, help="stdout of generated AllAxioms.lean")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    inv = json.load(open(a.inventory, encoding="utf-8"))
    envr = env_channel(inv)
    exh, exh_reports = gate(inv, Path(a.exhaustive).read_text(encoding="utf-8"), "exhaustive(AllAxioms.lean)", True)
    up, up_reports = gate(inv, Path(a.upstream_verify).read_text(encoding="utf-8"), "upstream(Verify.lean)", False)
    # compare upstream baseline histogram
    up_hist = collections.Counter("|".join(r["axioms"]) or "<none>" for r in up_reports)
    exh_hist = collections.Counter("|".join(r["axioms"]) or "<none>" for r in exh_reports)
    per_thm = {r["name"]: r["axioms"] for r in exh_reports}
    out = {
        "schema": "rlt-law-001b/axiom_inventory/v1",
        "allowed_axioms": sorted(ALLOWED),
        "environment_channel": envr,
        "exhaustive_channel": exh,
        "upstream_channel": {**up, "note": "coverage not required of upstream; missing_count shows its gap"},
        "upstream_baseline_histogram": dict(sorted(up_hist.items())),
        "exhaustive_histogram": dict(sorted(exh_hist.items())),
        "per_theorem_axioms": dict(sorted(per_thm.items())),
        "gate_status": "PASS" if envr["status"] == exh["status"] == "PASS" else "FAIL",
    }
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"env {envr['status']} | exhaustive {exh['status']} ({exh['unique_names']} reports, missing {exh['missing_count']}) "
          f"| upstream {up['status']} ({up['report_lines']} lines, unique {up['unique_names']}, dup {up['duplicates']}, "
          f"missing {up['missing_count']}) | GATE {out['gate_status']}")
    return 0 if out["gate_status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
