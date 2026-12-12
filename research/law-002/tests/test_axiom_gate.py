"""Adversarial regression tests for audit/axiom_gate.py (copied unchanged from research/law-001 at fe056b62; stdlib unittest)."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "audit"))
from axiom_gate import parse_reports, gate, env_channel  # noqa: E402


def inv(*specs):
    """specs: (name, axioms[, private]) -> minimal inventory."""
    th = []
    for s in specs:
        name, axs = s[0], s[1]
        th.append({"name": name, "class": "user", "axioms": list(axs), "axioms_indep": list(axs),
                   "private": len(s) > 2 and s[2]})
    return {"theorems": th}


class Parser(unittest.TestCase):
    def test_single_line(self):
        r, e = parse_reports("'A.b' depends on axioms: [propext, Quot.sound]\n")
        self.assertEqual(e, [])
        self.assertEqual(r, [{"name": "A.b", "axioms": ["Quot.sound", "propext"], "line": 1}])

    def test_axiom_free(self):
        r, e = parse_reports("'A.b' does not depend on any axioms\n")
        self.assertEqual((r[0]["axioms"], e), ([], []))

    def test_multiline_list_is_joined(self):
        txt = "'A.long' depends on axioms: [propext,\n  Classical.choice,\n  Quot.sound]\n"
        r, e = parse_reports(txt)
        self.assertEqual(e, [])
        self.assertEqual(r[0]["axioms"], ["Classical.choice", "Quot.sound", "propext"])

    def test_multiline_hidden_bad_axiom_is_seen(self):
        # upstream lean_audit.py inspects one line at a time and would miss sorryAx here
        txt = "'A.long' depends on axioms: [propext,\n  sorryAx]\n"
        r, e = parse_reports(txt)
        self.assertEqual(r[0]["axioms"], ["propext", "sorryAx"])

    def test_axiom_free_followed_by_reports(self):
        txt = ("'A.x' does not depend on any axioms\n"
               "'A.y' depends on axioms: [propext]\n"
               "'A.z' does not depend on any axioms\n")
        r, e = parse_reports(txt)
        self.assertEqual([x["name"] for x in r], ["A.x", "A.y", "A.z"])
        self.assertEqual([x["axioms"] for x in r], [[], ["propext"], []])

    def test_unterminated_list_is_error(self):
        txt = "'A.x' depends on axioms: [propext,\n'A.y' does not depend on any axioms\n"
        r, e = parse_reports(txt)
        self.assertEqual([x["name"] for x in r], ["A.y"])
        self.assertEqual(e[0]["error"], "malformed or unterminated axiom list")

    def test_garbage_line_is_error(self):
        r, e = parse_reports("error: unknown constant 'Foo'\n")
        self.assertEqual(r, [])
        self.assertEqual(len(e), 1)

    def test_trailing_text_after_axiom_free(self):
        _, e = parse_reports("'A.x' does not depend on any axioms [propext]\n")
        self.assertEqual(len(e), 1)

    def test_empty_item_rejected(self):
        _, e = parse_reports("'A.x' depends on axioms: [propext, ]\n")
        self.assertEqual(e[0]["error"], "malformed axiom identifier")

    def test_duplicate_axiom_in_list_rejected(self):
        _, e = parse_reports("'A.x' depends on axioms: [propext, propext]\n")
        self.assertEqual(e[0]["error"], "duplicate axiom in list")

    def test_lean_message_prefix_and_primed_names(self):
        txt = "F.lean:3:0: info: 'A.b'' depends on axioms: [propext]\n"
        r, e = parse_reports(txt)
        self.assertEqual((r[0]["name"], e), ("A.b'", []))

    def test_guillemet_and_private_names(self):
        txt = ("'A.«weird name»' does not depend on any axioms\n"
               "'_private.M.0.M.f' depends on axioms: [propext]\n")
        r, e = parse_reports(txt)
        self.assertEqual(e, [])
        self.assertEqual([x["name"] for x in r], ["A.«weird name»", "_private.M.0.M.f"])


class Gate(unittest.TestCase):
    def test_pass(self):
        res, _ = gate(inv(("A.x", []), ("A.y", ["propext"])),
                      "'A.x' does not depend on any axioms\n'A.y' depends on axioms: [propext]\n", "t", True)
        self.assertEqual(res["status"], "PASS")

    def test_unexpected_axiom_fails(self):
        res, _ = gate(inv(("A.x", ["sorryAx"])), "'A.x' depends on axioms: [sorryAx]\n", "t", True)
        self.assertIn("unexpected_axioms", res["failures"])

    def test_missing_report_fails(self):
        res, _ = gate(inv(("A.x", []), ("A.y", [])), "'A.x' does not depend on any axioms\n", "t", True)
        self.assertIn("incomplete_coverage", res["failures"])
        self.assertEqual(res["missing_user_theorems"], ["A.y"])

    def test_duplicate_report_fails(self):
        txt = "'A.x' does not depend on any axioms\n'A.x' does not depend on any axioms\n"
        res, _ = gate(inv(("A.x", [])), txt, "t", True)
        self.assertIn("duplicates", res["failures"])

    def test_apostrophe_dropping_duplicate_is_caught(self):
        # mirrors upstream Verify.lean: specialis_pair' printed as specialis_pair twice
        txt = "'L.p' depends on axioms: [propext]\n'L.p' depends on axioms: [propext]\n"
        res, _ = gate(inv(("L.p", ["propext"]), ("L.p'", ["propext"])), txt, "t", True)
        self.assertEqual(set(res["failures"]), {"duplicates", "incomplete_coverage"})
        self.assertEqual(res["missing_user_theorems"], ["L.p'"])

    def test_unknown_name_fails(self):
        res, _ = gate(inv(("A.x", [])), "'A.x' does not depend on any axioms\n'Z.q' does not depend on any axioms\n",
                      "t", True)
        self.assertIn("unknown_names", res["failures"])

    def test_env_mismatch_fails(self):
        res, _ = gate(inv(("A.x", ["propext"])), "'A.x' does not depend on any axioms\n", "t", True)
        self.assertIn("env_mismatch", res["failures"])

    def test_malformed_fails(self):
        res, _ = gate(inv(("A.x", [])), "'A.x' depends on axioms: [propext\n", "t", True)
        self.assertIn("parse_errors", res["failures"])

    def test_env_channel_collector_disagreement(self):
        i = inv(("A.x", ["propext"]))
        i["theorems"][0]["axioms_indep"] = []
        self.assertEqual(env_channel(i)["status"], "FAIL")

    def test_env_channel_classical_allowed(self):
        self.assertEqual(env_channel(inv(("A.x", ["Classical.choice", "Quot.sound", "propext"])))["status"], "PASS")


class UpstreamParserWeakness(unittest.TestCase):
    """Re-executes the axiom-line logic of tools/lean_audit.py (lines 187-194 at f4612836)."""

    @staticmethod
    def upstream_violations(stdout):
        import re
        allowed = {"propext", "Classical.choice", "Quot.sound"}
        v = []
        lines = [l.strip() for l in stdout.splitlines()
                 if "depends on axioms" in l or "does not depend on any axioms" in l]
        for line in lines:
            m = re.search(r"depends on axioms:\s*\[([^\]]+)\]", line)
            if m:
                used = {a.strip() for a in m.group(1).split(",") if a.strip()}
                if used - allowed:
                    v.append(line)
        return v, len(lines)

    def test_upstream_misses_multiline_sorryAx(self):
        txt = "'A.long' depends on axioms: [propext,\n  sorryAx]\n"
        v, _ = self.upstream_violations(txt)
        self.assertEqual(v, [])                      # upstream: silently accepted
        r, _ = parse_reports(txt)
        res, _ = gate(inv(("A.long", ["propext", "sorryAx"])), txt, "t", True)
        self.assertIn("unexpected_axioms", res["failures"])   # independent gate: rejected

    def test_upstream_counts_duplicates_as_coverage(self):
        txt = "'L.p' depends on axioms: [propext]\n'L.p' depends on axioms: [propext]\n"
        v, n = self.upstream_violations(txt)
        self.assertEqual((v, n), ([], 2))


if __name__ == "__main__":
    unittest.main()
