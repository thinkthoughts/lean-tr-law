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
theorem NC09_claim : TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 16000 := by decide
-- @kernel
#kernel_probe NC09_claim_k : TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 16000
-- @refute
theorem NC09_refute : ¬ (TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 16000) := by decide
-- @positive
theorem NC09_positive : TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 14500 := by decide
-- @positive_kernel
#kernel_probe NC09_positive_k : TrLaw.Acts.TBK6098.kiraArtisUygula 10000 ⟨60, 100, by decide⟩ ⟨45, 100, by decide⟩ = 14500
