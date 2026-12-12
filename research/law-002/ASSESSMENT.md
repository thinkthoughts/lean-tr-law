# RLT-LAW-002 — Upstream Evolution and Independent Verification of `lean-tr-law`

| | |
|---|---|
| Repository | https://github.com/thinkthoughts/lean-tr-law (fork of https://github.com/pCwOrM/lean-tr-law) |
| Branch | `rlt-law-002` (assessment); `rlt-law-002-axiom-gate` (proposed patch, separate) |
| Registered source | `5b76ad730745121fca4562f63d661b8e0169c7e9`, the starting HEAD of `rlt-law-002` and upstream `main` on 2026-12-12 14:32 UTC |
| Package version | `lakefile.toml` 0.3.3; `CITATION.cff` 0.4.1 (declared versions disagree) |
| Toolchain | `leanprover/lean4:v4.21.0` (commit 6741444a63ee, Release), not upgraded; Lake dependencies: none |
| Prior work | RLT-LAW-001B, source `f4612836`, research `fe056b62` (`rlt-law-001`, left untouched; its tools are reused read-only by commit) |
| Python | 3.10.12 for the recorded replay |
| Date | 2026-12-12 |
| Replay | `PYTHON=python3.10 research/law-002/replay.sh --check` |

This report covers what changed since RLT-LAW-001B and what that changes for each finding, and it
verifies the new upstream claims. It does not repeat RLT-LAW-001B. Every artifact lives under
`research/law-002/`. The registered upstream source is preserved byte-for-byte (`raw/preservation.json`).

**Evidence classes used throughout:**

* **[V]** independently verified here, by a tool or channel the upstream did not author;
* **[L]** a legal interpretation that needs review by a qualified Turkish-law expert;
* **[U]** an upstream claim that is recorded but not verified here.

## 1. Source registration (002A)

`raw/source_registration.json` records everything below from git objects alone:

* The registered commit and a SHA-256 manifest of its 110 tracked files.
* 9 upstream commits since `f4612836`, from `6f30067` to `5b76ad7`.
* 6 changed `TrLaw` modules: 2 new in `TrLaw/Corpus/` (`ResmiGazeteAudit`, `TreatyAudit`) and 4 modified
  (`OpenTexture`, `YargitayIctihatTMK1`, `Eval`, `Verify`).
* Changed verification infrastructure: NC26 and NC27, `lean_audit.py`, `verify_golden.py`, two new corpus
  builders, and tests.
* New third-party Python dependency `pypdf`; Lean dependencies none.

**Post-registration drift.** Upstream `main` advanced to `8e1c4e2` ("strip UNTS/ECHR page chrome") during
the assessment. That commit is recorded as drift and not assessed. Its `#print axioms` handling is
unchanged, and the proposed patch applies to it cleanly.

**Upstream PRs and issues.** `git ls-remote` shows zero `refs/pull/*`, so the upstream has never had a pull
request. The one issue referenced anywhere is #1 (Szoszkiewicz, treaty corpus), closed by `03da249`. A
complete issue listing needs GitHub API access, which this environment lacks for the upstream. No upstream
change addresses F2's parser, F4, F5, F7, F8 or F9.

## 2. Finding-by-finding reassessment (002B)

The full table with source locations is `findings_comparison.tsv`. Evidence comes from re-running the
RLT-LAW-001B tools, unchanged and read from `fe056b62`, against the registered source
(`raw/law001_replay/comparison.json`). Of the 396 theorem statements audited in RLT-LAW-001B, 394 are
unchanged, 2 changed (F6), none were removed, and 47 were added.

