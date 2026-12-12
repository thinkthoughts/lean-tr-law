#!/usr/bin/env python3
"""RLT-LAW-002 / 002G (from RLT-LAW-001B / B08; prefix changed to research/law-002/) — original tracked-source preservation against the pinned commit.

For every path in `git ls-tree -r <commit>`, the working-tree file must exist and be
byte-identical to the blob at <commit>. Additionally the branch HEAD may differ from <commit>
only below research/law-002/.
Usage: preservation.py <repo_root> <commit> <out_json>
"""
import hashlib, json, subprocess, sys
from pathlib import Path


def git(repo, *a, binary=False):
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True)
    return p.stdout if binary else p.stdout.decode()


def main():
    repo, commit, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    full = git(repo, "rev-parse", commit).strip()
    entries = [l.split("\t", 1) for l in git(repo, "ls-tree", "-r", "--full-tree", full).splitlines()]
    bad, files = [], []
    for meta, path in entries:
        blob = meta.split()[2]
        want = hashlib.sha256(git(repo, "cat-file", "blob", blob, binary=True)).hexdigest()
        p = repo / path
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
        files.append({"path": path, "sha256": want, "ok": got == want})
        if got != want:
            bad.append(path)
    changed = [l for l in git(repo, "diff", "--name-only", full, "HEAD").splitlines()]
    outside = [c for c in changed if not c.startswith("research/law-002/")]
    untracked_outside = [l[3:] for l in git(repo, "status", "--porcelain", "--untracked-files=all").splitlines()
                         if not l[3:].startswith("research/law-002/")]
    res = {"pinned_commit": full, "tracked_files": len(files), "mismatched_or_missing": bad,
           "head_changes_outside_research": outside, "worktree_changes_outside_research": untracked_outside,
           "tree_sha256": hashlib.sha256("".join(f"{f['sha256']}  {f['path']}\n" for f in files).encode()).hexdigest(),
           "status": "PASS" if not bad and not outside and not untracked_outside else "FAIL"}
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"preservation {res['status']}: {len(files)} tracked files, mismatched {len(bad)}, "
          f"HEAD changes outside research {len(outside)}, worktree changes outside research {len(untracked_outside)}")
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
