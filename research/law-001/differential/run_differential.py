#!/usr/bin/env python3
"""RLT-LAW-001B / B05 — differential evaluation of TrLaw library functions vs an independent oracle.

Usage: run_differential.py <repo_root> <work_dir> <out_json> [golden_audit.json]
Cases are generated deterministically (SEED), evaluated in Lean by a generated probe that calls
the *library* definitions (never re-implemented formulas), and compared with oracle.py.
Runtime results are reported separately from theorem counts.
"""
from __future__ import annotations
import json, random, subprocess, sys, platform, hashlib
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).parent))
import oracle as O  # noqa: E402

SEED = 20261211


def gen_cases(rng: random.Random):
    c = {}
    c["ihbar"] = list(range(0, 121))
    c["izin"] = [(s, a, u) for s in range(0, 41) for a in (14, 16, 17, 18, 19, 30, 49, 50, 51, 65) for u in (False, True)]
    kira = []
    for _ in range(600):
        old = rng.randrange(1000, 60001)
        cn, cd = rng.randrange(0, 101), 100
        tn, td = rng.randrange(0, 9001), 10000            # CPI with 2 decimals of a percent
        d = date(2021, 1, 1) + timedelta(days=rng.randrange(0, 2007))
        kira.append((old, cn, cd, tn, td, d.isoformat(), rng.random() < 0.7))
    for d in ("2022-06-10", "2022-06-11", "2024-07-01", "2024-07-02"):   # cap boundaries
        kira.append((20000, 60, 100, 6500, 10000, d, True))
    c["kira"] = kira
    kdv = []
    for _ in range(300):
        m = rng.randrange(1, 100001)
        kind = rng.choice(["reduced1", "reduced", "general"])
        d = date(2022, 1, 1) + timedelta(days=rng.randrange(0, 1460))
        kdv.append((m, kind, d.isoformat()))
    for d in ("2023-07-09", "2023-07-10"):
        kdv.append((1000, "general", d)); kdv.append((1000, "reduced", d))
    c["kdv"] = kdv
    miras = []
    for _ in range(400):
        est = rng.randrange(1, 5_000_001)
        disp = rng.randrange(0, est + 1)
        miras.append((est, disp, rng.choice(["birinci", "ikinci", "ucuncu", "yalniz"])))
    c["miras"] = miras
    c["hmk_doy"] = list(range(1, 356))
    c["hmk_years"] = list(range(2018, 2031))
    echr = []
    for _ in range(500):
        fd = date(2020, 6, 1) + timedelta(days=rng.randrange(0, 1400))
        lodged = fd + timedelta(days=rng.randrange(90, 200))
        echr.append((fd.isoformat(), lodged.isoformat()))
    for fd, lo in (("2022-01-31", "2022-07-31"), ("2022-02-01", "2022-06-01"), ("2022-02-01", "2022-06-02"),
                   ("2023-03-31", "2023-07-31"), ("2023-07-31", "2023-11-30"), ("2023-10-31", "2024-02-29")):
        echr.append((fd, lo))
    c["echr"] = echr
    c["cayma"] = [(b, g) for b in (True, False) for g in range(0, 401)]
    c["tck31"] = list(range(0, 31))
    return c


