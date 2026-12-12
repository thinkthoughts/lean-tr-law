#!/usr/bin/env python3
"""RLT-LAW-002 / 002C — independent re-derivation of the ResmiGazeteAudit law table.

Reads the morfagen/ResmiGazete_Jsonl year files (2022-2026) at a PINNED Hugging Face revision
(upstream's builder fetches the mutable `main` branch) and re-derives, with an extractor written
for this audit (not upstream's regexes):
  * records per year (vs year_breakdown in data/rg_corpus_audit.json)
  * law records: kategori names a law (KANUN, not KHK/tüzük); law number = the 4-digit number
    that the title starts with, or that precedes "sayılı"
  * article headings: lines whose bold/heading text is "MADDE n" followed by a dash (n = 1..2000;
    "MADDE 123/A-" inserted-article headings excluded), ignoring "GEÇİCİ
    MADDE" and "EK MADDE" headings and any line inside a quoted amendment text
and compares the derived article lists with the Lean table (raw/corpus.jsonl).
Usage: rg_rederive.py <data_dir> <corpus.jsonl> <repo_root> <hf_revision> <out_json>
"""
from __future__ import annotations
import collections, hashlib, json, re, sys
from pathlib import Path

YEARS = (2022, 2023, 2024, 2025, 2026)
HDR = re.compile(r"^[*#\s_]*MADDE\s+(\d{1,4})\s*\**\s*[-–—]")
NO_TITLE = re.compile(r"^\s*(\d{4})\b")
NO_SAYILI = re.compile(r"\b(\d{4})\s+sayılı")


def law_number(title: str):
    m = NO_TITLE.match(title) or NO_SAYILI.search(title)
    return int(m.group(1)) if m else None


def articles(md: str):
    out = []
    for line in md.splitlines():
        s = line.strip()
        if not s or s[0] in "\"“«'":
            continue
        m = HDR.match(s)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 2000 and n not in out:
                out.append(n)
    return sorted(out)


def main() -> int:
    data, corpus, repo, rev, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
    js = json.loads((repo / "data" / "rg_corpus_audit.json").read_text(encoding="utf-8"))
    files, per_year, derived = [], {}, {}
    for y in YEARS:
        p = data / f"{y}.jsonl"
        b = p.read_bytes()
        files.append({"year": y, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
        n = 0
        for raw in b.decode("utf-8", "replace").splitlines():
            if not raw.strip():
                continue
            o = json.loads(raw)
            n += 1
            cat = str(o.get("kategori", "")).upper()
            if "KANUN" not in cat or "HÜKMÜNDE" in cat or "TÜZÜK" in cat:
                continue
            k = law_number(str(o.get("baslik", "")))
            if k is None:
                continue
            arts = articles(str(o.get("markdown", "")))
            if arts:
                derived[k] = arts
        per_year[y] = n
    lean = {r["kanunNo"]: r["articles"] for r in map(json.loads, corpus.read_text(encoding="utf-8").splitlines()) if r["t"] == "law"}
    yb = {r["year"]: r["total_records"] for r in js["year_breakdown"]}
    agree = sorted(k for k in lean if derived.get(k) == lean[k])
    differ = sorted(k for k in lean if k in derived and derived[k] != lean[k])
    res = {
        "schema": "rlt-law-002/rg_rederive/v1",
        "hf_dataset": "morfagen/ResmiGazete_Jsonl", "hf_revision": rev, "files": files,
        "records_per_year": per_year, "json_records_per_year": yb,
        "records_parity": per_year == {int(k): v for k, v in yb.items()},
        "derived_laws": len(derived), "lean_laws": len(lean),
        "lean_laws_reproduced_exactly": len(agree),
        "lean_laws_with_different_articles": [{"kanunNo": k, "lean": lean[k], "derived": derived[k]} for k in differ],
        "lean_laws_not_found": sorted(set(lean) - set(derived)),
        "derived_laws_not_in_lean": sorted(set(derived) - set(lean)),
    }
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"records parity {res['records_parity']} {per_year} | derived {len(derived)} lean {len(lean)} | exact {len(agree)} "
          f"| differ {len(differ)} | not found {len(res['lean_laws_not_found'])} | extra {len(res['derived_laws_not_in_lean'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
