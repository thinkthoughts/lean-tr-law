#!/usr/bin/env python3
"""RLT-LAW-001B / B06 — source-anchor integrity, Lean correspondence and provenance audit.

Separates four properties that upstream reports as one ("39/39 verified"):
  1. integrity       — SHA-256 of the stored quote equals the stored digest (and the docs/ mirror is identical)
  2. lean_presence   — the quote occurs in the named Lean module; where; how often; whether any
                       definition or theorem consumes it
  3. provenance      — what the record says about where/when the text came from
  4. semantics       — whether the text constrains any elaborated proposition (it never does here)
Usage: anchors.py <repo_root> <out_tsv>
"""
from __future__ import annotations
import hashlib, json, re, sys, unicodedata
from pathlib import Path


def lean_context(src: str, pos: int):
    before = src[:pos]
    line = before.count("\n") + 1
    # inside a block comment?
    if before.rfind("/-") > before.rfind("-/"): kind = "block_comment"
    elif "--" in before[before.rfind("\n") + 1:]: kind = "line_comment"
    elif before.count('"') % 2 == 1: kind = "string_literal"
    else: kind = "code"
    decl = None
    for m in re.finditer(r"^(?:def|theorem|abbrev|structure)\s+(\S+)", before, re.M):
        decl = m.group(1)
    field = re.search(r"(\w+)\s*:=\s*\"?$", before[-40:])
    return line, kind, decl, (field.group(1) if field else "")


def main():
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads((repo / "data/source_anchors.json").read_text(encoding="utf-8"))
    mirror_identical = (repo / "data/source_anchors.json").read_bytes() == (repo / "docs/source_anchors.json").read_bytes()
    review = json.loads((Path(__file__).parent / "anchor_review.json").read_text(encoding="utf-8"))["entries"]
    all_lean = {p: p.read_text(encoding="utf-8") for p in (repo / "TrLaw").rglob("*.lean")}
    consumers = [str(p.relative_to(repo)) for p, s in all_lean.items() if re.search(r"\.alinti\b", s)]
    rows = []
    for i, a in enumerate(data["anchors"]):
        q = a["verbatim_quote"]
        sha_ok = hashlib.sha256(q.encode("utf-8")).hexdigest() == a["sha256"]
        nfc = unicodedata.normalize("NFC", q) == q
        ws = q == q.strip() and "  " not in q
        src = all_lean[repo / a["lean_module"]]
        occ = src.count(q)
        line, kind, decl, field = lean_context(src, src.find(q)) if occ else (0, "absent", None, "")
        r = review.get(str(i), {})
        url = a.get("official_url", "")
        article_specific = bool(re.search(r"madde|article|#|art", url, re.I)) and "MevzuatNo" not in url
        prefix = bool(re.match(r"^[A-ZÇĞİÖŞÜ0-9 .]+(?:s\.K\. )?m\.\s?[\d/]+:", q))
        verbatim_status = ("NOT_VERBATIM" if "NOT verbatim" in r.get("spot_check", "") else
                           "EDITORIAL_PREFIX" if prefix or "verbatim_issue" in r else
                           "UNVERIFIED")
        rows.append({
            "idx": i, "kanun_no": a["kanun_no"], "madde": a["madde"], "lean_module": a["lean_module"],
            "integrity_sha256": "PASS" if sha_ok else "FAIL",
            "nfc_normalized": nfc, "whitespace_clean": ws,
            "lean_occurrences": occ, "lean_line": line, "lean_location": kind,
            "lean_decl": decl or "", "lean_field": field,
            "consumed_by_any_definition": bool(consumers),
            "official_url": url, "url_article_specific": article_specific,
            "version_date_recorded": False, "retrieval_date_recorded": False,
            "rg_reference_recorded": False, "paragraph_recorded_separately": False,
            "legal_basis_recorded": a.get("legal_basis", ""),
            "legal_basis_fits": not a["kanun_no"].startswith(("ICCPR", "OP-ICCPR", "ECHR")),
            "verbatim_vs_official": verbatim_status,
            "identifier_issue": r.get("identifier_issue", ""),
            "amendment_dependency": r.get("amendment", ""),
            "spot_check": r.get("spot_check", ""),
            "semantic_correspondence": "NOT_MECHANISED (quote stored as an unused String field; requires human legal review)",
        })
    cols = list(rows[0])
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[c]).replace("\t", " ") for c in cols) + "\n")
    from collections import Counter
    print(f"anchors {len(rows)} | sha256 PASS {sum(r['integrity_sha256']=='PASS' for r in rows)} | in-Lean "
          f"{sum(r['lean_occurrences']>=1 for r in rows)} | locations {dict(Counter(r['lean_location'] for r in rows))} | "
          f"consumed {consumers or 'none'} | mirror_identical {mirror_identical} | verbatim {dict(Counter(r['verbatim_vs_official'] for r in rows))} "
          f"| legal_basis_mismatch {sum(not r['legal_basis_fits'] for r in rows)} | with amendment note {sum(bool(r['amendment_dependency']) for r in rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
