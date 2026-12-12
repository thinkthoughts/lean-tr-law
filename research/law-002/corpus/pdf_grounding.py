#!/usr/bin/env python3
"""RLT-LAW-002 / 002C — independent PDF grounding of TreatyAudit source units.

Re-downloads nothing itself: expects the six upstream source PDFs in <pdf_dir> (named <id>.pdf,
fetched by replay.sh from the URLs in data/treaty_corpus_audit.json). Verifies SHA-256 and byte
size, extracts text with poppler `pdftotext` (an extractor independent of upstream's pypdf), and
checks whether each Lean `sourceUnitTexts` body occurs in the extracted text after a declared,
minimal normalisation (Unicode NFKC, whitespace collapse, dehyphenation across line breaks,
straight quotes). Units not found verbatim are scored by the longest common run of tokens.
Usage: pdf_grounding.py <corpus.jsonl> <repo_root> <pdf_dir> <out_json>
"""
from __future__ import annotations
import hashlib, json, re, subprocess, sys, unicodedata, difflib
from pathlib import Path

MODES = ("default", "-raw")  # poppler reading orders; a unit counts if found in either
DOC_PDF = {"iccpr": "UN_ICCPR_OP", "opIccpr": "UN_ICCPR_OP", "gc29": "UN_GC29", "gc32": "UN_GC32",
           "gc34": "UN_GC34", "echrEn": "COE_ECHR_EN", "echrTr": "COE_ECHR_TR"}


CHROME = ("Footnote continued", "Treaty Series", "Recueil des Trait", "Vol. 999", "GE.0", "GE.1")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    corpus, repo, pdfs, out = map(Path, sys.argv[1:5])
    meta = json.loads((repo / "data" / "treaty_corpus_audit.json").read_text(encoding="utf-8"))
    src_rows, texts = [], {}
    for s in meta["sources"]:
        p = pdfs / f"{s['id']}.pdf"
        b = p.read_bytes() if p.exists() else b""
        ok = hashlib.sha256(b).hexdigest() == s["sha256"] and len(b) == s["bytes"]
        src_rows.append({"id": s["id"], "url": s["url"], "bytes": len(b), "sha256_match": ok})
        if ok:
            for mode in MODES:
                args = ["pdftotext", "-enc", "UTF-8"] + ([mode] if mode != "default" else []) + [str(p), "-"]
                raw = subprocess.run(args, capture_output=True, check=True).stdout.decode("utf-8", "replace")
                texts[(mode, s["id"])] = norm(raw)
    units = [json.loads(l) for l in corpus.read_text(encoding="utf-8").splitlines()]
    units = [u for u in units if u["t"] == "unit"]
    per_doc, misses = {}, []
    for u in units:
        pid = DOC_PDF[u["doc"]]
        needle = norm(u["text"])
        modes = [m for m in MODES if needle and needle in texts.get((m, pid), "")]
        found = bool(modes)
        hay = texts.get(("-raw", pid), "")
        d = per_doc.setdefault(u["doc"], {"units": 0, "verbatim_after_normalisation": 0})
        d["units"] += 1
        d["verbatim_after_normalisation"] += found
        if not found:
            toks = needle.split()
            sm = difflib.SequenceMatcher(None, hay.split(), toks, autojunk=False)
            m = sm.find_longest_match(0, len(hay.split()), 0, len(toks))
            misses.append({"doc": u["doc"], "unit": u["unit"], "tokens": len(toks),
                           "longest_common_token_run_raw_mode": m.size,
                           "page_chrome_in_lean_text": [c for c in CHROME if c in needle],
                           "head": needle[:90]})
    res = {"schema": "rlt-law-002/pdf_grounding/v1", "extractor": "poppler pdftotext -enc UTF-8 (default and -raw reading orders)",
           "sources": src_rows, "per_doc": per_doc,
           "units_total": len(units), "units_verbatim": sum(d["verbatim_after_normalisation"] for d in per_doc.values()),
           "not_verbatim": sorted(misses, key=lambda m: (m["doc"], m["unit"]))}
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"sources sha256 ok {sum(s['sha256_match'] for s in src_rows)}/{len(src_rows)} | units verbatim "
          f"{res['units_verbatim']}/{res['units_total']} | per doc " +
          ", ".join(f"{k} {v['verbatim_after_normalisation']}/{v['units']}" for k, v in sorted(per_doc.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
