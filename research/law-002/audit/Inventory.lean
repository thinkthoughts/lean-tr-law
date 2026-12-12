/-
RLT-LAW-001B / B01 — independent declaration inventory from the elaborated
environment. Writes JSON-lines to the path in env var LAW_INV_OUT.
Every constant whose originating module is under `TrLaw` is recorded.
-/
import Lean
import TrLaw
open Lean Meta

def kindOf : ConstantInfo → String
  | .axiomInfo _ => "axiom" | .defnInfo _ => "def" | .thmInfo _ => "theorem"
  | .opaqueInfo _ => "opaque" | .quotInfo _ => "quot" | .inductInfo _ => "inductive"
  | .ctorInfo _ => "ctor" | .recInfo _ => "recursor"

def jstr (s : String) : Json := Json.str s

/-- Independent axiom collector (does not call `Lean.collectAxioms`):
an explicit worklist over `Expr.getUsedConstants` of every reachable
constant's type and value, mirroring the kernel's notion of dependency. -/
partial def indepAxioms (env : Environment) (root : Name) : Array Name := Id.run do
  let mut seen : NameSet := {}
  let mut work : Array Name := #[root]
  let mut axs : NameSet := {}
  while h : work.size > 0 do
    let n := work.back
    work := work.pop
    if seen.contains n then continue
    seen := seen.insert n
    match env.find? n with
    | none => continue
    | some ci =>
      let mut next := ci.type.getUsedConstants
      match ci with
      | .axiomInfo _ => axs := axs.insert n
      | .defnInfo v => next := next ++ v.value.getUsedConstants
      | .thmInfo v => next := next ++ v.value.getUsedConstants
      | .opaqueInfo v => next := next ++ v.value.getUsedConstants
      | .inductInfo v => next := next ++ v.ctors.toArray ++ v.all.toArray
      | .ctorInfo v => next := next.push v.induct
      | .recInfo v => next := next ++ v.all.toArray ++ (v.rules.toArray.map (·.rhs.getUsedConstants)).flatten
      | .quotInfo _ => pure ()
      work := work ++ next
  return axs.toArray.qsort (·.toString < ·.toString)

#eval show MetaM Unit from do
  let env ← getEnv
  let some out ← (IO.getEnv "LAW_INV_OUT" : IO _) | throwError "set LAW_INV_OUT"
  let h ← IO.FS.Handle.mk out .write
  let mut n := 0
  -- deterministic order: sort names
  let mut items : Array (Name × Name × ConstantInfo) := #[]
  for (nm, ci) in env.constants.map₁.toList do
    let some idx := env.getModuleIdxFor? nm | continue
    let modName := env.header.moduleNames[idx.toNat]!
    if (`TrLaw).isPrefixOf modName then
      items := items.push (nm, modName, ci)
  items := items.qsort (fun a b => a.1.toString < b.1.toString)
  for (nm, modName, ci) in items do
    let axs ← collectAxioms nm
    let tyStr ← withOptions (fun o => o.setNat `pp.deepTerms.threshold 1000 |>.setBool `pp.proofs false) do
      return toString (← ppExpr ci.type)
    let rng ← findDeclarationRanges? nm
    let line : Json := match rng with | some r => Json.num r.range.pos.line | none => Json.null
    -- private names are `_private.<mod>.0.<name>`; strip before the internal test
    let base := (privateToUserName? nm).getD nm
    let gen := base.isInternal || isAuxRecursor env nm || isNoConfusion env nm ||
               (← isMatcher nm) || base.isInternalDetail
    let proj := (env.getProjectionFnInfo? nm).isSome
    let rngEnd : Json := match rng with | some r => Json.num r.range.endPos.line | none => Json.null
    let o := Json.mkObj [
      ("name", jstr nm.toString), ("module", jstr modName.toString),
      ("kind", jstr (kindOf ci)), ("private", Json.bool (isPrivateName nm)),
      ("generated", Json.bool gen), ("projection", Json.bool proj),
      ("user_name", jstr base.toString), ("line", line), ("end_line", rngEnd),
      ("type", jstr tyStr),
      ("axioms_indep", Json.arr ((indepAxioms env nm).map (jstr ·.toString))),
      ("axioms", Json.arr ((axs.qsort (·.toString < ·.toString)).map (jstr ·.toString)))]
    h.putStrLn o.compress
    n := n + 1
  IO.println s!"inventory entries: {n}"
