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
theorem NC04_claim : 367 ≤ 366 := by decide
-- @kernel
#kernel_probe NC04_claim_k : 367 ≤ 366
-- @refute
theorem NC04_refute : ¬ (367 ≤ 366) := by decide
-- @positive
theorem NC04_positive : 366 ≤ 366 := by decide
-- @positive_kernel
#kernel_probe NC04_positive_k : 366 ≤ 366
-- @extra
theorem NC04_no_367_day_decision : ¬ ∃ d : TrLaw.Logic.AYMDecision, d.deferralDays = 367 :=
  fun ⟨d, h⟩ => by have := d.hDeferral; omega
def NC04_366_ok : TrLaw.Logic.AYMDecision where
  esasNo := "x"; kararNo := "x"; publishedDay := 100; deferralDays := 366
