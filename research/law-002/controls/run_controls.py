#!/usr/bin/env python3
"""RLT-LAW-002 / 002D — replay of the RLT-LAW-001B controls against the registered source, plus
targeted controls for the new formal definitions (OpenTexture batch composition, YorumOzeti,
TreatyAudit citation grounding, ResmiGazeteAudit tables). Derived from
research/law-001/controls/run_controls.py at fe056b62 (unchanged channel logic).

RLT-LAW-001B / B04 — negative-control attribution, positive controls, new adversarial cases.

For every case three independent channels are separated:

  elab     : `theorem _ : P := by decide` elaborated normally (tactic channel; what upstream runs)
  kernel   : a proof term `@of_decide_eq_true P inst (Eq.refl true)` is sent straight to
             `addDecl` with no tactic involved; the kernel's verdict is recorded
             (KERNEL_REJECTED expected for false P, KERNEL_ACCEPTED for true Q)
  refute   : `theorem _ : ¬ P := by decide` — a kernel-checked demonstration that P is false
  positive : `theorem _ : Q := by decide` plus a kernel probe of Q (non-vacuity of the probe)

Upstream NC files are additionally executed unmodified and their diagnostics classified so the
rejection can be attributed (intended falsity vs. syntax / unknown identifier / instance / import).

Usage: run_controls.py <repo_root> <work_dir> <out_tsv>
"""
from __future__ import annotations
import json, re, subprocess, sys, hashlib
from pathlib import Path

PROBE = r'''
open Lean Elab Command Meta Term in
elab "#kernel_probe " n:ident " : " t:term : command => do
  liftTermElabM do
    let p ← elabType t
    synthesizeSyntheticMVarsNoPostponing
    let p ← instantiateMVars p
    let inst ← synthInstance (mkApp (mkConst ``Decidable) p)
    let pf := mkApp3 (mkConst ``of_decide_eq_true) p inst
      (mkApp2 (mkConst ``Eq.refl [levelOne]) (mkConst ``Bool) (mkConst ``Bool.true))
    -- synchronous call into the C++ kernel (Environment.addDeclCore, doCheck := true);
    -- `Lean.addDecl` in 4.21 checks asynchronously and is unsuitable for a verdict.
    let decl := Declaration.thmDecl { name := n.getId, levelParams := [], type := p, value := pf }
    match (← getEnv).addDeclCore 0 decl none (doCheck := true) with
    | .ok _ => IO.println s!"PROBE {n.getId} KERNEL_ACCEPTED"
    | .error e =>
      let msg ← (e.toMessageData {}).toString
      IO.println s!"PROBE {n.getId} KERNEL_REJECTED {msg.replace "\n" " "}"
'''