| | Finding | Classification | Basis |
|---|---|---|---|
| F1 | Inventory / documentation | **PARTIALLY_RESOLVED** | Counts now match the environment (443 = 368 + 75) [V]. Catalog line numbers are still wrong for 439/439 entries, and 4 catalog entries are identity-ambiguous (N4) |
| F2 | Axiom coverage / parser | **PARTIALLY_RESOLVED** | Duplicate removed, `decide_congr'` added, public coverage 433/433 [V]. The parser is unchanged and is now exploited end to end with real Lean output (N1). Written coverage is 433/443 |
| F3 | Kernel re-verification | **BLOCKED** | lean4checker PASS [V]. Pinned nanoda accepts 396/433 public theorems; the 37 rejections share one String-literal site. nanoda HEAD is unchanged |
| F4 | Tactic vs kernel rejection | **UNRESOLVED** | README and metrics still call the `decide` rejections "kernel"; any non-zero exit still counts |
| F5 | Invalid / misattributed controls | **UNRESOLVED** | NC01 still fails on a missing `Inhabited` instance; NC10 is unchanged. NC26 and NC27 are attributable [V] |
| F6 | Criminal-analogy divergence | **RESOLVED** | `c857db7`: AX09/AX10 now prove, and the kernel accepts them [V]. Choosing `.ihlal` as the verdict is a legal-encoding choice [L] |
| F7 | Golden-vector independence | **UNRESOLVED** | 371/371 replay [V]. Literal expectations rose from 103 to 109; the docstring still says 84 |
| F8 | Temporal / calendar modelling | **UNRESOLVED** | 9/9 oracle domains identical across 8,203 cases (seed 20261211) [V]; statutory readings are [L] |
| F9 | Anchor provenance | **UNRESOLVED** | 39 statutory anchors identical to RLT-LAW-001B. The new treaty layer has checkable provenance (N6) |
| F10 | Semantic correspondence | **PARTIALLY_RESOLVED** | P5 gap closed by `c857db7`; P1–P4 statements unchanged; expert validation NOT_RUN [L] |

No finding has REGRESSED. The F3 gap grew from 31 to 37 theorems, but only because new theorems carry
String literals; the cause is the same.

## 3. Current upstream claims (002C)

| Upstream claim | Result | Evidence |
|---|---|---|
| "100% public axiom coverage (422/422)" (`99a9d4b`) | **Confirmed at `99a9d4b`** [V]: 424 written theorems, 422 public, all reported once; 2 private unreported. At the registered commit: **433/433 public**, 443 written, 10 private unreported (8 new `YorumOzeti` lemmas). All 443 use only `propext` / `Classical.choice` / `Quot.sound` | `axiom_inventory.json`; built and inventoried at `99a9d4b` during the assessment |
| "4-channel catalog" | **Clarified**: the four channels are a static Python dictionary of dataset sources (`tools/data_connectors.py:290-312`). The theorem catalog is a single regex-derived list | `docs/theorem_catalog.json`; `theorem_inventory.json` |
| 250-law Official Gazette parity | **Verified against the dataset** [V]. Upstream's own builder, run on the pinned revision `03b69066` of `morfagen/ResmiGazete_Jsonl`, reproduces `data/` and `docs/rg_corpus_audit.json` and `ResmiGazeteAudit.lean` byte for byte. An independent extractor reproduces 250/250 article lists and the per-year record counts (16,388). Authentication against `resmigazete.gov.tr` is **BLOCKED** (unreachable from this environment) | `raw/rg_builder_reproduction.txt`; `corpus/rg_rederive.json` |
| Treaty cross-references, strict PDF slicing | 205/205 references resolve. A Python re-implementation agrees with Lean on all 205, finds 0 offset errors, and finds every target inside an "article(s) N…" list [V]. The six source PDFs were re-downloaded and match SHA-256 and size (6/6) [V]. Slicing is approximate: 139/199 units occur verbatim in poppler text, and 6 ICCPR units contain UNTS page chrome (N6). The validator is lexical (N5) | `corpus/corpus_check.json`; `corpus/pdf_grounding.json`; AX23–AX25 |
| OpenTexture batch non-compositionality | `yorumUzayi_yalniz_hukumle_birlesmez` uses no axioms and passes lean4checker [V]. Its witness is non-vacuous (AX19) [V] | `axiom_inventory.json`; `negative_control_results.tsv` |
| Six-bit `YorumOzeti` monoid homomorphism | Identity, associativity, commutativity, idempotence and `ozetle_append` are proved, using `propext` only [V]. Equivalence with `yorumUzayiDegerlendir` is proved for `.sinif`/`.sebep` on every list and for full `Hukum` on lists of 2 or more. For one reading, full equality is false (AX22), so the README word "equivalent" is broader than the theorems. "O(1)" is informal [U] | AX20–AX22 |

**Theorem-count reconciliation** uses the elaborated environment (`theorem_inventory.json`). The `TrLaw`
modules contain 10,401 constants, 1,363 of them theorem-kind:

| Category | Count |
|---|---|
| Auto-derived | 895 |
| Structure projections | 25 |
| **Human-written** | **443** (433 public, 10 private; 368 original / 75 CC0 by NOTICE file attribution) |

