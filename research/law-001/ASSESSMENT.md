# RLT-LAW-001B — Independent Computational Law Verification of `lean-tr-law`

| | |
|---|---|
| Repository | https://github.com/thinkthoughts/lean-tr-law (fork of https://github.com/pCwOrM/lean-tr-law) |
| Branch | `rlt-law-001` |
| Pinned source commit | `f4612836a857dbeb182e958987fbe898bc8335a9` (package 0.3.3) |
| Toolchain | `leanprover/lean4:v4.21.0` (commit 6741444a63ee, Release) — not upgraded |
| Python | 3.10.12 for the recorded replay (also run under 3.13.18) |
| Date | 2026-12-11 |
| Replay | `PYTHON=python3.10 research/law-001/replay.sh --check` |

All research artifacts live under `research/law-001/`. No upstream tracked file was modified (B08 preservation
gate). Runtime test results are reported separately from theorem counts throughout.

## Gate summary

| Gate | Sub-gate | Status | Evidence |
|---|---|---|---|
| S0 | Library build, evaluator build, `TrLaw/Verify.lean` replay | **PASS** | `replay.sh` S1; `raw/upstream_verify.out` (393 lines) |
| B01 | Environment-derived inventory reconciles announced counts | **PASS** | `theorem_inventory.json` |
| B01 | Upstream documentation consistent with environment | **FAIL** | WHAT_LEAN_PROVES.md states 249 + 75 = 324; catalog line numbers wrong for 396/396 |
| B02 | Independent exhaustive axiom gate (396 theorems) | **PASS** | `axiom_inventory.json` |
| B02 | Upstream `Verify.lean` coverage | **FAIL** | 393 reports, 392 distinct, 1 duplicate, 4 theorems never reported |
| B03.1 | Lean elaboration + kernel acceptance (`lake build`) | **PASS** | S1 |
| B03.2 | Re-checking compiled declarations (lean4checker v4.21.0, per-module and `--fresh`) | **PASS** | `raw/kernel/layer2.txt`; forged-theorem canary rejected |
| B03.3 | Separately implemented kernel (nanoda, Rust) over the whole library | **BLOCKED** | pinned nanoda accepts 363/394 public theorems; 31 rejected for a String-literal representation incompatibility |
| B04 | 25 upstream negative controls attributable to the intended false proposition | **FAIL** | 24/25; NC01 fails for an unrelated elaboration error |
| B04 | Kernel rejection separated from tactic failure; counterexamples; positive controls | **PASS** | 43/43 false claims kernel-rejected via direct `addDecl`; 43/43 `¬P` proved; 43/43 positive controls accepted by tactic and kernel |
| B04 | ≥10 new adversarial cases | **PASS** (18 cases) | 16 rejected as intended; **2 model divergences** (criminal analogy) |
| B05 | Upstream 365 golden vectors replayed read-only | **PASS** | `differential/golden_audit.json` |
| B05 | Golden vectors independent of the implementation under test | **FAIL** | 103 literal expectations, shared formulas/calendars (see F7) |
| B05 | Independent oracle — exact arithmetic & thresholds (İşK m.53, TCK m.31, TMK tenkis) | **PASS** | 1,251 cases; only exact-vs-floor rounding differences |
| B05 | Independent oracle — temporal applicability & calendar (TBK cap, KDV, HMK, ECHR, TKHK) | **FAIL** | 2,080 divergent cases (see F8) |
| B06 | Integrity of stored source text (SHA-256, docs mirror) | **PASS** | 39/39 |
| B06 | Verbatim presence in Lean | **PASS** (39/39) — but all 39 are unused string literals |
| B06 | Provenance / authenticity of official documents | **FAIL** (record) / **BLOCKED** (full authentication) | no version, retrieval or RG data; 2 spot-checked anchors not verbatim, 3 editorial prefixes |
| B06 | Statutory meaning ↔ elaborated propositions | **NOT_RUN** (not mechanisable here) → B07 |
| B07 | Semantic correspondence pilot, 5 domains | **PASS** (documented) | `correspondence/README.md` |
| B07 | Legal validation by a qualified Turkish-law expert | **NOT_RUN** | requires human expertise |
| B08 | Original tracked-source preservation vs pinned commit | **PASS** | `raw/preservation.json` — 99 files byte-identical |
| B08 | Deterministic replay | **PASS** | `replay.sh --check` reproduced every file in `SHA256SUMS` |

## Exact counts

**Declarations (B01)** — 5,920 constants originate in `TrLaw.*` modules: 1,232 `theorem`, 4,405 `def`,
56 inductives, 132 constructors, 56 recursors, 39 `axiom`-kind compiler specialisations
(`_spec_N`, `_elambda_N`; no theorem depends on any of them). Of the 1,232 theorem-kind constants,
811 are auto-derived (`injEq`, `inj`, `sizeOf_spec`, `eq_N`, `_proof_N`, `ofNat_toCtorIdx`, …) and 25 are
projections of Prop-valued structure fields. That leaves **396 human-written theorems** (2 private), of
which **321** are in files NOTICE attributes to the original authors and **75** in the 13 modules NOTICE
attributes to `lexifina/lean-us-law` (CC0). This matches the announced 396 / 321 / 75 exactly, and all 396
upstream catalog entries map one-to-one to environment declarations.