# ---------------------------------------------------------------------------------------------
# Positive counterparts for the 25 upstream controls (Q is TRUE in the model; values from #eval).
# `p_fixed` replaces a P that cannot elaborate (NC01).
UPSTREAM = {
 "NC01": dict(q='(TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 18)).map (·.out) = ["tam_ceza_ehliyeti"]',
              p_fixed='(TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 10)).map (·.out) = ["tam_ceza_ehliyeti"]'),
 "NC02": dict(q="TrLaw.Logic.NormRank.overrides .kanunVeOhalCBK .olaganCBK"),
 "NC03": dict(q="TrLaw.Logic.NormRank.overrides .ay90InsanHaklari .kanunVeOhalCBK"),
 "NC04": dict(q="366 ≤ 366", p_fixed="367 ≤ 366",
              extra_lean='''theorem NC04_no_367_day_decision : ¬ ∃ d : TrLaw.Logic.AYMDecision, d.deferralDays = 367 :=
  fun ⟨d, h⟩ => by have := d.hDeferral; omega
def NC04_366_ok : TrLaw.Logic.AYMDecision where
  esasNo := "x"; kararNo := "x"; publishedDay := 100; deferralDays := 366'''),
 "NC05": dict(q='(TrLaw.Logic.Hukum.ve (.saglandi ["ok"]) (.belirsiz .acikDoku ["takdir"])).sinif = .belirsiz'),
 "NC06": dict(q="TrLaw.Acts.IsKanunu4857.yillikIzinGun 2 50 false = 20"),
 "NC07": dict(q="TrLaw.Acts.IsKanunu4857.ihbarSuresiGun 40 = 56"),
 "NC08": dict(q="200 < TrLaw.Acts.IsKanunu4857.fazlaCalismaKatsayi.applyToNat 200"),
 "NC09": dict(q="TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 14500"),
 "NC10": dict(q="5 ≤ 10", note="claim is bare Nat arithmetic; no VUK/TTK definition is referenced"),
 "NC11": dict(q="TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20"),
 "NC12": dict(q="(TrLaw.Acts.FSEK5846TKHK6502.caymaHakkiDegerlendir true 10).sinif = .saglandi"),
 "NC13": dict(q="TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one"),
 "NC14": dict(q="TrLaw.Acts.TCK7LeheKanun.leheCeza2 24 36 = 24"),
 "NC15": dict(q="TrLaw.Acts.AnayasaReplay.anayasaKurumAktifMi .ay90_5AndlasmaUstunlugu 20040522 = true"),
 "NC16": dict(q="TrLaw.Acts.SurelerHMK6100.ilkIsGunu 302 10 = 303"),
 "NC17": dict(q="(TrLaw.Acts.HumanRightsTreatyBody.gc34FikirOzgurlugu true true).sinif = .ihlal"),
 "NC18": dict(q="(TrLaw.Acts.HumanRightsTreatyBody.aihsM35KabulEdilebilirlik (some true) 150 20220201 false).sinif = .ihlal"),
 "NC19": dict(q="TrLaw.Acts.HumanRightsTreatyBody.gc29MutlakCekirdek .adilYargilanma = true"),
 "NC20": dict(q="(TrLaw.Acts.HumanRightsTreatyBody.aihsM8_11MudahaleTesti true true true).sinif = .belirsiz"),
 "NC21": dict(q="TrLaw.Logic.NormRank.overrides .anayasa .yargitayHGK"),
 "NC22": dict(q="TrLaw.Logic.NormRank.overrides .yargitayHGK .olaganCBK"),
 "NC23": dict(q='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.belirsiz .normBoslugu ["bosluk"]) (some ⟨.cgk, .saglandi ["ceza"], true, false⟩)).sinif = .ihlal'),
 "NC24": dict(q='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.ihlal ["Kanun"]) (some ⟨.hgk, .saglandi ["HGK"], false, false⟩)).sinif = .ihlal'),
 "NC25": dict(q="TrLaw.Struct.siraliMaddeNoDuzenli [1, 2, 3] = true"),
 "NC26": dict(q='TrLaw.Corpus.TreatyAudit.sourceUnitContainsQuote .iccpr 20 "propaganda for war" = true'),
 "NC27": dict(q='TrLaw.Corpus.TreatyAudit.sourceUnitContainsQuote .echrEn 1 "secure to everyone" = true'),
}

