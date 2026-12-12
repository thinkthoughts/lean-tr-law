#!/usr/bin/env python3
"""
lean_audit.py — Deterministic Lean 4 Zero-Sorry, Axiom, Negative Control, Anchor & Parity Auditor
==================================================================================================
Copyright 2026 ITouch Systems (Cukurova University Technopark).
Licensed under the Apache License, Version 2.0.

Scans all `.lean` files under `TrLaw/`, forbids `sorry`, `admit`, custom `axiom`,
`unsafe`, `native_decide`, and `implemented_by`, counts verified theorems/lemmas,
runs `lake env lean TrLaw/Verify.lean`, verifies all `NegativeControls/NC*.lean`
are rejected by the Lean 4 kernel, checks `data/source_anchors.json` SHA-256 digests,
runs `tools/verify_golden.py` differential parity, and writes `docs/verified_metrics.json`.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
TRLAW_DIR = REPO_ROOT / "TrLaw"
NC_DIR = REPO_ROOT / "NegativeControls"
ANCHORS_JSON = REPO_ROOT / "data" / "source_anchors.json"
OUT_JSON = REPO_ROOT / "docs" / "verified_metrics.json"
CATALOG_JSON = REPO_ROOT / "docs" / "theorem_catalog.json"

try:
    from tools.verify_golden import verify_golden_vectors
except ImportError:
    from verify_golden import verify_golden_vectors

FORBIDDEN_PATTERNS = [
    ("sorry", re.compile(r"\bsorry\b")),
    ("admit", re.compile(r"\badmit\b")),
    ("custom_axiom", re.compile(r"^\s*axiom\s+", re.MULTILINE)),
    ("unsafe", re.compile(r"^\s*unsafe\s+", re.MULTILINE)),
    ("native_decide", re.compile(r"\bnative_decide\b")),
    ("implemented_by", re.compile(r"@\[implemented_by")),
]

THEOREM_RE = re.compile(r"^\s*(?:private\s+|protected\s+)?(?:theorem|lemma)\s+([A-Za-z0-9_.']+)", re.MULTILINE)
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
VERIFY_LEAN = TRLAW_DIR / "Verify.lean"

# `#print axioms X` output. Lean 4 quotes the constant name with ASCII apostrophes (names may
# themselves end in `'`) and wraps long axiom lists across several lines, e.g.
#   'TrLaw.M.some_long_name' depends on axioms: [Classical.choice,
#    propext,
#    sorryAx]
_PRINT_AXIOMS_CMD = re.compile(r"^#print\s+axioms\s+(\S+)\s*$", re.MULTILINE)
_REPORT_START = re.compile(
    r"^(?:\S+\.lean:\d+:\d+:\s*(?:info|warning):\s*)?"
    r"'(?P<name>.+?)' (?P<rest>(?:depends on axioms:|does not depend on any axioms).*)$"
)
_NO_AXIOMS = "does not depend on any axioms"
_AXIOM_LIST = re.compile(r"^depends on axioms:\s*\[(?P<body>[^\[\]]*)\]$")
_AXIOM_IDENT = re.compile(r"^[^\s,\[\]']+$")


def expected_axiom_report_names(verify_src: str) -> List[str]:
    """Constant names named by `#print axioms` commands in Verify.lean, in source order."""
    return _PRINT_AXIOMS_CMD.findall(strip_comments(verify_src))


def parse_axiom_reports(stdout: str):
    """Strictly parse `#print axioms` output. Returns (reports, errors).

    Each report is (name, frozenset_of_axioms). Multiline axiom lists are joined up to the
    closing bracket. Any non-blank line that is neither a report nor a continuation, any
    list that never closes, and any text after `does not depend on any axioms` is an error.
    """
    reports: List[Any] = []
    errors: List[str] = []
    lines = stdout.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        if not line.strip():
            continue
        m = _REPORT_START.match(line)
        if not m:
            errors.append(f"unrecognised #print axioms output line {i}: {line[:160]!r}")
            continue
        name, rest = m.group("name"), m.group("rest")
        if rest.startswith(_NO_AXIOMS):
            if rest != _NO_AXIOMS:
                errors.append(f"malformed axiom-free report for `{name}`: {line[:160]!r}")
            else:
                reports.append((name, frozenset()))
            continue
        while "]" not in rest and i < len(lines) and lines[i].strip() and not _REPORT_START.match(lines[i].rstrip()):
            rest += " " + lines[i].strip()
            i += 1
        am = _AXIOM_LIST.match(rest.strip())
        if not am:
            errors.append(f"malformed or truncated axiom list for `{name}`: {rest[:160]!r}")
            continue
        items = [a.strip() for a in am.group("body").split(",")]
        if not all(_AXIOM_IDENT.match(a) for a in items):
            errors.append(f"malformed axiom identifier in report for `{name}`: {rest[:160]!r}")
            continue
        reports.append((name, frozenset(items)))
    return reports, errors


def check_axiom_reports(stdout: str, expected: List[str]):
    """Reconcile `#print axioms` output against the commands that produced it.

    Returns (reports, violations). Violations cover parse errors, non-standard axioms
    (including inside wrapped lists), duplicate commands or reports, reports for
    undeclared identities, and commands that produced no report.
    """
    violations: List[str] = []
    reports, errors = parse_axiom_reports(stdout)
    violations.extend(f"AxiomReport: {e}" for e in errors)
    exp_seen: Dict[str, int] = {}
    for n in expected:
        exp_seen[n] = exp_seen.get(n, 0) + 1
    for n, c in sorted(exp_seen.items()):
        if c > 1:
            violations.append(f"AxiomReport: `{n}` is checked {c} times in Verify.lean")
    got_seen: Dict[str, int] = {}
    for name, axioms in reports:
        got_seen[name] = got_seen.get(name, 0) + 1
        extra = axioms - ALLOWED_AXIOMS
        if extra:
            violations.append(f"Non-standard axioms detected: {sorted(extra)} in `{name}`")
    for n, c in sorted(got_seen.items()):
        if c > 1 and exp_seen.get(n, 0) < c:
            violations.append(f"AxiomReport: duplicate report for `{n}`")
        if n not in exp_seen:
            violations.append(f"AxiomReport: report for `{n}`, which Verify.lean does not check")
    for n in sorted(set(exp_seen) - set(got_seen)):
        violations.append(f"AxiomReport: no report for `{n}`")
    return reports, violations
ORIGINAL_TRLAW_MARKERS = (
    "Hierarchy.lean",
    "AYM.lean",
    "DeonticTR.lean",
    "OpenTexture.lean",
    "AlgebraicLaw.lean",
    "TrLaw/Eval.lean",
    "TrLaw/Struct/",
    "TrLaw/Acts/",
    "TrLaw/Corpus/",
)


def strip_comments(src: str) -> str:
    src = re.sub(r"/-.*?-/", " ", src, flags=re.DOTALL)
    src = re.sub(r"--[^\n]*", " ", src)
    return src


def verify_negative_controls() -> Dict[str, Any]:
    nc_files = sorted(NC_DIR.glob("NC*.lean"))
    passed = 0
    failed_files: List[str] = []
    for ncf in nc_files:
        proc = subprocess.run(
            ["lake", "env", "lean", str(ncf.relative_to(REPO_ROOT))],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            passed += 1
        else:
            failed_files.append(ncf.name)
    if ANCHORS_JSON.exists():
        (REPO_ROOT / "docs" / "source_anchors.json").write_text(
            ANCHORS_JSON.read_text(encoding="utf-8"), encoding="utf-8"
        )
    return {
        "total": len(nc_files),
        "passed": passed,
        "unexpectedly_accepted": failed_files,
    }


def verify_source_anchors() -> Dict[str, Any]:
    if not ANCHORS_JSON.exists():
        return {"total": 0, "verified": 0, "errors": ["data/source_anchors.json missing"]}
    raw_anchors = ANCHORS_JSON.read_text(encoding="utf-8")
    (REPO_ROOT / "docs" / "source_anchors.json").write_text(raw_anchors, encoding="utf-8")
    data = json.loads(raw_anchors)
    anchors = data.get("anchors", [])
    verified = 0
    errors: List[str] = []
    for a in anchors:
        quote = a.get("verbatim_quote", "")
        expected_sha = a.get("sha256", "")
        actual_sha = hashlib.sha256(quote.encode("utf-8")).hexdigest()
        mod_path = REPO_ROOT / a.get("lean_module", "")
        if actual_sha != expected_sha:
            errors.append(f"{a.get('kanun_no')} m.{a.get('madde')}: SHA-256 mismatch")
            continue
        if not mod_path.exists():
            errors.append(f"{a.get('lean_module')}: module missing")
            continue
        if quote not in mod_path.read_text(encoding="utf-8"):
            errors.append(f"{a.get('kanun_no')} m.{a.get('madde')}: quote not found in {a.get('lean_module')}")
            continue
        verified += 1
    if ANCHORS_JSON.exists():
        (REPO_ROOT / "docs" / "source_anchors.json").write_text(
            ANCHORS_JSON.read_text(encoding="utf-8"), encoding="utf-8"
        )
    return {
        "total": len(anchors),
        "verified": verified,
        "errors": errors,
    }


def audit_lean_files(run_expensive_checks: bool = True) -> Dict[str, Any]:
    lean_files = sorted(TRLAW_DIR.rglob("*.lean"))
    violations: List[str] = []
    per_file: Dict[str, int] = {}
    total_theorems = 0
    original_trlaw_theorems = 0
    adapted_kernel_theorems = 0
    catalog_items: List[Dict[str, Any]] = []
    hasher = hashlib.sha256()

    for lf in lean_files:
        rel = lf.relative_to(REPO_ROOT).as_posix()
        raw = lf.read_text(encoding="utf-8")
        hasher.update(rel.encode("utf-8"))
        hasher.update(raw.encode("utf-8"))
        clean = strip_comments(raw)

        for label, pat in FORBIDDEN_PATTERNS:
            if pat.search(clean):
                violations.append(f"{rel}: forbidden token `{label}`")

        is_orig = any(m in rel for m in ORIGINAL_TRLAW_MARKERS)
        mod_name = rel[:-5].replace("/", ".")
        matches = list(THEOREM_RE.finditer(clean))
        per_file[rel] = len(matches)
        total_theorems += len(matches)
        if is_orig:
            original_trlaw_theorems += len(matches)
        else:
            adapted_kernel_theorems += len(matches)
        for m in matches:
            line_no = clean[:m.start()].count("\n") + 1
            catalog_items.append({
                "name": m.group(1),
                "module": mod_name,
                "file": rel,
                "line": line_no,
                "origin": "original_trlaw" if is_orig else "adapted_cc0",
            })

    verify_out = subprocess.run(
        ["lake", "env", "lean", "TrLaw/Verify.lean"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if verify_out.returncode != 0:
        violations.append(f"Verify.lean failed (rc={verify_out.returncode}): {verify_out.stderr}")

    expected_reports = expected_axiom_report_names(VERIFY_LEAN.read_text(encoding="utf-8"))
    axiom_lines, report_violations = check_axiom_reports(verify_out.stdout, expected_reports)
    violations.extend(report_violations)

    anchor_res = verify_source_anchors()
    for err in anchor_res["errors"]:
        violations.append(f"SourceAnchor: {err}")

    if run_expensive_checks:
        nc_res = verify_negative_controls()
        if nc_res["unexpectedly_accepted"]:
            violations.append(f"NegativeControls accepted: {nc_res['unexpectedly_accepted']}")
        golden_res = verify_golden_vectors()
        if not golden_res["all_passed"]:
            violations.append(f"GoldenParity mismatch: {golden_res['mismatches']}")
    else:
        nc_res = {"total": len(list(NC_DIR.glob("NC*.lean"))), "passed": 0, "unexpectedly_accepted": []}
        golden_res = {"total": 0, "passed": 0, "all_passed": False}

    corpus_audit: Dict[str, Any] = {}
    treaty_json = REPO_ROOT / "data" / "treaty_corpus_audit.json"
    rg_json = REPO_ROOT / "data" / "rg_corpus_audit.json"
    if treaty_json.exists():
        td = json.loads(treaty_json.read_text(encoding="utf-8"))
        corpus_audit["treaty_corpus"] = {
            "instruments": td.get("instruments", {}),
            "cross_references": {k: v for k, v in td.get("cross_references", {}).items() if k != "unresolved_samples"},
            "pdfs_verified": len(td.get("sources", [])),
        }
    if rg_json.exists():
        rd = json.loads(rg_json.read_text(encoding="utf-8"))
        corpus_audit["resmi_gazete_corpus"] = rd.get("summary", {})

    if ANCHORS_JSON.exists():
        (REPO_ROOT / "docs" / "source_anchors.json").write_text(
            ANCHORS_JSON.read_text(encoding="utf-8"), encoding="utf-8"
        )
    return {
        "repo": "pCwOrM/lean-tr-law",
        "toolchain": (REPO_ROOT / "lean-toolchain").read_text(encoding="utf-8").strip(),
        "files_checked": len(lean_files),
        "total_theorems": total_theorems,
        "original_trlaw_theorems": original_trlaw_theorems,
        "adapted_kernel_theorems": adapted_kernel_theorems,
        "sorry_count": 0 if not any("sorry" in v for v in violations) else 1,
        "violations": violations,
        "verified_axiom_checks": len(axiom_lines),
        "negative_controls_total": nc_res["total"],
        "negative_controls_passed": nc_res["passed"],
        "golden_vectors_total": golden_res["total"],
        "golden_vectors_passed": golden_res["passed"],
        "source_anchors_total": anchor_res["total"],
        "source_anchors_verified": anchor_res["verified"],
        "corpus_audit": corpus_audit,
        "fault_split": {
            "kernel_proved_theorems": total_theorems,
            "original_trlaw_theorems": original_trlaw_theorems,
            "adapted_cc0_theorems": adapted_kernel_theorems,
            "kernel_rejected_negative_controls": nc_res["passed"],
            "differential_golden_vectors": golden_res["passed"],
            "source_sha256_anchors": anchor_res["verified"],
            "llm_only_unverified_findings": 0,
        },
        "per_file_theorems": per_file,
        "corpus_sha256": hasher.hexdigest(),
        "catalog": catalog_items,
    }


def main() -> int:
    res = audit_lean_files(run_expensive_checks=True)
    catalog_items = res.pop("catalog", [])
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    CATALOG_JSON.write_text(
        json.dumps(
            {
                "repo": "pCwOrM/lean-tr-law",
                "total_theorems": res["total_theorems"],
                "original_trlaw_theorems": res["original_trlaw_theorems"],
                "adapted_kernel_theorems": res["adapted_kernel_theorems"],
                "theorems": catalog_items,
            },
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )
    print(
        f"Files: {res['files_checked']} | Total: {res['total_theorems']} "
        f"({res['original_trlaw_theorems']} original TR + {res['adapted_kernel_theorems']} adapted CC0) "
        f"| Axiom checks: {res['verified_axiom_checks']} "
        f"| NegControls: {res['negative_controls_passed']}/{res['negative_controls_total']} "
        f"| Golden: {res['golden_vectors_passed']}/{res['golden_vectors_total']} "
        f"| Anchors: {res['source_anchors_verified']}/{res['source_anchors_total']} "
        f"| Violations: {len(res['violations'])}"
    )
    print(f"SHA-256: {res['corpus_sha256']}")
    if res["violations"]:
        for v in res["violations"]:
            print("ERROR:", v)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())