The tactic-free checks agree: duplicates 0, omissions 0 among public theorems, unexpected identities 0,
and no theorem depends on any of the 46 compiler-generated `axiom`-kind specialisations. The README badge
"443 Verified Theorems" counts written theorems. `Verify.lean` reports 433 public ones, so "443" and
"433/433" measure different sets.

## 4. New substantive findings

* **N1 — The upstream axiom gate accepts a `sorryAx`-dependent theorem [V].** Two gaps combine:
  * The forbidden-token scan (`tools/lean_audit.py:40`, `\bsorry\b`) matches the word `sorry` only, so the
    term `sorryAx` passes it.
  * The axiom check (`:183-190`) reads one line at a time and skips any report that Lean 4.21 wraps.

  A real build with one such theorem produces `Violations: 0` and exit 0 (`raw/e2e_wrapped_sorry.txt`).
  RLT-LAW-001B predicted the parser gap with synthetic input; this run reproduces it with real Lean output
  and identifies the token-scan gap that makes it reachable. The pinned test count (433) is the only
  remaining guard, and upstream raises it with every new theorem.
* **N2 — Count-preserving report defects pass [V].** Upstream `lean_audit.py` misclassifies 12 of 17
  controlled mutations of the real report stream. With the pinned count it still misclassifies 9:
  duplicate, unexpected or foreign identity, wrapped `sorryAx`, truncated list, malformed or unquoted
  axiom-free report, stray line, and empty list (`axiom_gate_control_results.tsv`). The independent gate
  and the proposed patch classify 17/17.
* **N3 — Public versus written coverage [V].** "Every public theorem" holds: 433/433. Exhaustive coverage
  of written theorems needs the private ones too. Ten are currently outside `Verify.lean`; all ten use
  standard axioms only.
* **N4 — The catalog loses theorem identity [V].** `docs/theorem_catalog.json` stores short names. It
  therefore cannot tell `Hukum.birlestir_comm`/`birlestir_idem` (`OpenTexture.lean:243,247`) from
  `YorumOzeti.birlestir_comm`/`birlestir_idem` (`:356,361`), and its line numbers remain offsets into
  comment-stripped text.
* **N5 — The treaty citation validator is lexical [V].** `refResolves` accepts any span that contains the
  word "article" and the target number, wherever that number sits outside parentheses. The kernel accepts
  the fabricated references ECHR Art. 25 → Art. 2 (via "Article 26, paragraph 2") and ICCPR Art. 32 →
  Art. 4 (via "article 30, paragraph 4"); see AX23 and AX24. The 205 extracted references are all genuine
  under the stricter article-list reading, so the data are sound. The validator is weaker than "source
  grounded" suggests. AX25 confirms that off-by-one offsets are rejected.
* **N6 — Treaty source provenance and slicing [V].**
  * The six PDFs (UNTS Vol. 999, GC 29/32/34, ECHR EN/TR) match their recorded SHA-256. This is the first
    layer of the corpus with checkable provenance.
  * At the registered commit, ICCPR units 2, 6, 34, 40, 41 and 42 contain page chrome ("Vol. 999",
    "Footnote continued from page 172"). OCR artefacts also remain ("con'stitutes incite ment",
    "subj ected"), and the ECHR Art. 1 unit ends with the next section heading.
  * Upstream `8e1c4e2` (post-registration) strips part of the chrome. Three "Vol. 999" occurrences and UN
    job numbers remain.
* **N7 — The Official Gazette source is unpinned [V].** `tools/build_rg_corpus_audit.py:34` downloads
  `resolve/main`, and the dataset receives daily commits. The committed audit reproduces exactly only at
  revision `03b69066`. In Lean, `totalLawsParsed` is a literal that no theorem ties to
  `parsedLaws.length`; AX26 shows they agree. The standalone/amendment split (146/104) exists only in JSON.
* **N8 — `corpus_sha256` depends on the platform [V].** `sorted(rglob(...))` follows the OS path ordering.
  The published `f67e686…` reproduces only with Windows (case-insensitive) ordering; Linux, including CI,
  computes `88da317…`.
* **N9 — Version metadata disagree.** `lakefile.toml` says 0.3.3 and `CITATION.cff` says 0.4.1.

## 5. Adversarial verification (002D)

`negative_control_results.tsv` holds 54 Lean cases. Each has separate channels for the elaborator,
direct kernel submission (`Environment.addDeclCore`, synchronous), kernel-checked refutation `¬P`, and a
positive control:

| Group | Cases | Result |
|---|---|---|
| Upstream NC01–NC27 | 27 | 26 attributable; NC01 misattributed. Every claim is rejected by the elaborator (`decide`) and by the direct kernel probe, and `¬P` is proved |
| RLT-LAW-001B AX01–AX18, replayed | 18 | 16 rejected as intended; AX09/AX10 now **prove** (F6 resolved) |
| New AX19–AX27 | 9 | AX19–AX21, AX25–AX27 rejected as intended; AX22 claim-scope counterexample; AX23/AX24 fabricated citations **accepted** (N5) |

All 54 positive controls are accepted by tactic and kernel. Elaborator failure, tactic failure, kernel
rejection and demonstrated counterexample stay separate columns.

`axiom_gate_control_results.tsv` mutates the real report stream 17 ways: duplicate identity, missing
declaration, unexpected identity, foreign identity, multiline forbidden axiom, single-line forbidden
axiom, custom axiom, truncated report, truncated stream, empty output, malformed axiom-free report,
unquoted name, stray line, empty list, non-zero exit, plus two well-formed controls. Each mutation runs
through four channels. `reason_ok` checks that each rejection names the intended defect.

## 6. Kernel verification (002E)

The toolchain stays at v4.21.0, and the four tool binaries rebuild to the RLT-LAW-001B digests
(`kernel/tools.lock`).

* **lean4checker v4.21.0** passes 38 module replays and a `--fresh` replay of every constant reachable
  from `TrLaw`, and it rejects the forged-theorem canary [V].
* **nanoda@7aa17cf, unmodified,** accepts 396 of 433 public theorems individually, each with its full
  closure. It rejects 37 and the canary. Every rejection panics at `src/tc.rs:1006:71`, the
  value/type-check site that RLT-LAW-001B traced to string-literal expansion (`String.ofList` versus Lean
  4.21's `String.mk`). Six of the 37 are new: five TreatyAudit theorems and the Shasta theorem.
* **Resolution status.** An unmodified external checker cannot resolve this today. nanoda master is
  unchanged since RLT-LAW-001B, its `string_extension: false` mode rejects any export that contains a
  string literal, and no lean4lean branch targets v4.21.
* **Exploratory patched nanoda** (one token, never a gate) accepts the full 3,550-declaration closure and
  rejects the canary.

## 7. Contribution (002F)

`upstream_contribution.md` and `contribution/axiom_report_gate.patch` hold the proposed patch, on branch
`rlt-law-002-axiom-gate` based on `5b76ad7`. It makes the `#print axioms` gate in `tools/lean_audit.py`
strict and identity-reconciling. 13 of its 18 new tests fail before the patch and all pass after, together
with the existing suite run against real Lean output (`contribution/before_after.txt`). No upstream PR has
been opened.

## 8. Replay

```bash
git clone https://github.com/thinkthoughts/lean-tr-law && cd lean-tr-law && git checkout rlt-law-002
PYTHON=python3.10 research/law-002/replay.sh --check /tmp/rlt-law-002
```

The replay needs Python 3.10.12 with pytest 8.3.4, plus elan, cargo, poppler-utils and curl. Network
access is needed for the pinned tools, the six treaty PDFs and the five pinned dataset files (about
530 MB), all verified by SHA-256. With tools built and inputs cached, a replay takes about 8 minutes on 2 cores,
of which the kernel layer takes about 5.5 minutes.

## 9. Limitations and blocked gates

1. **F3 / separate kernel BLOCKED.** This needs a nanoda build that matches Lean 4.21's String
   representation, or a 4.21-compatible lean4lean.
2. **Official authentication BLOCKED.** `resmigazete.gov.tr` and `mevzuat.gov.tr` were unreachable. The
   Official Gazette verification is against the `morfagen` mirror, and statutory anchors remain
   unauthenticated (F9).
3. **Upstream issue listing incomplete.** Only issue #1 is evidenced; the PR count (0) comes from git refs.
4. **PDF grounding is a lower bound.** It depends on poppler's reading order. Non-verbatim units mostly
   straddle page breaks and are not errors per se.
5. **Interpretations need expert review.** The oracle (F8), the citation reading behind N5, and the
   correspondence notes (F10) encode the auditor's readings [L].
6. **Statements about law are out of scope.** Nothing here is legal advice, and the proposed patch changes
   no legal semantics.