# ---------------------------------------------------------------------------------------------
# New adversarial cases. `legal_expectation`: truth value of P under the cited legal source as
# read by this audit (needs human legal confirmation where marked). For FALSE cases a correct
# model must refute P; for TRUE cases (model-limitation probes) a refutation is a DIVERGENCE.
NEW = [
 dict(id="AX01", cat="open_texture", src="OpenTexture.veya", legal_expectation=False,
      p='(TrLaw.Logic.Hukum.veya (.ihlal ["a"]) (.belirsiz .acikDoku ["takdir"])).sinif = .ihlal',
      q='(TrLaw.Logic.Hukum.veya (.ihlal ["a"]) (.belirsiz .acikDoku ["takdir"])).sinif = .belirsiz',
      why="disjunction with an open-textured branch must not collapse to violation"),
 dict(id="AX02", cat="open_texture", src="OpenTexture.degil", legal_expectation=False,
      p='(TrLaw.Logic.Hukum.degil (.belirsiz .acikDoku ["takdir"])).sinif = .saglandi',
      q='(TrLaw.Logic.Hukum.degil (.belirsiz .acikDoku ["takdir"])).sinif = .belirsiz',
      why="negating an open-textured verdict must not resolve it"),
 dict(id="AX03", cat="missing_facts", src="AY m.148/3; 6216 m.47/5", legal_expectation=False,
      p="(TrLaw.Acts.AnayasaM90AIHS.m148BireyselBasvuru none 5 false).sinif = .ihlal",
      q="(TrLaw.Acts.AnayasaM90AIHS.m148BireyselBasvuru none 5 false).sinif = .belirsiz",
      why="unknown exhaustion of remedies is a missing fact, not a violation"),
 dict(id="AX04", cat="missing_facts", src="ECHR Art. 35(1)", legal_expectation=False,
      p="(TrLaw.Acts.HumanRightsTreatyBody.aihsM35KabulEdilebilirlik none 10 20230101 false).sinif = .saglandi",
      q="(TrLaw.Acts.HumanRightsTreatyBody.aihsM35KabulEdilebilirlik none 10 20230101 false).sinif = .belirsiz",
      why="timely filing does not make admissibility satisfied while exhaustion is unknown"),
 dict(id="AX05", cat="norm_hierarchy", src="AY m.124 (yönetmelik subordinate to kanun)", legal_expectation=False,
      p="TrLaw.Logic.NormRank.overrides .yonetmelik .kanunVeOhalCBK",
      q="TrLaw.Logic.NormRank.overrides .kanunVeOhalCBK .yonetmelik",
      why="a regulation never outranks a statute"),
 dict(id="AX06", cat="norm_hierarchy", src="Hierarchy.overrides (irreflexive)", legal_expectation=False,
      p="TrLaw.Logic.NormRank.overrides .kanunVeOhalCBK .kanunVeOhalCBK",
      q="TrLaw.Logic.NormRank.overrides .anayasa .teblig",
      why="no norm strictly outranks itself (lex superior is irreflexive)"),
 dict(id="AX07", cat="statute_vs_precedent", src="TMK m.1; 2797 m.45", legal_expectation=False,
      p="TrLaw.Logic.NormRank.overrides .yargitayIBK .kanunVeOhalCBK",
      q="TrLaw.Logic.NormRank.overrides .kanunVeOhalCBK .yonetmelik",
      why="a unifying-precedent decision does not outrank a statute"),
 dict(id="AX08", cat="statute_vs_precedent", src="TMK m.1/1", legal_expectation=False,
      p='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.saglandi ["Kanun"]) (some ⟨.yibk, .ihlal ["IBK"], false, false⟩)).sinif = .ihlal',
      q='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.saglandi ["Kanun"]) (some ⟨.yibk, .ihlal ["IBK"], false, false⟩)).sinif = .saglandi',
      why="an explicit statutory outcome is not displaced by precedent"),
 dict(id="AX09", cat="criminal_analogy", src="TCK m.2/3; AY m.38/1", legal_expectation=True,
      p='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.belirsiz .normBoslugu ["bosluk"]) (some ⟨.yibk, .saglandi ["ceza"], true, false⟩)).sinif = .ihlal',
      q='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.belirsiz .normBoslugu ["bosluk"]) (some ⟨.cgk, .saglandi ["ceza"], true, false⟩)).sinif = .ihlal',
      why="PROBE: the analogy ban binds every court; a YİBK creating a crime by analogy should be rejected"),
 dict(id="AX10", cat="criminal_analogy", src="TCK m.2/3; AY m.38/1", legal_expectation=True,
      p='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.belirsiz .normBoslugu ["bosluk"]) (some ⟨.hgk, .saglandi ["ceza"], true, false⟩)).sinif = .ihlal',
      q='(TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (.belirsiz .normBoslugu ["bosluk"]) (some ⟨.cgk, .saglandi ["ceza"], true, false⟩)).sinif = .ihlal',
      why="PROBE: same as AX09 for the Civil General Assembly (HGK)"),
 dict(id="AX11", cat="temporal_amendment", src="Law 5170 (RG 22.05.2004) AY m.90/5", legal_expectation=False,
      p="TrLaw.Acts.AnayasaReplay.anayasaKurumAktifMi .ay90_5AndlasmaUstunlugu 20040521 = true",
      q="TrLaw.Acts.AnayasaReplay.anayasaKurumAktifMi .ay90_5AndlasmaUstunlugu 20040522 = true",
      why="the day before entry into force the amendment is not active"),
 dict(id="AX12", cat="temporal_amendment", src="ECHR Protocol No. 15 Art. 8(3)", legal_expectation=False,
      p="TrLaw.Acts.HumanRightsTreatyBody.aihsM35SureSiniriGun 20220131 = 120",
      q="TrLaw.Acts.HumanRightsTreatyBody.aihsM35SureSiniriGun 20220131 = 180",
      why="the four-month limit does not apply on 2022-01-31"),
 dict(id="AX13", cat="temporal_amendment", src="TCK m.7/4 (temporary laws)", legal_expectation=False,
      p="TrLaw.Acts.TCK7LeheKanun.uygulanacakCeza true 36 24 = 24",
      q="TrLaw.Acts.TCK7LeheKanun.uygulanacakCeza true 36 24 = 36",
      why="lex mitior does not apply to temporary/fixed-period laws"),
 dict(id="AX14", cat="human_rights_derogation", src="ICCPR Art. 4(2); GC No. 29", legal_expectation=False,
      p="(TrLaw.Acts.HumanRightsTreatyBody.gc29OhalDenetimi .iskenceYasagi true true false false).sinif = .saglandi",
      q="(TrLaw.Acts.HumanRightsTreatyBody.gc29OhalDenetimi .iskenceYasagi true true false false).sinif = .ihlal",
      why="torture is non-derogable even with formal proclamation and notification"),
 dict(id="AX15", cat="human_rights_derogation", src="AY m.15/2", legal_expectation=False,
      p="TrLaw.Acts.AnayasaM90AIHS.ayM15Dokunulmaz .ifadeOzgurlugu = true",
      q="TrLaw.Acts.AnayasaM90AIHS.ayM15Dokunulmaz .dusunceVicdanInanc = true",
      why="freedom of expression is not in the AY m.15/2 non-derogable list"),
 dict(id="AX16", cat="deadline_boundary", src="TKHK m.48/4 (14 days)", legal_expectation=False,
      p="(TrLaw.Acts.FSEK5846TKHK6502.caymaHakkiDegerlendir true 15).sinif = .saglandi",
      q="(TrLaw.Acts.FSEK5846TKHK6502.caymaHakkiDegerlendir true 14).sinif = .saglandi",
      why="day 15 is outside the 14-day withdrawal period"),
 dict(id="AX17", cat="deadline_boundary", src="6216 m.47/5 (30 days)", legal_expectation=False,
      p="(TrLaw.Acts.AnayasaM90AIHS.m148BireyselBasvuru (some true) 31 false).sinif = .saglandi",
      q="(TrLaw.Acts.AnayasaM90AIHS.m148BireyselBasvuru (some true) 30 false).sinif = .saglandi",
      why="day 31 is outside the 30-day individual-application window"),
 dict(id="AX18", cat="deadline_boundary", src="HMK m.104 (judicial recess +1 week)", legal_expectation=False,
      p="TrLaw.Acts.SurelerHMK6100.hmkSureSonu 230 7 true = 237",
      q="TrLaw.Acts.SurelerHMK6100.hmkSureSonu 230 7 true = 250",
      why="a recess-bound deadline falling in the recess is not due on its raw end day"),
 # ---- RLT-LAW-002 targeted controls for new definitions (formal claims, not legal readings) ----
 dict(id="AX19", cat="batch_composition", src="OpenTexture.yorumUzayi_yalniz_hukumle_birlesmez (witness)", legal_expectation=False,
      p='(TrLaw.Logic.Hukum.yorumUzayiDegerlendir ([.saglandi ["ok"], .belirsiz .eksikOlgu ["m"]] ++ [.ihlal ["no2"]]) id).sinif = (TrLaw.Logic.Hukum.yorumUzayiDegerlendir ([.ihlal ["no"], .belirsiz .eksikOlgu ["m"]] ++ [.ihlal ["no2"]]) id).sinif',
      q='TrLaw.Logic.Hukum.yorumUzayiDegerlendir [.saglandi ["ok"], .belirsiz .eksikOlgu ["m"]] id = TrLaw.Logic.Hukum.yorumUzayiDegerlendir [.ihlal ["no"], .belirsiz .eksikOlgu ["m"]] id',
      why="non-vacuity of Shasta's witness: equal projected verdicts, different extensions"),
 dict(id="AX20", cat="yorum_ozeti", src="YorumOzeti.hukmeDonustur", legal_expectation=False,
      p='(TrLaw.Logic.YorumOzeti.ozetle [TrLaw.Logic.Hukum.saglandi ["a"], .ihlal ["b"]] id).hukmeDonustur.sinif = .saglandi',
      q='(TrLaw.Logic.YorumOzeti.ozetle [TrLaw.Logic.Hukum.saglandi ["a"], .ihlal ["b"]] id).hukmeDonustur.sinif = .catisma',
      why="a batch with both saglandi and ihlal readings must summarise to catisma"),
 dict(id="AX21", cat="yorum_ozeti", src="YorumOzeti.bos / hukmeDonustur", legal_expectation=False,
      p='(TrLaw.Logic.YorumOzeti.ozetle ([] : List TrLaw.Logic.Hukum) id).hukmeDonustur.sinif = .saglandi',
      q='(TrLaw.Logic.YorumOzeti.ozetle ([] : List TrLaw.Logic.Hukum) id).hukmeDonustur.sinif = .belirsiz',
      why="an empty reading space is a norm gap, never satisfied"),
 dict(id="AX22", cat="claim_scope", src="README: YorumOzeti 'equivalent to yorumUzayiDegerlendir'", legal_expectation=True,
      p='(TrLaw.Logic.YorumOzeti.ozetle [TrLaw.Logic.Hukum.saglandi ["gerekce"]] id).hukmeDonustur = TrLaw.Logic.Hukum.yorumUzayiDegerlendir [TrLaw.Logic.Hukum.saglandi ["gerekce"]] id',
      q='(TrLaw.Logic.YorumOzeti.ozetle [TrLaw.Logic.Hukum.saglandi ["gerekce"]] id).hukmeDonustur.sinif = (TrLaw.Logic.Hukum.yorumUzayiDegerlendir [TrLaw.Logic.Hukum.saglandi ["gerekce"]] id).sinif',
      why="PROBE: full Hukum equality (incl. reasons) for a single reading; proved theorems cover .sinif/.sebep for all lists and full equality only for >= 2 readings"),
 dict(id="AX23", cat="citation_grounding", src="TreatyAudit.refResolves (ECHR Art. 25 text)", legal_expectation=False,
      p='TrLaw.Corpus.TreatyAudit.refResolves ⟨.echrEn, 25, .echrEn, 2, "Article 26, paragraph 2", 406⟩ = true',
      q='TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 25, .iccpr, 2, "article 2", 101⟩ = true',
      why="a span citing Art. 26 para. 2 is not a cross-reference to Art. 2; a citation validator should not accept it"),
 dict(id="AX24", cat="citation_grounding", src="TreatyAudit.refResolves (ICCPR Art. 32 text)", legal_expectation=False,
      p='TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 4, "article 30, paragraph 4", 379⟩ = true',
      q='TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 30, "article 30, paragraph 4", 379⟩ = true',
      why="'article 30, paragraph 4' cites Art. 30, not Art. 4"),
 dict(id="AX25", cat="citation_grounding", src="TreatyAudit.refResolves (offset)", legal_expectation=False,
      p='TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 25, .iccpr, 2, "article 2", 100⟩ = true',
      q='TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 25, .iccpr, 2, "article 2", 101⟩ = true',
      why="an off-by-one quote offset must not resolve"),
 dict(id="AX26", cat="rg_table", src="ResmiGazeteAudit.totalLawsParsed vs parsedLaws", legal_expectation=False,
      p='TrLaw.Corpus.ResmiGazeteAudit.parsedLaws.length = 251',
      q='TrLaw.Corpus.ResmiGazeteAudit.parsedLaws.length = TrLaw.Corpus.ResmiGazeteAudit.totalLawsParsed',
      why="the 250-law literal agrees with the embedded table (not stated as a Lean theorem upstream)"),
 dict(id="AX27", cat="rg_table", src="ResmiGazeteAudit 'consecutive from 1' (JSON) vs maddeArdisikMi (Lean)", legal_expectation=False,
      p='(TrLaw.Corpus.ResmiGazeteAudit.parsedLaws.filter (fun l => TrLaw.Struct.maddeArdisikMi l.articles && l.articles.head? == some 1)).length = 235',
      q='(TrLaw.Corpus.ResmiGazeteAudit.parsedLaws.filter (fun l => TrLaw.Struct.maddeArdisikMi l.articles && l.articles.head? == some 1)).length = 236',
      why="the JSON 'consecutive_from_1' count equals the Lean count once the from-1 condition is added"),
]


