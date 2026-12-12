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
theorem NC01_claim : (TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 10)).map (·.out) = ["tam_ceza_ehliyeti"] := by decide
-- @kernel
#kernel_probe NC01_claim_k : (TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 10)).map (·.out) = ["tam_ceza_ehliyeti"]
-- @refute
theorem NC01_refute : ¬ ((TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 10)).map (·.out) = ["tam_ceza_ehliyeti"]) := by decide
-- @positive
theorem NC01_positive : (TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 18)).map (·.out) = ["tam_ceza_ehliyeti"] := by decide
-- @positive_kernel
#kernel_probe NC01_positive_k : (TrLaw.Acts.TCK5237.m31AgeLaw.rules.filter (fun r => r.cond.eval 18)).map (·.out) = ["tam_ceza_ehliyeti"]