**Axioms (B02)** — exhaustive over 396: axiom-free 143; `propext` 131; `propext, Quot.sound` 78;
`Classical.choice, propext, Quot.sound` 44. No other axiom occurs. Lean's `collectAxioms` and an
independently written worklist collector agree on all 5,920 constants. Upstream baseline (393 reports):
142 / 129 / 78 / 44; the difference is fully explained by F2.

**Kernel (B03)** — lean4checker: 36/36 modules replayed against imports; `--fresh` replay of every
constant reachable from `TrLaw` (Init included) from an empty environment: PASS (≈65 s).
nanoda@7aa17cf (unmodified): 363 of 394 public theorems accepted individually (each with its full
dependency closure), 31 rejected, forged canary rejected. An exploratory one-token patch
(`String.ofList`→`String.mk`) accepts the full 3,308-declaration closure and rejects the canary; it is
**not** counted toward any gate.

**Controls (B04)** — 25 upstream + 18 new = 43 cases. Elaborator: 43/43 `decide proved … false`
(NC01 only after restatement). Kernel probe: 43/43 KERNEL_REJECTED. Counterexample `¬P`: 43/43.
Positive controls: 43/43 accepted by tactic and kernel.

**Differential (B05)** — seed `20261211`, 8,203 deterministic cases over 9 domains, all evaluated
through library definitions; plus 365/365 upstream golden vectors.

| Domain | Cases | Result |
|---|---|---|
| İşK m.17 notice | 121 | 119 match both readings; 18 and 36 months match only the "exclusive upper bound" reading |
| İşK m.53 annual leave | 820 | 820 match |
| TCK m.31 age brackets | 31 | 31 match |
| TMK m.506 tenkis | 400 | 190 exact, 210 differ only by floor rounding (< 1 TL) |
| TBK m.344 rent | 604 | 14 exact, 516 rounding only, **74 exceed the 25% residential cap** |
| KDV rates | 304 | 15 exact, 197 rounding only, **92 use post-10.07.2023 rates for earlier supplies** |
| HMK m.93 business-day rollover (2018–2030) | 4,615 | **1,885 mismatches**; 0 in 2018 and 2029 only |
| ECHR Art. 35(1) time limit | 506 | **15 timely applications rejected** |
| TKHK m.48 withdrawal | 802 | **14 mismatches** (uninformed consumer, days 366–379) |

**Sources (B06)** — 39 anchors: 39/39 digest match; 39/39 present in Lean, all as `alinti` string literals
with zero consumers; 0/39 record a version date, retrieval date or Official Gazette reference; 0/39 URLs are
article-specific; 6/39 claim FSEK m.31 as the legal basis for UN/ECHR texts; 1 identifier mismatch;
12 annotated amendment dependencies.

**Regression tests** — 36 stdlib `unittest` tests (24 axiom-gate/parser, 10 oracle, 2 classifier): all pass.

## Substantive findings

**F1 — Inventory reconciles; the documentation does not.** The three-way count (396 = 321 + 75) is exact
once auto-derived lemmas and structure projections are excluded. `WHAT_LEAN_PROVES.md` still reports
"249 original + 75 adapted = 324". It also calls the `#print axioms` checks "representative", while the
`Verify.lean` header claims "EVERY public theorem". `tools/lean_audit.py` computes catalog line numbers on
comment-stripped text, so all 396 recorded lines are wrong (e.g. `core_refs_sound`: catalog 40, actual 52).
The attribution split is file-level (NOTICE), not declaration-level.

**F2 — Upstream axiom audit is not exhaustive, and its checker cannot tell.** `Verify.lean` prints
`TrLaw.Logic.Law.specialis_pair` twice: the second line is evidently `specialis_pair'` with the apostrophe
lost. It also never reports `TrLaw.Logic.decide_congr'` or the two private lemmas
`TCK7LeheKanun.foldl_min_le_init/_mem`. `lean_audit.py` counts report lines without checking names or
coverage, and it inspects axiom lists one line at a time, so a wrapped list hiding `sorryAx` would pass. Both
weaknesses are reproduced as regression tests (`UpstreamParserWeakness`). The independent gate covers all
396 and finds only the three standard axioms.

**F3 — Kernel re-verification.** Elaboration acceptance alone is insufficient. A module that injects a false
theorem via `addDeclCore (doCheck := false)` compiles cleanly with `lean`, but lean4checker rejects it.
lean4checker (same C++ kernel, fresh replay) passes on the whole library. No unmodified, separately
implemented kernel fully covers the library under Lean 4.21.0. lean4export v4.21.0 emits NDJSON 3.1.0, which
only post-2026-01 nanoda reads. nanoda switched its string-literal expansion from `String.mk` (Lean 4.21's
representation) to `String.ofList` in commit 2747659, the same commit that introduced the NDJSON parser. Every
one of the 31 rejections involves a String literal and fails at the value/type check. The status is therefore
BLOCKED, not FAIL.

