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
theorem NC13_claim : ¬ TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one := by decide
-- @kernel
#kernel_probe NC13_claim_k : ¬ TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one
-- @refute
theorem NC13_refute : ¬ (¬ TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one) := by decide
-- @positive
theorem NC13_positive : TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one := by decide
-- @positive_kernel
#kernel_probe NC13_positive_k : TrLaw.Logic.AlgebraicLaw.ratEquiv (TrLaw.Logic.RatTR.add (TrLaw.Acts.TMK4721Miras.esMirasPayi .birinciAltsoy) (TrLaw.Acts.TMK4721Miras.zumreMirasPayi .birinciAltsoy)) TrLaw.Logic.RatTR.one
