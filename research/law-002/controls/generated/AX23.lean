import Lean
import TrLaw
set_option maxRecDepth 16384
set_option maxHeartbeats 0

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

-- @elab
theorem AX23_claim : TrLaw.Corpus.TreatyAudit.refResolves ⟨.echrEn, 25, .echrEn, 2, "Article 26, paragraph 2", 406⟩ = true := by decide
-- @kernel
#kernel_probe AX23_claim_k : TrLaw.Corpus.TreatyAudit.refResolves ⟨.echrEn, 25, .echrEn, 2, "Article 26, paragraph 2", 406⟩ = true
-- @refute
theorem AX23_refute : ¬ (TrLaw.Corpus.TreatyAudit.refResolves ⟨.echrEn, 25, .echrEn, 2, "Article 26, paragraph 2", 406⟩ = true) := by decide
-- @positive
theorem AX23_positive : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 25, .iccpr, 2, "article 2", 101⟩ = true := by decide
-- @positive_kernel
#kernel_probe AX23_positive_k : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 25, .iccpr, 2, "article 2", 101⟩ = true
