-- RLT-LAW-002/002E (from RLT-LAW-001B/B03) sensitivity canary. Injects a FALSE legal theorem into the
-- environment WITHOUT kernel checking (doCheck := false), mimicking a forged
-- .olean. An honest replay checker must reject this module.
import Lean
import TrLaw
open Lean in
run_elab
  modifyEnv fun env => Id.run do
    -- claims: a Presidential Decree (CBK) overrides a Kanun — false in TrLaw's model
    let ty := mkApp2 (mkConst ``TrLaw.Logic.NormRank.overrides) (mkConst ``TrLaw.Logic.NormRank.olaganCBK) (mkConst ``TrLaw.Logic.NormRank.kanunVeOhalCBK)
    let decl := .thmDecl { name := `LawTamperCanary.forged_cbk_over_kanun, levelParams := [], type := ty, value := mkConst ``True.intro }
    let .ok env := env.addDeclCore (doCheck := false) 0 decl none |
      let _ : Inhabited Environment := ⟨env⟩
      unreachable!
    env
