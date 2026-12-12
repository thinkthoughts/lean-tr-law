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
theorem NC11_claim : TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10 := by decide
-- @kernel
#kernel_probe NC11_claim_k : TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10
-- @refute
theorem NC11_refute : ¬ (TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10) := by decide
-- @positive
theorem NC11_positive : TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20 := by decide
-- @positive_kernel
#kernel_probe NC11_positive_k : TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvIndirimli10 < TrLaw.Acts.VUK213KDV3065.kdvHesapla 1000 TrLaw.Acts.VUK213KDV3065.kdvGenel20
