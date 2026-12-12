/-
RLT-LAW-002 / 002C — dump the Lean-embedded corpus tables (treaty cross-references, source
units, Official Gazette law table, AYM ledger) as JSON lines for an independent Python
re-evaluation. Writes to the path in env var LAW_CORPUS_OUT. Read-only over TrLaw.
-/
import Lean
import TrLaw
open Lean TrLaw.Corpus

def docStr : TreatyAudit.TreatyDoc → String
  | .iccpr => "iccpr" | .opIccpr => "opIccpr" | .echrEn => "echrEn" | .echrTr => "echrTr"
  | .gc29 => "gc29" | .gc32 => "gc32" | .gc34 => "gc34"

def refJson (grp : String) (r : TreatyAudit.TreatyCrossRef) : Json :=
  Json.mkObj [("t", "ref"), ("group", grp), ("srcDoc", docStr r.srcDoc), ("srcUnit", r.srcUnit),
    ("tgtDoc", docStr r.tgtDoc), ("tgtArt", r.tgtArt), ("quoteSpan", r.quoteSpan),
    ("quoteOffset", r.quoteOffset), ("lean_refResolves", TreatyAudit.refResolves r),
    ("lean_quoteMentionsArt", TreatyAudit.quoteMentionsArt r.quoteSpan r.tgtArt)]

#eval show IO Unit from do
  let some out ← IO.getEnv "LAW_CORPUS_OUT" | throw (IO.userError "set LAW_CORPUS_OUT")
  let h ← IO.FS.Handle.mk out .write
  for (g, rs) in [("iccpr", TreatyAudit.iccprInternalRefs), ("echr", TreatyAudit.echrInternalRefs),
                  ("gc", TreatyAudit.gcToIccprRefs)] do
    for r in rs do h.putStrLn (refJson g r).compress
  for u in TreatyAudit.sourceUnitTexts do
    h.putStrLn (Json.mkObj [("t", "unit"), ("doc", docStr u.doc), ("unit", u.unit), ("text", u.text)]).compress
  for l in ResmiGazeteAudit.parsedLaws do
    h.putStrLn (Json.mkObj [("t", "law"), ("kanunNo", l.kanunNo), ("articles", toJson l.articles)]).compress
  for (a, b) in ResmiGazeteAudit.aymAnnulmentLedger do
    h.putStrLn (Json.mkObj [("t", "aym"), ("a", a), ("b", b)]).compress
  for (a, b, c) in ResmiGazeteAudit.checkedIntraRefs do
    h.putStrLn (Json.mkObj [("t", "intra"), ("law", a), ("art", b), ("tgt", c)]).compress
  for (a, b, c, d) in ResmiGazeteAudit.aymCollisionWitnesses do
    h.putStrLn (Json.mkObj [("t", "collision"), ("w", toJson [a, b, c, d])]).compress
  h.putStrLn (Json.mkObj [("t", "consts"), ("totalRecordsScanned", ResmiGazeteAudit.totalRecordsScanned),
    ("totalLawsParsed", ResmiGazeteAudit.totalLawsParsed),
    ("totalAymDecisionsScanned", ResmiGazeteAudit.totalAymDecisionsScanned)]).compress
