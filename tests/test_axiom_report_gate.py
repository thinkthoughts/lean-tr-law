"""Regression tests for the `#print axioms` report gate in tools/lean_audit.py.

These tests need no Lean toolchain: `subprocess.run` is replaced so that
`audit_lean_files` receives a synthetic Verify.lean output built from the real
`#print axioms` commands in TrLaw/Verify.lean. Each adversarial output must be
reported as a violation; well-formed output (including Lean's wrapped multiline
axiom lists) must be accepted.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tools.lean_audit as lean_audit  # noqa: E402

VERIFY_SRC = (ROOT / "TrLaw" / "Verify.lean").read_text(encoding="utf-8")
NAMES = [l.split()[2] for l in VERIFY_SRC.splitlines() if l.startswith("#print axioms ")]
STD = "depends on axioms: [propext]"


def report(name, rest=STD):
    return f"'{name}' {rest}"


def baseline_lines():
    return [report(n) for n in NAMES]


def run_gate(monkeypatch, stdout, returncode=0):
    def fake_run(args, **kwargs):
        assert args[-1] == "TrLaw/Verify.lean"
        return subprocess.CompletedProcess(args, returncode, stdout, "")

    monkeypatch.setattr(lean_audit.subprocess, "run", fake_run)
    return lean_audit.audit_lean_files(run_expensive_checks=False)


def axiom_violations(res):
    return [v for v in res["violations"] if "xiom" in v or "Verify.lean" in v]


def test_fixture_matches_verify_lean():
    assert len(NAMES) >= 400
    assert len(set(NAMES)) == len(NAMES)


def test_baseline_accepted(monkeypatch):
    res = run_gate(monkeypatch, "\n".join(baseline_lines()) + "\n")
    assert axiom_violations(res) == []
    assert res["verified_axiom_checks"] == len(NAMES)


def test_wrapped_standard_axiom_list_accepted(monkeypatch):
    lines = baseline_lines()
    lines[3] = f"'{NAMES[3]}' depends on axioms: [Classical.choice,\n propext,\n Quot.sound]"
    lines[4] = f"'{NAMES[4]}' does not depend on any axioms"
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert axiom_violations(res) == []
    assert res["verified_axiom_checks"] == len(NAMES)


def test_single_line_sorry_rejected(monkeypatch):
    lines = baseline_lines()
    lines[0] = report(NAMES[0], "depends on axioms: [propext, sorryAx]")
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert any("sorryAx" in v for v in axiom_violations(res))


def test_multiline_forbidden_axiom_rejected(monkeypatch):
    # Exact shape of Lean v4.21.0 output when the list exceeds the line width.
    lines = baseline_lines()
    lines[0] = f"'{NAMES[0]}' depends on axioms: [Classical.choice,\n propext,\n sorryAx]"
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert any("sorryAx" in v for v in axiom_violations(res))


def test_duplicate_identity_rejected(monkeypatch):
    # Count-preserving: one report duplicated, another theorem silently unchecked.
    lines = baseline_lines()
    lines[1] = lines[0]
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert res["verified_axiom_checks"] == len(NAMES)
    v = axiom_violations(res)
    assert any("duplicate" in x and NAMES[0] in x for x in v)
    assert any("no report" in x and NAMES[1] in x for x in v)


def test_missing_declaration_rejected(monkeypatch):
    lines = baseline_lines()
    del lines[7]
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert any("no report" in x and NAMES[7] in x for x in axiom_violations(res))


def test_unexpected_identity_rejected(monkeypatch):
    lines = baseline_lines()
    lines[2] = report("TrLaw.Logic.not_a_checked_theorem")
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    v = axiom_violations(res)
    assert any("not_a_checked_theorem" in x for x in v)
    assert any("no report" in x and NAMES[2] in x for x in v)


def test_truncated_axiom_list_rejected(monkeypatch):
    lines = baseline_lines()
    lines[-1] = f"'{NAMES[-1]}' depends on axioms: [propext, Quot.so"
    res = run_gate(monkeypatch, "\n".join(lines))
    assert any("truncated" in x and NAMES[-1] in x for x in axiom_violations(res))


def test_truncated_report_stream_rejected(monkeypatch):
    lines = baseline_lines()[: len(NAMES) // 2]
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert sum("no report" in x for x in axiom_violations(res)) == len(NAMES) - len(lines)


def test_empty_output_rejected(monkeypatch):
    res = run_gate(monkeypatch, "")
    assert len(axiom_violations(res)) == len(NAMES)


def test_malformed_axiom_free_report_rejected(monkeypatch):
    lines = baseline_lines()
    lines[5] = report(NAMES[5], "does not depend on any axioms except sorryAx")
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert any("axiom-free" in x and NAMES[5] in x for x in axiom_violations(res))


def test_unrecognised_output_line_rejected(monkeypatch):
    lines = baseline_lines()
    lines.insert(10, "sorryAx")
    res = run_gate(monkeypatch, "\n".join(lines) + "\n")
    assert any("unrecognised" in x for x in axiom_violations(res))


def test_nonzero_exit_rejected(monkeypatch):
    res = run_gate(monkeypatch, "\n".join(baseline_lines()) + "\n", returncode=1)
    assert any("Verify.lean failed" in x for x in res["violations"])


@pytest.mark.parametrize(
    "text,expected",
    [
        ("'A.b'' depends on axioms: [propext]", [("A.b'", {"propext"})]),
        ("'A.b' does not depend on any axioms", [("A.b", set())]),
        ("'A.b' depends on axioms: [Classical.choice,\n propext,\n Quot.sound]",
         [("A.b", {"Classical.choice", "propext", "Quot.sound"})]),
    ],
)
def test_parse_axiom_reports(text, expected):
    reports, errors = lean_audit.parse_axiom_reports(text)
    assert errors == []
    assert [(n, set(a)) for n, a in reports] == expected


def test_duplicate_print_command_rejected():
    _, v = lean_audit.check_axiom_reports(report("A.b") + "\n" + report("A.b") + "\n", ["A.b", "A.b"])
    assert any("checked 2 times" in x for x in v)