def lean_probe(c) -> str:
    L = []
    def lst(xs): return "[" + ", ".join(xs) + "]"
    def b(x): return "true" if x else "false"
    zmap = {"birinci": ".birinciAltsoy", "ikinci": ".ikinciAnneBaba", "ucuncu": ".ucuncuBuyuk", "yalniz": ".yalnizEs"}
    L += ["import TrLaw", "open TrLaw.Logic TrLaw.Acts.IsKanunu4857 TrLaw.Acts.TBK6098 TrLaw.Acts.VUK213KDV3065",
          "open TrLaw.Acts.TMK4721Miras TrLaw.Acts.SurelerHMK6100 TrLaw.Acts.HumanRightsTreatyBody",
          "open TrLaw.Acts.FSEK5846TKHK6502 TrLaw.Acts.TCK5237", "",
          "def mkR (n d : Nat) : RatTR := ⟨n, d + 1, Nat.succ_pos d⟩  -- d+1 = denominator",
          "def js (xs : List String) : String := \"[\" ++ \",\".intercalate xs ++ \"]\"",
          "def q (s : String) : String := \"\\\"\" ++ s ++ \"\\\"\"",
          "def sinifS : HukumSinifi → String | .saglandi => \"saglandi\" | .ihlal => \"ihlal\" | .belirsiz => \"belirsiz\" | .catisma => \"catisma\"", ""]
    L.append(f"#eval IO.println (\"ihbar\\t\" ++ js (({lst(map(str, c['ihbar']))} : List Nat).map (fun m => toString (ihbarSuresiGun m))))")
    L.append("#eval IO.println (\"izin\\t\" ++ js (([" + ", ".join(f"({s},{a},{b(u)})" for s, a, u in c["izin"]) +
             "] : List (Nat × Nat × Bool)).map (fun (s, a, u) => toString (yillikIzinGun s a u))))")
    L.append("#eval IO.println (\"kira\\t\" ++ js (([" + ", ".join(f"({o},{cn},{cd-1},{tn},{td-1})" for o, cn, cd, tn, td, _, _ in c["kira"]) +
             "] : List (Nat × Nat × Nat × Nat × Nat)).map (fun (o, cn, cd, tn, td) => toString (kiraArtisUygula o (mkR cn cd) (mkR tn td)))))")
    rate = {"reduced1": "kdvIndirimli1", "reduced": "kdvIndirimli10", "general": "kdvGenel20"}
    L.append("#eval IO.println (\"kdv\\t\" ++ js (([" + ", ".join(f"({m},{rate[k]})" for m, k, _ in c["kdv"]) +
             "] : List (Nat × RatTR)).map (fun (m, r) => toString (kdvHesapla m r))))")
    L.append("#eval IO.println (\"miras\\t\" ++ js (([" + ", ".join(f"({e},{d},{zmap[z]})" for e, d, z in c["miras"]) +
             "] : List (Nat × Nat × MirasZumresi)).map (fun (e, d, z) => toString (tenkisHesapla e d z))))")
    L.append(f"#eval IO.println (\"hmk\\t\" ++ js (({lst(map(str, c['hmk_doy']))} : List Nat).map (fun d => toString (ilkIsGunu d 10))))")
    def ymd(s): return s.replace("-", "")
    echr_items = []
    for fd, lo in c["echr"]:
        days = (date.fromisoformat(lo) - date.fromisoformat(fd)).days
        echr_items.append(f"({days},{ymd(fd)})")
    L.append("#eval IO.println (\"echr\\t\" ++ js (([" + ", ".join(echr_items) +
             "] : List (Nat × Nat)).map (fun (g, t) => q (sinifS (aihsM35KabulEdilebilirlik (some true) g t false).sinif))))")
    L.append("#eval IO.println (\"cayma\\t\" ++ js (([" + ", ".join(f"({b(x)},{g})" for x, g in c["cayma"]) +
             "] : List (Bool × Nat)).map (fun (x, g) => q (sinifS (caymaHakkiDegerlendir x g).sinif))))")
    L.append(f"#eval IO.println (\"tck31\\t\" ++ js (({lst(map(str, c['tck31']))} : List Nat).map (fun a => q (\",\".intercalate ((m31AgeLaw.rules.filter (fun r => r.cond.eval a)).map (·.out))))))")
    return "\n".join(L) + "\n"