**F4 — "Kernel-rejected negative controls" are tactic rejections.** All 25 upstream controls fail in the
elaborator (`decide` evaluates the instance to `false`); no proof term reaches the kernel. This audit adds the
missing kernel channel: forged proofs `of_decide_eq_true rfl` are sent straight to the kernel, and each
falsity is demonstrated by a kernel-checked `¬P`. Lean 4.21's `Lean.addDecl` checks asynchronously and
inserts the constant optimistically, so a naive probe reports acceptance. The probe therefore calls
`Environment.addDeclCore` synchronously.

**F5 — NC01 does not test its legal claim.** `m31AgeLaw.rules.head!.yields 10` fails because
`Inhabited (NRule String)` is absent, and independently because `NRule` has no field `yields`. The upstream
gate counts any non-zero exit code as a pass. A well-typed restatement is refuted as intended. NC10
(`10 ≤ 5`) references no legal definition at all.

**F6 — Criminal analogy divergence (AX09, AX10).** `kanunBosluguDoldur` applies the TCK m.2/3 / AY m.38
analogy ban only when the precedent is a CGK decision (`k.tur == .cgk`). A YİBK or HGK decision flagged as
creating a crime by analogy passes through with its `saglandi` outcome. This is kernel-checked: `¬P` is
proved and the forged `P` is rejected.

**F7 — Golden vectors are a regression snapshot, not an independent differential test.** Of 365
expectations, 103 are hard-coded literals and 18 are inline transcriptions. `ageVectors` in `Eval.lean`
recomputes the TCK m.31/m.62 arithmetic inline and calls no library definition, so the Python side compares
two copies of one formula. The Python HMK oracle copies the Lean model's day-of-year holiday numbers and
`d % 7` weekend rule. The verifier's docstring still says 84 vectors.

**F8 — Temporal applicability is the main semantic gap.** The library functions take no date where the law
depends on one:
- **TBK m.344:** the 25% residential-renewal cap (geçici m.1, Law 7409, extended by Law 7456, 11.06.2022–01.07.2024) is not modelled.
- **KDV:** rates are fixed at the post-10.07.2023 values (CBK 7346).
- **HMK:** the calendar is that of a non-leap year starting on Monday, which the real calendar matches only in 2018 and 2029.
- **ECHR Art. 35(1):** Protocol 15's four months, which applies by the date of the final domestic decision, is modelled as 120 days, so timely applications are rejected.
- **TKHK m.48:** an uninformed consumer's outer limit is modelled as 365 days from delivery, not one year after the end of the 14-day period.

Separately, AY m.148/3 and m.104/17 activation dates conflate referendum dates with operative dates.

**F9 — Source anchors certify storage, not law.** The 39 digests are internally consistent. But the quotes are
inert `alinti` strings that no definition or theorem reads, and the records carry no version, date or
Official Gazette data. At least five anchors are not verbatim statutory text: TCK m.2/3 and TMK m.1 are
paraphrases, and three Yargıtay-procedure anchors begin with editorial citation prefixes. Anchor #33 pairs a
CMK m.311/1-f identifier with ECHR Art. 46(1) text.

**F10 — Semantic pilot (B07).** In the five pilot theorems, the proof establishes a property of the
author's encoding (numeric levels, constructor distinctness, a branch guard). The legally load-bearing
choices are made in the definitions and inputs, e.g. "is this open texture?", "is this analogy?", and fair
trial counted as wholly non-derogable. Each entry records a counterexample to a natural stronger reading.

## Unresolved limitations

1. B03.3 remains BLOCKED; a nanoda release matching Lean 4.21's `String` representation, or lean4lean at a
   4.21-compatible revision, would resolve it. The patched run is exploratory.
2. Official-text authentication (B06) was limited to spot checks: mevzuat.gov.tr PDFs could not be fetched
   directly from the audit environment. Amendment annotations are auditor knowledge that needs confirmation
   against consolidated official texts.
3. The oracle encodes the auditor's reading of statutes; where readings differ (İşK m.17 boundaries) both are
   reported. Religious holidays are excluded on both sides. The ECHR comparison assumes the model's `tarih`
   argument is the final-decision date.
4. Attribution between original and CC0-adapted code is file-level only. lexifina/lean-us-law
   (`07d1dc15`) was retrieved, but no declaration-level provenance diff was performed.
5. Every legal-interpretation statement in this report and in `correspondence/README.md` requires review
   by a qualified Turkish-law expert. Nothing here is legal advice.

## Replay

```bash
git clone https://github.com/thinkthoughts/lean-tr-law && cd lean-tr-law && git checkout rlt-law-001
PYTHON=python3.10 research/law-001/replay.sh --check /tmp/rlt-law-001b
```
Expected runtime ≈ 7 minutes on 2 cores (first run also fetches and builds the pinned tools).
