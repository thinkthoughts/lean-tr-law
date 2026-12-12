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
theorem AX24_claim : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 4, "article 30, paragraph 4", 379⟩ = true := by decide
-- @kernel
#kernel_probe AX24_claim_k : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 4, "article 30, paragraph 4", 379⟩ = true
-- @refute
theorem AX24_refute : ¬ (TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 4, "article 30, paragraph 4", 379⟩ = true) := by decide
-- @positive
theorem AX24_positive : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 30, "article 30, paragraph 4", 379⟩ = true := by decide
-- @positive_kernel
#kernel_probe AX24_positive_k : TrLaw.Corpus.TreatyAudit.refResolves ⟨.iccpr, 32, .iccpr, 30, "article 30, paragraph 4", 379⟩ = true