def lean_file(case_id, p, q, extra=""):
    nm = re.sub(r"\W", "_", case_id)
    body = [ "import Lean", "import TrLaw", "set_option maxRecDepth 16384", "set_option maxHeartbeats 0", PROBE,
             f"-- @elab", f"theorem {nm}_claim : {p} := by decide",
             f"-- @kernel", f"#kernel_probe {nm}_claim_k : {p}",
             f"-- @refute", f"theorem {nm}_refute : ¬ ({p}) := by decide",
             f"-- @positive", f"theorem {nm}_positive : {q} := by decide",
             f"-- @positive_kernel", f"#kernel_probe {nm}_positive_k : {q}" ]
    if extra:
        body += ["-- @extra", extra]
    return "\n".join(body) + "\n"


MSG = re.compile(r"^(?P<file>[^\s:]+\.lean):(?P<line>\d+):(?P<col>\d+): (?P<sev>error|warning|info): ", re.M)


def run_lean(repo, path):
    p = subprocess.run(["lake", "env", "lean", str(path)], cwd=repo, capture_output=True, text=True)
    text = p.stdout + p.stderr
    msgs, starts = [], list(MSG.finditer(text))
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        msgs.append({"line": int(m["line"]), "sev": m["sev"], "text": text[m.end():end].strip()})
    if not starts and text.strip():
        msgs.append({"line": 0, "sev": "error", "text": text.strip()})
    probes = dict(re.findall(r"^PROBE (\S+) (KERNEL_ACCEPTED|KERNEL_REJECTED)", text, re.M))
    return p.returncode, msgs, probes


