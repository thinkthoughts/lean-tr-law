#!/usr/bin/env python3
"""RLT-LAW-002 / 002C — independent re-evaluation of the Lean-embedded corpus audits.

Input: JSON lines from CorpusDump.lean (Lean-embedded tables) and the upstream JSON summaries.
Checks (all independent of upstream Python builders):
  T1  Python re-implementation of TreatyAudit.refResolves agrees with Lean on every reference
  T2  quote offset: the citing unit's text contains quoteSpan exactly at quoteOffset
  T3  stricter citation reading: tgtArt occurs in an "article(s) N, N and N" list, not only as
      some other number (paragraph, year, page) in a span that also contains the word "article"
  T4  lexical-acceptance probe: spans from the real source units that Lean's refResolves accepts
      for a (srcUnit -> tgtArt) pair that is NOT an article citation (candidates for adversarial
      controls; each candidate is re-proved in Lean by run_controls.py)
  R1  Lean law table vs upstream JSON summary (count, standalone/amendment, consecutive)
  R2  distinction between "consecutive" (Lean maddeArdisikMi) and "consecutive from 1" (JSON)
  R3  totalLawsParsed literal vs parsedLaws.length (no Lean theorem connects them)
Usage: corpus_check.py <corpus.jsonl> <repo_root> <out_json>
"""
from __future__ import annotations
import json, re, sys, collections
from pathlib import Path


def strip_parens(s: str) -> str:
    out, d = [], 0
    for c in s:
        if c == "(":
            d += 1
        elif c == ")":
            d = d - 1 if d > 0 else 0
        elif d == 0:
            out.append(c)
    return "".join(out)


def nat_tokens(s: str):
    return [int(x) for x in re.findall(r"[0-9]+", s)]


def quote_mentions_art(q: str, n: int) -> bool:
    has_word = "article" in q or "Article" in q
    return has_word and n in nat_tokens(strip_parens(q))


ART_LIST = re.compile(r"\b[Aa]rticles?\s+((?:\d+(?:\s*\([^)]*\))?(?:\s*,\s*|\s+and\s+|\s+or\s+|\s+to\s+)?)+)")


def article_list_numbers(q: str):
    nums = []
    for m in ART_LIST.finditer(q):
        nums += nat_tokens(strip_parens(m.group(1)))
    return nums


def main() -> int:
    src, repo, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines()]
    units = {(r["doc"], r["unit"]): r["text"] for r in rows if r["t"] == "unit"}
    refs = [r for r in rows if r["t"] == "ref"]
    articles = collections.defaultdict(set)
    for (d, u) in units:
        if d in ("iccpr", "echrEn", "echrTr", "opIccpr"):
            articles[d].add(u)

    t1_disagree, t2_bad_offset, t3_not_article_list = [], [], []
    for r in refs:
        body = units.get((r["srcDoc"], r["srcUnit"]))
        target_ok = r["tgtArt"] in articles[r["tgtDoc"]]
        at_off = body is not None and body[r["quoteOffset"]:r["quoteOffset"] + len(r["quoteSpan"])] == r["quoteSpan"]
        py = bool(target_ok and at_off and quote_mentions_art(r["quoteSpan"], r["tgtArt"]))
        key = f'{r["srcDoc"]}:{r["srcUnit"]}->{r["tgtDoc"]}:{r["tgtArt"]}'
        if py != r["lean_refResolves"]:
            t1_disagree.append(key)
        if not at_off:
            t2_bad_offset.append(key)
        if r["tgtArt"] not in article_list_numbers(r["quoteSpan"]):
            t3_not_article_list.append({"ref": key, "quoteSpan": r["quoteSpan"]})

    # T4: scan real unit texts for lexically-accepted non-citations: a window containing the word
    # "article" and a number that is not in any article list of that window.
    t4 = []
    for (d, u), text in sorted(units.items()):
        if d not in ("iccpr", "echrEn"):
            continue
        for m in re.finditer(r"[Aa]rticle[^.;]{0,80}", text):
            span = m.group(0).rstrip()
            listed = set(article_list_numbers(span))
            for n in sorted(set(nat_tokens(strip_parens(span))) - listed):
                if n in articles[d] and n != u and quote_mentions_art(span, n):
                    t4.append({"srcDoc": d, "srcUnit": u, "tgtArt": n, "quoteSpan": span, "quoteOffset": m.start()})
    t4 = t4[:20]

    laws = [r for r in rows if r["t"] == "law"]
    consts = next(r for r in rows if r["t"] == "consts")
    js = json.loads((repo / "data" / "rg_corpus_audit.json").read_text(encoding="utf-8"))
    summ = js["summary"]

    def consecutive(a):
        return all(a[i] + 1 == a[i + 1] for i in range(len(a) - 1))

    cons = [l for l in laws if consecutive(l["articles"])]
    cons_from1 = [l for l in cons if l["articles"][:1] == [1]]
    dup_kanun = [k for k, c in collections.Counter(l["kanunNo"] for l in laws).items() if c > 1]
    sample_mismatch = []
    lean_by_no = {l["kanunNo"]: l["articles"] for l in laws}
    for s in js.get("sample_laws", []):
        if lean_by_no.get(s["kanun_no"]) != s["articles"]:
            sample_mismatch.append(s["kanun_no"])
    res = {
        "schema": "rlt-law-002/corpus_check/v1",
        "treaty": {
            "refs": len(refs), "lean_resolved": sum(r["lean_refResolves"] for r in refs),
            "T1_python_vs_lean_disagreements": t1_disagree,
            "T2_offset_mismatches": t2_bad_offset,
            "T3_target_not_in_article_list": t3_not_article_list,
            "T4_lexically_accepted_non_citation_candidates": t4,
            "source_units": len(units),
        },
        "resmi_gazete": {
            "lean_parsedLaws_length": len(laws),
            "lean_totalLawsParsed_literal": consts["totalLawsParsed"],
            "json_laws_parsed": summ["laws_parsed"],
            "R1_count_parity": len(laws) == consts["totalLawsParsed"] == summ["laws_parsed"],
            "lean_consecutive": len(cons),
            "lean_consecutive_from_1": len(cons_from1),
            "json_laws_consecutive_from_1": summ["laws_consecutive_from_1"],
            "R2_consecutive_not_from_1": [l["kanunNo"] for l in cons if l not in cons_from1],
            "duplicate_kanun_numbers": dup_kanun,
            "aym_ledger_pairs": sum(r["t"] == "aym" for r in rows),
            "json_aym_annulment_pairs": summ["aym_annulment_pairs"],
            "sample_laws_checked": len(js.get("sample_laws", [])),
            "sample_laws_mismatch_vs_lean": sample_mismatch,
            "R3_note": "totalLawsParsed is a literal; no Lean theorem relates it to parsedLaws.length",
            "standalone_amendment_split_in_lean": False,
        },
    }
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    t = res["treaty"]; g = res["resmi_gazete"]
    print(f"treaty refs {t['refs']} lean-resolved {t['lean_resolved']} | T1 disagree {len(t1_disagree)} | "
          f"T2 offset {len(t2_bad_offset)} | T3 not-in-article-list {len(t3_not_article_list)} | T4 candidates {len(t4)}")
    print(f"RG laws lean {g['lean_parsedLaws_length']} literal {g['lean_totalLawsParsed_literal']} json {g['json_laws_parsed']} | "
          f"consecutive {g['lean_consecutive']} from1 {g['lean_consecutive_from_1']} json {g['json_laws_consecutive_from_1']} | "
          f"dups {dup_kanun} | samples {g['sample_laws_checked']} mismatch {len(sample_mismatch)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
