# B07 — Semantic correspondence pilot

Scope: one representative theorem (plus directly related declarations) from each of five domains.
Elaborated statements are copied from `theorem_inventory.json` (Lean 4.21.0 environment, pinned commit
`f4612836`). Statutory excerpts are taken from `data/source_anchors.json` where an anchor exists,
otherwise from a consolidated copy of the official text located during B06 (marked). English
renderings are the auditor's informal translations, **not authoritative**.

**Status of every entry: AUDITOR ANALYSIS — requires review by a qualified Turkish-law expert.**
Nothing here is legal advice, and no entry asserts that a legal interpretation is settled.

Common observation for all five entries: the statutory text stored in `alinti` fields is never read by any
definition or theorem (B06). Correspondence between text and proposition is therefore carried entirely by
the author's choice of definitions, which is what this pilot examines.

---

## P1 — Constitutional norm hierarchy

**Theorem.** `TrLaw.Acts.Anayasa1982.anayasa_m11_over_kanun` (axiom-free)

1. **Legal-language excerpt** (AY m.11, anchor #0): "Anayasa hükümleri, yasama, yürütme ve yargı
   organlarını, idare makamlarını ve diğer kuruluş ve kişileri bağlayan temel hukuk kurallarıdır."
2. **Translation.** "The provisions of the Constitution are fundamental legal rules binding upon the
   legislative, executive and judicial organs, administrative authorities and other institutions and
   individuals."
3. **Formal definitions.** `NormRank` (9 constructors); `level : NormRank → Nat` with
   `anayasa ↦ 5, ay90InsanHaklari ↦ 4, kanunVeOhalCBK ↦ 3, yargitayIBK/HGK/CGK ↦ 3, olaganCBK ↦ 2,
   yonetmelik ↦ 1, teblig ↦ 0`; `overrides a b := b.level < a.level`.
4. **Elaborated statement.** `TrLaw.Logic.NormRank.anayasa.overrides TrLaw.Logic.NormRank.kanunVeOhalCBK`
5. **What the proof establishes.** `decide` evaluates `3 < 5`. The theorem certifies a property of the
   author-chosen numbering; it is equivalent to `level kanunVeOhalCBK < level anayasa`.
6. **Assumptions / excluded circumstances.** A single total numeric order; statutes and state-of-emergency
   decrees merged into one tier; no notion of the *competent organ* or of the *effect* of a conflict.
7. **Correspondence limitations.** AY m.11 states supremacy and binding force; it does not define a rank
   function, and the theorem says nothing about the consequences of conflict. In Turkish law a statute that
   conflicts with the Constitution remains applicable until annulled by the Constitutional Court
   (AY m.152–153); `overrides` encodes none of this. AY m.90/5 gives fundamental-rights treaties priority
   *in a conflict with statutes on fundamental rights*; the model places `ay90InsanHaklari` strictly above
   every statute for all purposes.
8. **Counterexamples to stronger readings.**
   - "Lean proves a court may disregard an unconstitutional statute": not established; the model has no
     court, no procedure and no annulment effect, and the stronger claim is contrary to the AY m.152 referral
     procedure (auditor's reading).
   - "Lean proves any human-rights treaty outranks any statute": the model proves `level 3 < level 4`, a
     wider claim than the conflict rule in AY m.90/5.
   - Related declarations `yibk_overrides_cbk`, `hgk_overrides_cbk`, `cgk_overrides_cbk` and
     `yibk_hgk_cgk_kanun_ile_es_basamakta` place Court of Cassation decisions on the statutory tier and above
     Presidential decrees; whether court decisions belong in a hierarchy of *norms* at all is a doctrinal
     question the model decides by stipulation.

## P2 — OpenTexture

**Theorem.** `TrLaw.Logic.Hukum.belirsiz_asla_ihlal_degil` (axiom-free)

1. **Legal-language excerpt.** No anchor. The model's own comments cite TMK m.4 (judicial discretion),
   TMK m.2 (good faith), İşK m.24–25 (just cause), AY m.13 (proportionality).
2. **Translation.** n/a.
3. **Formal definitions.** `Hukum := saglandi gs | ihlal gs | belirsiz (s : BelirsizlikSebebi) gs | catisma gs`;
   `sinif : Hukum → HukumSinifi` maps each constructor to its tag.
4. **Elaborated statement.** `∀ (s : TrLaw.Logic.BelirsizlikSebebi) (gs : List String), (TrLaw.Logic.Hukum.belirsiz s gs).sinif ≠ TrLaw.Logic.HukumSinifi.ihlal`
5. **What the proof establishes.** Constructor distinctness of an inductive type: a value built with
   `belirsiz` is not tagged `ihlal`. It is a property of the data representation.
6. **Assumptions.** Whether a legal question is open-textured is decided *outside* the theorem, by the
   author of each evaluator function, typically through a `Bool` argument (e.g. `olcululukTakdiri`).
7. **Correspondence limitations.** The theorem cannot establish that any legal standard is open-textured,
   or that an open-textured standard can never ground a violation. Combinators propagate `ihlal` past
   `belirsiz`: `ve (ihlal _) (belirsiz _ _)` is `ihlal` (golden vector `ot_02`).
8. **Counterexamples to stronger readings.**
   - "Lean proves just-cause disputes never yield a violation": refuted inside the model by
     `Hukum.ve (.ihlal …) (.belirsiz .acikDoku …)` whose class is `ihlal`.
   - Adversarial controls AX01/AX02 (B04) confirm the intended *weaker* properties: open texture is
     preserved under `veya` with `ihlal` and under `degil`.

## P3 — HumanRightsTreatyBody (derogation)

**Theorem.** `TrLaw.Acts.HumanRightsTreatyBody.gc29_mutlak_hak_asla_askiya_alinamaz` (axioms: propext)

1. **Legal-language excerpt** (UN HRC General Comment No. 29 para. 11, anchor #28; English original).
   Short excerpt: "States parties may in no circumstances invoke article 4 of the Covenant as justification
   for acting in violation of humanitarian law or peremptory norms…" (first clause; truncated by the auditor).
2. **Translation.** Original is English.
3. **Formal definitions.** `gc29MutlakCekirdek : TemelHak → Bool` returns `true` for life, torture,
   slavery, non-retroactivity, thought/conscience/religion **and `adilYargilanma` (fair trial)**;
   `gc29OhalDenetimi h resmiIlan bmBildirimi ayrimcilikVar olcululukTakdiri : Hukum` returns `ihlal`
   whenever `gc29MutlakCekirdek h`.
4. **Elaborated statement.** `∀ (h : TrLaw.Acts.AnayasaM90AIHS.TemelHak), TrLaw.Acts.HumanRightsTreatyBody.gc29MutlakCekirdek h = true → ∀ (r b a o : Bool), (TrLaw.Acts.HumanRightsTreatyBody.gc29OhalDenetimi h r b a o).sinif = TrLaw.Logic.HukumSinifi.ihlal`
5. **What the proof establishes.** The first `if` branch of `gc29OhalDenetimi` is taken whenever its
   guard holds.
6. **Assumptions / excluded circumstances.** A right is an atomic label; a measure "concerning" a right is
   identified with a derogation from it; no element-level scope (e.g. which fair-trial guarantees).
7. **Correspondence limitations.** GC No. 29 (paras 11, 15–16) treats *certain elements* of fair trial as
   non-derogable rather than the whole of ICCPR Art. 14; the model marks the entire right non-derogable, so
   every emergency measure touching any fair-trial guarantee is a violation. AY m.15/2 (Turkey) has a
   different list (anchor #1); the model keeps three lists (`ayM15Dokunulmaz`, `aihsM15Dokunulmaz`,
   `iccprM4Dokunulmaz`) but this theorem uses only the widest. Requires human-rights-law review.
8. **Counterexamples to stronger readings.**
   - "Lean proves any state-of-emergency limitation of fair-trial rights violates the ICCPR": the stronger
     claim exceeds GC No. 29 (auditor's reading); the model proves it only because `adilYargilanma` was
     placed in the absolute core.
   - Control AX15 confirms freedom of expression is *not* in the AY m.15/2 core of the model, as expected.

## P4 — Judicial precedent vs explicit statute

**Theorem.** `TrLaw.Acts.YargitayIctihatTMK1.acik_kanun_ihlal_ictihatla_bozulamaz` (axiom-free)

1. **Legal-language excerpt** (TMK m.1/1–2, consolidated official text, B06 spot check):
   "Kanun, sözüyle ve özüyle değindiği bütün konularda uygulanır. Kanunda uygulanabilir bir hüküm yoksa
   hâkim, örf ve âdet hukukuna göre, bu da yoksa kendisi kanun koyucu olsaydı nasıl bir kural koyacak
   idiyse ona göre karar verir." (The repository's anchor #34 for TMK m.1 is a paraphrase, not this text.)
2. **Translation.** "The law applies to all matters to which it relates in letter or spirit. Where no
   applicable provision exists, the judge decides according to customary law and, failing that, by the rule
   the judge would make as legislator."
3. **Formal definitions.** `kanunBosluguDoldur (kanunSonucu : Hukum) (ictihat : Option IctihatKarari)`
   returns the precedent's `sonuc` only when `kanunSonucu = belirsiz normBoslugu _`; otherwise returns
   `kanunSonucu` unchanged.
4. **Elaborated statement.** `∀ (gs : List String) (ict : Option TrLaw.Acts.YargitayIctihatTMK1.IctihatKarari), TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (TrLaw.Logic.Hukum.ihlal gs) ict = TrLaw.Logic.Hukum.ihlal gs`
5. **What the proof establishes.** The catch-all match arm returns its argument.
6. **Assumptions.** The "statutory outcome" is supplied as an input already determined independently of
   precedent; precedent is modelled solely as a gap-filler.
7. **Correspondence limitations.** Unifying decisions (YİBK, 2797 m.45/5) bind courts on the
   *interpretation* of statutes, i.e. they can fix what the explicit statutory outcome is. The model's input
   format cannot express that. The theorem is faithful to TMK m.1/1 only under the stated assumption.
8. **Counterexamples to stronger readings.**
   - "Lean proves precedent never affects statutory outcomes": not established; YİBK binding
     interpretation is outside the model's input space.
   - B04 controls AX07/AX08 and NC24 behave as intended (precedent neither outranks nor displaces an
     explicit statutory outcome).

## P5 — Criminal-law prohibition of analogy

**Theorem.** `TrLaw.Acts.YargitayIctihatTMK1.cgk_kiyasla_yeni_suc_ihdas_edemez` (axiom-free)

1. **Legal-language excerpt** (TCK m.2/3, consolidated official text, B06 spot check):
   "Kanunların suç ve ceza içeren hükümlerinin uygulanmasında kıyas yapılamaz. Suç ve ceza içeren
   hükümler, kıyasa yol açacak biçimde geniş yorumlanamaz." Also AY m.38/1 (anchor #23).
2. **Translation.** "Analogy may not be applied in applying provisions of laws containing crimes and
   penalties. Such provisions may not be interpreted so broadly as to amount to analogy."
3. **Formal definitions.** `IctihatKarari := ⟨tur, sonuc, yeniSucVeyaCezaIhdas : Bool, direnmeKarariMi⟩`;
   in `kanunBosluguDoldur`, the guard is `k.tur == .cgk && k.yeniSucVeyaCezaIhdas`.
4. **Elaborated statement.** `∀ (gs : List String) (h : TrLaw.Logic.Hukum) (d : Bool), (TrLaw.Acts.YargitayIctihatTMK1.kanunBosluguDoldur (TrLaw.Logic.Hukum.belirsiz TrLaw.Logic.BelirsizlikSebebi.normBoslugu gs) (some { tur := TrLaw.Acts.YargitayIctihatTMK1.IctihatTuru.cgk, sonuc := h, yeniSucVeyaCezaIhdas := true, direnmeKarariMi := d })).sinif = TrLaw.Logic.HukumSinifi.ihlal`
5. **What the proof establishes.** `rfl`: the guard is true for `tur = cgk, flag = true`.
6. **Assumptions.** Whether a reasoning step *is* analogy (as opposed to permissible interpretation) is a
   Boolean input supplied by the user; that classification — the substance of TCK m.2/3 sentence 2 — is not
   modelled.
7. **Correspondence limitations.** The statutory prohibition binds every court applying criminal law; the
   model applies it only to the Criminal General Assembly. **Model divergence (B04 AX09, AX10):** with
   `tur = yibk` or `tur = hgk` and `yeniSucVeyaCezaIhdas = true`, the model returns the precedent's
   `saglandi` outcome instead of `ihlal`; this is kernel-checked (`¬ P` proved, forged proof of `P` rejected).
8. **Counterexamples to stronger readings.**
   - "Lean proves Turkish case law can never create crimes by analogy": refuted inside the model by AX09
     (YİBK) and AX10 (HGK).
   - "Lean decides whether a given interpretation is analogy": not established; it is an input flag.

---

### Summary for reviewers

| Pilot | Proof technique | Establishes | Main gap to legal meaning |
|---|---|---|---|
| P1 | `decide` on Nat | author's numbering is ordered | no conflict consequences; m.90/5 widened |
| P2 | constructor distinctness | data-type tag property | open-texture classification is an input |
| P3 | `simp` on first `if` branch | guard ⇒ branch | whole fair-trial right treated as non-derogable |
| P4 | match fall-through | pass-through of supplied outcome | binding interpretation by YİBK not expressible |
| P5 | `rfl` | guard for CGK only | YİBK/HGK analogy not caught (divergence) |
