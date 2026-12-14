#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""Structured warnings (engine.findings, the transparency plan's Phase
5a): every pre-run check names its rule, what it found and its limit,
and reads as the warning it always was."""

import json
import pickle
import re
from pathlib import Path

import pytest

from spacemissionstudio import cli
from spacemissionstudio.config import registry
from spacemissionstudio.engine import scenario_checks
from spacemissionstudio.engine.findings import RULES, Finding, explanation_lines
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _flagged_scenario():
    """Template 19 with a late first pass and a long step."""
    scenario = load_scenario(next(_TEMPLATES.glob("19_*.json")))
    scenario.epoch_utc = "2030-01-01T00:00:00"  # the first pass at about 8.2 h
    scenario.sim_settings.duration_days = 0.5  # [day]
    scenario.sim_settings.dynamics_task_rate_s = 120.0  # [s]
    return scenario


def test_each_rule_is_complete_and_names_a_real_parameter():
    """Every rule says what it is, why, how to fix and how to override;
    one whose limit is a parameter names a registered one."""
    for rule_id, rule in RULES.items():
        assert rule.rule_id == rule_id
        assert all(text.strip().endswith(".") for text in (rule.rule, rule.why, rule.fix, rule.override)), rule_id
        if rule.parameter is not None:
            registry.parameter(rule.parameter)  # raises for an unknown name


def test_every_rule_is_used_by_a_check_and_every_check_names_a_rule():
    """No rule is left without a check, a run's warning
    (tests/test_run_findings.py) or a scenario file limit
    (tests/test_schema_findings.py) that names it, and no warning of the
    pre-run checks is a plain string: each names a rule in the table."""
    source = (Path(scenario_checks.__file__)).read_text(encoding="utf-8")
    package = Path(scenario_checks.__file__).resolve().parents[1]
    used = set()
    for path in package.rglob("*.py"):
        if path.name != "findings.py":  # the table itself
            used |= set(re.findall(r'"([a-z_]+\.[a-z_]+)"(?=[),\s])', path.read_text(encoding="utf-8")))
    assert used & set(RULES) == set(RULES)
    assert "warnings.append(f\"" not in source and "warnings.append(\"" not in source
    for line in source.splitlines():
        if "leaves out ~" in line:  # gravity_fidelity_notes: Explain's notes, not warnings
            continue
        assert not re.match(r"\s+return \[f?\"", line), line


def test_a_finding_reads_as_its_warning_and_carries_its_rule():
    """The warnings of a flagged scenario are the same text as before, each
    with its rule, what it found and the limit it was compared with."""
    warnings = scenario_checks.scenario_warnings(_flagged_scenario())
    assert "berlin-gs: the first pass only comes at 8 h 11 min of a 12 h run" in warnings
    by_rule = {w.rule_id: w for w in warnings}
    late, step = by_rule["passes.late_first"], by_rule["step.long"]
    assert (late.actual, late.limit) == ("0.68 of the run", "0.5")
    assert (step.actual, step.limit) == ("120 s", "60 s")
    assert step.rule.parameter == "checks.long_step_s"
    assert json.loads(json.dumps(warnings)) == [str(w) for w in warnings]  # files hold the text, as before
    copy = pickle.loads(pickle.dumps(step))  # Monte Carlo workers send results between processes
    assert (copy, copy.rule_id, copy.actual, copy.limit) == (step, "step.long", "120 s", "60 s")
    record = step.to_dict()
    assert record["rule_id"] == "step.long" and record["limit"] == "60 s"
    assert record["parameter"] == "checks.long_step_s" and record["message"] == str(step)
    with pytest.raises(KeyError):
        Finding("text", "no.such_rule")


def test_a_failing_check_is_a_finding_of_its_own(monkeypatch):
    """A check that raises reports "check not run" under its own rule."""
    def broken(_scenario):
        raise RuntimeError("boom")

    monkeypatch.setattr(scenario_checks, "_step_warnings", broken)
    warnings = scenario_checks.scenario_warnings(_flagged_scenario())
    failed = [w for w in warnings if w.startswith("check not run: step")]
    assert len(failed) == 1 and failed[0].rule_id == "check.not_run"


def test_the_explanation_gives_the_rule_its_values_and_the_parameter():
    step = next(w for w in scenario_checks.scenario_warnings(_flagged_scenario()) if w.rule_id == "step.long")
    lines = explanation_lines(step)
    assert lines[0] == f"rule step.long: {RULES['step.long'].rule}"
    assert lines[1] == "found 120 s; limit 60 s"
    assert lines[2].startswith("why: ") and lines[3].startswith("fix: ")
    assert lines[4].startswith("override: ") and "checks.long_step_s" in lines[4]
    assert explanation_lines("a plain warning") == []


def test_validate_explain_prints_each_warnings_rule(tmp_path, capsys):
    """``validate --explain`` follows each warning with its rule;
    ``validate`` alone prints the warnings as before."""
    path = tmp_path / "flagged.json"
    _flagged_scenario().save(path)
    assert cli.main(["validate", str(path)]) == 0
    plain = capsys.readouterr().out
    assert "WARNING: berlin-gs: the first pass only comes at 8 h 11 min" in plain and "rule " not in plain
    assert cli.main(["validate", str(path), "--explain"]) == 0
    explained = capsys.readouterr().out
    assert "  rule passes.late_first: " in explained and "  found 0.68 of the run; limit 0.5" in explained
    assert "  rule step.long: " in explained and "checks.long_step_s" in explained
    for line in plain.splitlines():
        assert line in explained.splitlines()  # every plain line is still there