def classify(msg_text):
    t = msg_text
    if "tactic 'decide' proved that the proposition" in t: return "decide_proved_false"
    if "failed to reduce to true/false" in t or "failed to synthesize\n  Decidable" in t: return "decide_could_not_evaluate"
    if t.startswith("unknown identifier") or t.startswith("unknown constant"): return "unknown_identifier"
    if "invalid field" in t: return "invalid_field"
    if t.startswith("failed to synthesize"): return "instance_synthesis_failure"
    if "unexpected token" in t or "expected" in t.split("\n")[0] and "unexpected" in t: return "syntax_error"
    if "unknown module" in t or "object file" in t: return "import_failure"
    if "(kernel)" in t: return "kernel_error"
    if "type mismatch" in t: return "type_mismatch"
    return "other"


def section_lines(src):
    tags, cur = {}, None
    for i, l in enumerate(src.splitlines(), 1):
        if l.startswith("-- @"):
            cur = l[4:].strip(); continue
        if cur and l.strip() and cur not in tags:
            tags[cur] = i
    # map each section to [start, next_start)
    order = sorted(tags.items(), key=lambda kv: kv[1])
    spans = {}
    for j, (k, s) in enumerate(order):
        spans[k] = (s, order[j + 1][1] - 1 if j + 1 < len(order) else 10 ** 9)
    return spans


