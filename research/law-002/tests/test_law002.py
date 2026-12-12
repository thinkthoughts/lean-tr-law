"""RLT-LAW-002 regression tests for the new audit tools (stdlib unittest, no Lean needed)."""
import sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
for sub in ("audit", "controls", "corpus"):
    sys.path.insert(0, str(HERE / sub))

from axiom_gate import gate, parse_reports  # noqa: E402
import corpus_check as cc  # noqa: E402
import gate_controls as gc  # noqa: E402


def inv(*names, axioms=("propext",)):
    return {"theorems": [{"name": n, "class": "user", "axioms": list(axioms), "axioms_indep": list(axioms),
                          "private": False} for n in names]}


BASE = [f"'T.t{i}' depends on axioms: [propext, Classical.choice, Quot.sound]" if i == 2
        else f"'T.t{i}' depends on axioms: [propext]" for i in range(12)]


class RealLeanShapes(unittest.TestCase):
    # Exact Lean v4.21.0 output observed in raw/e2e_wrapped_sorry.txt (first axiom on line 1).
    REAL = ("'TrLaw.Logic.rlt_law_002_probe_identifier_long_enough_for_lean_to_wrap_report' "
            "depends on axioms: [sorryAx,\n Classical.choice]\n")

    def test_independent_parser_joins_real_wrapped_report(self):
        r, e = parse_reports(self.REAL)
        self.assertEqual(e, [])
        self.assertEqual(r[0]["axioms"], ["Classical.choice", "sorryAx"])

    def test_independent_gate_rejects_real_wrapped_sorry(self):
        name = "TrLaw.Logic.rlt_law_002_probe_identifier_long_enough_for_lean_to_wrap_report"
        res, _ = gate(inv(name, axioms=("Classical.choice", "sorryAx")), self.REAL, "t", True)
        self.assertIn("unexpected_axioms", res["failures"])


class GateControlCases(unittest.TestCase):
    def setUp(self):
        self.cases = {c["id"]: c for c in gc.cases(BASE)}

    def test_case_set_complete(self):
        self.assertEqual(sorted(self.cases), [f"G{i:02d}" for i in range(17)])
        self.assertEqual([c for c in self.cases if self.cases[c]["expect"] == "ACCEPT"], ["G00", "G01"])

    def test_count_preserving_mutations_keep_line_count(self):
        for cid in ("G02", "G04", "G05", "G06", "G09", "G12", "G13", "G15"):
            n = sum(1 for l in self.cases[cid]["stdout"].splitlines()
                    if "depends on axioms" in l or "does not depend on any axioms" in l)
            self.assertEqual(n, len(BASE), cid)

    def test_independent_gate_verdicts(self):
        names = [f"T.t{i}" for i in range(12)]
        th = inv(*names)["theorems"]
        th[2]["axioms"] = th[2]["axioms_indep"] = ["Classical.choice", "Quot.sound", "propext"]
        for cid, c in self.cases.items():
            if c["rc"]:
                continue
            res, _ = gate({"theorems": th}, c["stdout"], cid, True)
            self.assertEqual("ACCEPT" if res["status"] == "PASS" else "REJECT", c["expect"], cid)


class CorpusChecks(unittest.TestCase):
    def test_quote_mentions_art_matches_lean_semantics(self):
        self.assertTrue(cc.quote_mentions_art("article 2", 2))
        self.assertFalse(cc.quote_mentions_art("articles 6, 7, 8 (paragraphs 1 and 2)", 1))
        self.assertTrue(cc.quote_mentions_art("Article 26, paragraph 2", 2))   # lexical acceptance

    def test_article_list_numbers(self):
        self.assertEqual(cc.article_list_numbers("articles 6, 7, 8 (paragraphs 1 and 2), 11, 15, 16 and 18"),
                         [6, 7, 8, 11, 15, 16, 18])
        self.assertEqual(cc.article_list_numbers("Article 26, paragraph 2"), [26])
        self.assertEqual(cc.article_list_numbers("article 4 and article 5"), [4, 5])

    def test_strip_parens_unbalanced(self):
        self.assertEqual(cc.strip_parens("a) b (c"), "a b ")


if __name__ == "__main__":
    unittest.main()
