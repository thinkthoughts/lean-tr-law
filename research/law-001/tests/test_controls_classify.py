"""Tests for the diagnostic classifier used to attribute negative-control rejections."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "controls"))
from run_controls import classify, section_lines  # noqa: E402


class Classify(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(classify("tactic 'decide' proved that the proposition\n  10 ≤ 5\nis false"), "decide_proved_false")
        self.assertEqual(classify("failed to synthesize\n  Inhabited (TrLaw.Logic.NRule String)"), "instance_synthesis_failure")
        self.assertEqual(classify("unknown identifier 'foo'"), "unknown_identifier")
        self.assertEqual(classify("invalid field 'yields', the environment does not contain 'X'"), "invalid_field")
        self.assertEqual(classify("unexpected token ')'; expected command"), "syntax_error")
        self.assertEqual(classify("(kernel) declaration type mismatch"), "kernel_error")

    def test_sections(self):
        src = "import X\n-- @elab\ntheorem a : P := by decide\n-- @kernel\n#kernel_probe b : P\n"
        sp = section_lines(src)
        self.assertEqual(sp["elab"][0], 3)
        self.assertEqual(sp["kernel"][0], 5)


if __name__ == "__main__":
    unittest.main()