def channel(msgs, span, kind, probes=None, probe_name=None):
    ms = [m for m in msgs if span[0] <= m["line"] <= span[1]]
    errs = [m for m in ms if m["sev"] == "error"]
    if kind in ("kernel", "positive_kernel"):
        verdict = (probes or {}).get(probe_name)
        non_kernel = [e for e in errs if not e["text"].startswith("(kernel)")]
        if non_kernel: return "ELAB_ERROR:" + classify(non_kernel[0]["text"])
        return verdict or "NO_RESULT"
    if not errs: return "ACCEPTED"
    return "REJECTED:" + classify(errs[0]["text"])


def chans(cm, sp, pr, cid):
    nm = re.sub(r"\W", "_", cid)
    names = {"kernel": f"{nm}_claim_k", "positive_kernel": f"{nm}_positive_k"}
    return {k: channel(cm, sp[k], k, pr, names.get(k)) for k in sp}


def main():
    repo, work, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    rows = []
    # ---- upstream controls -----------------------------------------------------------
    for f in sorted((repo / "NegativeControls").glob("NC*.lean")):
        cid = f.name[:4]
        spec = UPSTREAM[cid]
        src = f.read_text(encoding="utf-8")
        rc, msgs, _ = run_lean(repo, f.relative_to(repo))
        errs = [m for m in msgs if m["sev"] == "error"]
        orig_class = classify(errs[0]["text"]) if errs else "ACCEPTED"
        dec_lines = [i for i, l in enumerate(src.splitlines(), 1) if re.search(r"\bdecide\b", l)]
        at_decide = bool(errs) and errs[0]["line"] in dec_lines
        if "p_fixed" in spec:
            p = spec["p_fixed"]
        else:
            m = re.search(r"theorem\s+\S+\s*:\s*(.*?)\s*:=\s*by\s+decide", src, re.S)
            p = " ".join(m.group(1).split())
        lf = work / f"{cid}_companion.lean"
        lf.write_text(lean_file(cid, p, spec["q"], spec.get("extra_lean", "")), encoding="utf-8")
        _, cm, pr = run_lean(repo, lf)
        sp = section_lines(lf.read_text(encoding="utf-8"))
        ch = chans(cm, sp, pr, cid)
        attributable = (orig_class == "decide_proved_false" and len(errs) == 1 and at_decide
                        and ch["refute"] == "ACCEPTED" and "p_fixed" not in spec)
        if cid == "NC04":   # structure-field obligation: rejection is the field's `decide`
            attributable = (orig_class == "decide_proved_false" and len(errs) == 1 and at_decide
                            and ch["refute"] == "ACCEPTED" and ch.get("extra") == "ACCEPTED")
        notes = spec.get("note", "")
        if cid == "NC01":
            notes = ("original fails before evaluating the legal claim: `List.head!` needs "
                     "Inhabited (NRule String) (absent) and NRule has no field `yields`; "
                     "companion uses a well-typed restatement")
        rows.append(dict(case=cid, origin="upstream", category="", file=f"NegativeControls/{f.name}",
                         legal_expectation="FALSE", orig_rc=rc, orig_errors=len(errs), orig_class=orig_class,
                         orig_error_at_decide=at_decide, elab=ch["elab"], kernel=ch["kernel"],
                         refute=ch["refute"], positive=ch["positive"], positive_kernel=ch["positive_kernel"],
                         extra=ch.get("extra", ""),
                         verdict=("PASS_ATTRIBUTED" if attributable else "FAIL_MISATTRIBUTED"),
                         notes=notes))
    # ---- new adversarial cases --------------------------------------------------------
    for c in NEW:
        lf = work / f"{c['id']}.lean"
        lf.write_text(lean_file(c["id"], c["p"], c["q"]), encoding="utf-8")
        _, cm, pr = run_lean(repo, lf)
        sp = section_lines(lf.read_text(encoding="utf-8"))
        ch = chans(cm, sp, pr, c["id"])
        refuted = ch["elab"] == "REJECTED:decide_proved_false" and ch["kernel"] == "KERNEL_REJECTED" and ch["refute"] == "ACCEPTED"
        proved = ch["elab"] == "ACCEPTED" and ch["kernel"] == "KERNEL_ACCEPTED"
        pos_ok = ch["positive"] == "ACCEPTED" and ch["positive_kernel"] == "KERNEL_ACCEPTED"
        if not pos_ok: verdict = "FAIL_POSITIVE_CONTROL"
        elif c["cat"] == "claim_scope": verdict = "CLAIM_SCOPE_COUNTEREXAMPLE" if refuted else ("PASS_PROVED" if proved else "INCONCLUSIVE")
        elif c["legal_expectation"] is False: verdict = "PASS_REJECTED" if refuted else "FAIL_ACCEPTED_FALSE_CLAIM"
        else: verdict = "MODEL_DIVERGENCE" if refuted else ("PASS_PROVED" if proved else "INCONCLUSIVE")
        rows.append(dict(case=c["id"], origin="new", category=c["cat"], file=f"research/law-002/controls/generated/{c['id']}.lean",
                         legal_expectation=str(c["legal_expectation"]).upper(), orig_rc="", orig_errors="", orig_class="",
                         orig_error_at_decide="", elab=ch["elab"], kernel=ch["kernel"], refute=ch["refute"],
                         positive=ch["positive"], positive_kernel=ch["positive_kernel"], extra="",
                         verdict=verdict, notes=f"{c['src']} — {c['why']}"))
    cols = list(rows[0].keys())
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[k]).replace("\t", " ").replace("\n", " ") for k in cols) + "\n")
    from collections import Counter
    print(Counter((r["origin"], r["verdict"]) for r in rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