def compare(c, lean):
    R = {}
    def rec(dom, rows, note, oracle_src):
        cnt = Counter(r["class"] for r in rows)
        R[dom] = {"cases": len(rows), "classes": dict(sorted(cnt.items())), "note": note,
                  "oracle": oracle_src, "examples": [r for r in rows if r["class"] != "MATCH"][:8]}
    # ihbar — two readings
    rows = []
    for m, got in zip(c["ihbar"], lean["ihbar"]):
        a, bb = O.ihbar_A(m), O.ihbar_B(m)
        cls = "MATCH" if got == a == bb else ("MATCH_READING_B_ONLY" if got == bb else ("MATCH_READING_A_ONLY" if got == a else "MISMATCH"))
        rows.append({"in": m, "lean": got, "oracle_A": a, "oracle_B": bb, "class": cls})
    rec("isk_m17_ihbar", rows, "Readings differ only at 18 and 36 months ('…e kadar' inclusive vs exclusive); "
        "tenure is modelled in whole months, so day-level tenure is outside the model.", "İşK m.17/2")
    rows = []
    for (s, a, u), got in zip(c["izin"], lean["izin"]):
        o = O.izin(s, a, u)
        rows.append({"in": [s, a, u], "lean": got, "oracle": o, "class": "MATCH" if got == o else "MISMATCH"})
    rec("isk_m53_izin", rows, "", "İşK m.53")
    rows = []
    for (old, cn, cd, tn, td, d, res), got in zip(c["kira"], lean["kira"]):
        ex_nocap = O.kira_exact(old, F(cn, cd), F(tn, td), None, False)
        ex = O.kira_exact(old, F(cn, cd), F(tn, td), date.fromisoformat(d), res)
        if F(got) == ex: cls = "MATCH"
        elif F(got) == int(ex_nocap) and ex == ex_nocap: cls = "ROUNDING_ONLY"       # model floors to whole TL
        elif ex != ex_nocap and F(got) in (ex_nocap, int(ex_nocap)): cls = "TEMPORAL_CAP_NOT_MODELLED"
        else: cls = "MISMATCH"
        rows.append({"in": {"old": old, "contract": f"{cn}/{cd}", "cpi": f"{tn}/{td}", "renewal": d, "residential": res},
                     "lean": got, "oracle_exact": str(ex), "class": cls})
    rec("tbk_m344_kira", rows, "Model takes no renewal date or lease type, so TBK geçici m.1/7456 25% residential cap "
        "(11.06.2022–01.07.2024) cannot be represented; model floors to whole TL (rounding policy is not in the statute).",
        "TBK m.344; 7409 m.4 (geçici m.1); 7456")
    rows = []
    for (m, kind, d), got in zip(c["kdv"], lean["kdv"]):
        ex = m * O.kdv_rate(kind, date.fromisoformat(d))
        ex_now = m * O.kdv_rate(kind, date(2026, 1, 1))
        if F(got) == ex: cls = "MATCH"
        elif F(got) == int(ex): cls = "ROUNDING_ONLY"
        elif F(got) in (ex_now, int(ex_now)): cls = "TEMPORAL_RATE_NOT_MODELLED"
        else: cls = "MISMATCH"
        rows.append({"in": [m, kind, d], "lean": got, "oracle_exact": str(ex), "class": cls})
    rec("kdv_rates", rows, "Model rates are the post-10.07.2023 rates with no supply date; pre-change supplies at 18%/8% diverge.",
        "KDV 3065 m.28; CBK 7346 (RG 07.07.2023, in force 10.07.2023)")
    rows = []
    for (e, dsp, z), got in zip(c["miras"], lean["miras"]):
        ex = O.tenkis_exact(e, dsp, z)
        if F(got) == ex: cls = "MATCH"
        elif abs(F(got) - ex) < 1: cls = "ROUNDING_ONLY"
        else: cls = "MISMATCH"
        rows.append({"in": [e, dsp, z], "lean": got, "oracle_exact": str(ex), "class": cls})
    rec("tmk_tenkis", rows, "Second-class value assumes both parents survive and inherit; other family configurations "
        "(one parent, siblings by representation) change the reserved share and are outside the model.", "TMK m.499, m.505, m.506")
    rows = []
    for y in c["hmk_years"]:
        for doy, got in zip(c["hmk_doy"], lean["hmk"]):
            od = O.first_business_day(O.doy_to_date(y, doy))
            o = (od - date(y, 1, 1)).days + 1
            rows.append({"in": [y, doy], "lean": got, "oracle": o, "class": "MATCH" if got == o else "MISMATCH"})
    by_year = {y: sum(1 for r in rows if r["in"][0] == y and r["class"] != "MATCH") for y in c["hmk_years"]}
    rec("hmk_rollover_calendar", rows, "Model has no year: weekends are `doy % 7 ∈ {0,6}` and holidays are fixed day numbers, "
        "i.e. a non-leap year starting on Monday (e.g. 2018). Religious holidays are excluded by both sides. "
        f"Mismatches per year: {by_year}", "Law 2429 m.1–2; HMK m.93")
    rows = []
    for (fd, lo), got in zip(c["echr"], lean["echr"]):
        ok = O.echr_in_time(date.fromisoformat(fd), date.fromisoformat(lo))
        o = "saglandi" if ok else "ihlal"
        rows.append({"in": [fd, lo], "lean": got, "oracle": o, "class": "MATCH" if got == o else "MISMATCH"})
    rec("echr_art35_time_limit", rows, "Assumes model argument `tarih` = date of final domestic decision and `gunFarki` = days to "
        "lodging. Model uses 180/120 fixed days; the Convention counts 6/4 calendar months.", "ECHR Art. 35(1); Protocol 15 Art. 4, 8(3)")
    rows = []
    for (b, g), got in zip(c["cayma"], lean["cayma"]):
        o = "saglandi" if O.withdrawal_ok(b, g) else "ihlal"
        rows.append({"in": [b, g], "lean": got, "oracle": o, "class": "MATCH" if got == o else "MISMATCH"})
    rec("tkhk_m48_cayma", rows, "Oracle: uninformed consumer's right ends one year after the end of the 14-day period "
        "(Mesafeli Sözleşmeler Yönetmeliği); model ends it 365 days after delivery. Day counting convention "
        "(start day excluded) is an assumption shared by both.", "TKHK m.48/4; Mesafeli Sözleşmeler Yönetmeliği")
    rows = []
    for a, got in zip(c["tck31"], lean["tck31"]):
        o = O.tck31(a)
        rows.append({"in": a, "lean": got, "oracle": o, "class": "MATCH" if got == o else "MISMATCH"})
    rec("tck_m31_age", rows, "", "TCK m.31")
    return R


def main():
    repo, work, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    c = gen_cases(rng)
    probe = work / "DiffProbe.lean"
    probe.write_text(lean_probe(c), encoding="utf-8")
    p = subprocess.run(["lake", "env", "lean", str(probe)], cwd=repo, capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stdout[-3000:], p.stderr[-3000:]); return 2
    lean = {}
    for line in p.stdout.splitlines():
        k, v = line.split("\t", 1)
        lean[k] = json.loads(v)
    for k in lean:
        lean[k] = [int(x) if isinstance(x, str) and x.isdigit() else x for x in lean[k]]
    R = compare(c, lean)
    total = sum(d["cases"] for d in R.values())
    res = {
        "schema": "rlt-law-001b/differential/v1",
        "python": platform.python_version(), "seed": SEED,
        "probe_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
        "total_cases": total,
        "domains": R,
        "upstream_golden": (json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
                            if len(sys.argv) > 4 and Path(sys.argv[4]).exists() else None),
        "note": "Runtime differential results; NOT theorem counts.",
    }
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, d in R.items():
        print(f"{k:24s} {d['cases']:5d} {d['classes']}")
    print("total", total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
