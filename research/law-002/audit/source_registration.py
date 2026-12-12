#!/usr/bin/env python3
"""RLT-LAW-002 / 002A — register the exact source under assessment.

Records, from git objects only (no network): registered commit, package versions declared in
lakefile.toml and CITATION.cff, toolchain, Lake dependencies, a SHA-256 manifest of every tracked
file at the registered commit, the commit history since the RLT-LAW-001 source, changed Lean
modules, changed verification infrastructure, third-party Python imports (new dependencies), and
upstream references to issues. Optionally records post-registration upstream drift.
Usage: source_registration.py <repo> <registered> <prior_source> <out_json> [<later_upstream_commit>]
"""
from __future__ import annotations
import hashlib, json, re, subprocess, sys
from pathlib import Path

INFRA = re.compile(r"^(tools/|tests/|NegativeControls/|\.github/|TrLaw/Verify\.lean$|TrLaw/Eval\.lean$|"
                   r"lakefile\.toml$|lake-manifest\.json$|lean-toolchain$|REPRODUCE\.md$)")
STDLIB_HINT = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}


def git(repo, *a, binary=False):
    out = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True).stdout
    return out if binary else out.decode("utf-8")


def show(repo, rev, path):
    try:
        return git(repo, "show", f"{rev}:{path}")
    except subprocess.CalledProcessError:
        return None


def py_imports(repo, rev):
    mods = set()
    for path in git(repo, "ls-tree", "-r", "--name-only", rev).splitlines():
        if path.endswith(".py") and (path.startswith("tools/") or path.startswith("tests/")):
            for m in re.finditer(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", show(repo, rev, path) or "", re.M):
                top = (m.group(1) or m.group(2)).split(".")[0]
                if top and top not in STDLIB_HINT and top not in ("tools", "verify_golden"):
                    mods.add(top)
    return sorted(mods)


def manifest(repo, rev):
    rows = []
    for line in git(repo, "ls-tree", "-r", "--full-tree", rev).splitlines():
        meta, path = line.split("\t", 1)
        blob = meta.split()[2]
        rows.append({"path": path, "sha256": hashlib.sha256(git(repo, "cat-file", "blob", blob, binary=True)).hexdigest()})
    return rows


def main() -> int:
    repo, reg, prior, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
    later = sys.argv[5] if len(sys.argv) > 5 else None
    reg = git(repo, "rev-parse", reg).strip()
    prior = git(repo, "rev-parse", prior).strip()
    lake = show(repo, reg, "lakefile.toml") or ""
    cff = show(repo, reg, "CITATION.cff") or ""
    lm = json.loads(show(repo, reg, "lake-manifest.json") or "{}")
    lm_prior = json.loads(show(repo, prior, "lake-manifest.json") or "{}")
    files = manifest(repo, reg)
    log = []
    for line in git(repo, "log", "--reverse", "--format=%H%x09%an%x09%aI%x09%s", f"{prior}..{reg}").splitlines():
        h, an, date, subj = line.split("\t", 3)
        changed = git(repo, "diff-tree", "--no-commit-id", "--name-status", "-r", h).splitlines()
        log.append({"commit": h, "author": an, "date": date, "subject": subj,
                    "files_changed": len(changed),
                    "lean_modules": [c for c in changed if c.split("\t")[-1].endswith(".lean")]})
    ns = [l.split("\t") for l in git(repo, "diff", "--name-status", prior, reg).splitlines()]
    changed_lean = [{"status": s, "path": p} for s, p in ns if p.endswith(".lean") and p.startswith("TrLaw/")]
    infra = [{"status": s, "path": p} for s, p in ns if INFRA.match(p)]
    imp_now, imp_prior = py_imports(repo, reg), py_imports(repo, prior)
    issue_refs = sorted(set(re.findall(r"(?:[Ii]ssue\s*#|issues/|closes\s*#)(\d+)",
                                       git(repo, "log", "--format=%B", f"{prior}..{reg}") +
                                       (show(repo, reg, "README.md") or ""))))
    res = {
        "schema": "rlt-law-002/source_registration/v1",
        "registered_commit": reg,
        "registered_subject": git(repo, "log", "-1", "--format=%s", reg).strip(),
        "registered_commit_date": git(repo, "log", "-1", "--format=%aI", reg).strip(),
        "prior_rlt_law_001_source": prior,
        "package_version": {
            "lakefile.toml": (re.search(r'^version\s*=\s*"([^"]+)"', lake, re.M) or [None, None])[1],
            "CITATION.cff": (re.search(r'^version:\s*"?([^"\n]+)"?', cff, re.M) or [None, None])[1],
        },
        "lean_toolchain": (show(repo, reg, "lean-toolchain") or "").strip(),
        "lake_packages": [p.get("name") for p in lm.get("packages", [])],
        "lake_packages_prior": [p.get("name") for p in lm_prior.get("packages", [])],
        "tracked_files": len(files),
        "tracked_tree_sha256": hashlib.sha256("".join(f"{f['sha256']}  {f['path']}\n" for f in files).encode()).hexdigest(),
        "history_since_prior": log,
        "changed_trlaw_modules": changed_lean,
        "changed_verification_infrastructure": infra,
        "python_third_party_imports": imp_now,
        "python_third_party_imports_new": sorted(set(imp_now) - set(imp_prior)),
        "issue_references": issue_refs,
        "source_manifest": files,
    }
    if later:
        later_full = git(repo, "rev-parse", later).strip()
        res["post_registration_upstream"] = {
            "commit": later_full,
            "commits_after_registered": git(repo, "log", "--format=%h %s", f"{reg}..{later_full}").splitlines(),
            "files_changed": git(repo, "diff", "--name-only", reg, later_full).splitlines(),
            "axiom_report_code_changed": "axiom_lines" not in (show(repo, later_full, "tools/lean_audit.py") or ""),
        }
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"registered {reg[:12]} ({res['package_version']}) toolchain {res['lean_toolchain']} | "
          f"{len(files)} tracked files | {len(log)} commits since {prior[:8]} | {len(changed_lean)} TrLaw modules changed | "
          f"new py deps {res['python_third_party_imports_new']} | issues {issue_refs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
