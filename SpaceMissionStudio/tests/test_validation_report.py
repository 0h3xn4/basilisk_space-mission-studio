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
"""The pages of the external validation (docs/validation.md): they equal what
the stored results give, every case has a result inside its limit, every
setting of a scenario has an answer, and every requirement has a feature."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "compliance" / "tools"))

import build_validation_report as report  # noqa: E402


@pytest.fixture(scope="module")
def stored() -> dict:
    return json.loads(report.RESULTS.read_text(encoding="utf-8"))


def test_the_pages_are_what_the_stored_results_give(stored):
    """Nobody changed the pages by hand, and nobody forgot to make them again."""
    for path, text in report.pages(stored).items():
        assert path.read_text(encoding="utf-8") == text, (
            f"{path.name} is out of date: run python compliance/tools/build_validation_report.py")


def test_each_case_has_a_result_and_each_result_a_case(stored):
    """The catalogue has the same cases as the stored results."""
    listed = [case for cases in report.catalogue.AREAS.values() for case in cases]
    assert len(listed) == len(set(listed))
    assert set(listed) == set(report.by_case(stored))


def test_each_difference_is_inside_its_limit(stored):
    """The page says so, so it must hold for each stored difference."""
    assert [row for row in stored["measured"] if row["difference"] > row["tolerance"]] == []


def test_each_comparison_of_the_tests_is_in_the_stored_results(stored):
    """A new or renamed comparison, which the stored results do not have yet."""
    tests = {row["test"] for row in stored["measured"]}
    for path in sorted((ROOT / "tests" / "validation").glob("test_*.py")):
        for name, body in re.findall(r"^def (test_\w+)\(.*?\n(.*?)(?=^def |^@|\Z)", path.read_text(encoding="utf-8"),
                                     re.MULTILINE | re.DOTALL):
            if "agrees(" in body:
                assert f"tests/validation/{path.name}::{name}" in tests, "make the results again (README.md of the external validation)"


def test_each_setting_of_a_scenario_has_an_answer(stored):
    """A new setting needs a comparison, or a line in registry.py that says why it has none."""
    settings = report.settings_of_the_scenario()
    answers = report.answers(stored)
    assert {name: list(fields) for name, fields in answers.items()} == settings
    assert {answer for fields in answers.values() for answer, _why in fields.values()} == set(report.ANSWERS)


def test_a_setting_without_an_answer_is_named(stored):
    """The error names the setting, so its author knows what to add."""
    settings = {**report.settings_of_the_scenario(), "NewConfig": ["new_setting"]}
    with pytest.raises(ValueError, match=r"NewConfig\.new_setting has no answer"):
        report.registry.answers(settings, stored["settings"]["program"], stored["settings"]["published"])


def test_each_requirement_has_a_feature_and_each_feature_known_cases():
    """The functions of the SRS, each in one feature of the page."""
    srs = (ROOT / "compliance" / "docs" / "SRS.md").read_text(encoding="utf-8")
    listed = [requirement for _name, requirements, _cases, _rest in report.catalogue.FEATURES for requirement in requirements.split()]
    assert sorted(listed) == sorted(set(re.findall(r"SRS-(F-\d+)", srs)))
    cases = {case for group in report.catalogue.AREAS.values() for case in group}
    used = {case for _name, _requirements, listed_cases, _rest in report.catalogue.FEATURES for case in listed_cases.split()}
    assert used == cases, "a case without a feature, or an unknown one"


def test_each_outside_program_is_credited_with_its_licence_and_used(stored):
    """Each program that made a reference is on the page with its makers and licence, and none is there unused."""
    used = {program for row in stored["measured"] for program in row["programs"]} | set(report._versions())
    assert used == set(report.catalogue.TOOLS)
    for what, licence, home in report.catalogue.TOOLS.values():
        assert what and licence and home.startswith("https://")


def test_the_largest_difference_of_a_repeated_comparison_is_kept(tmp_path, monkeypatch):
    """Of two runs of a comparison, the page shows the worse one."""
    lines = [{"program": "GMAT R2026a", "test": "tests/validation/test_a.py::test_b[1]"},
             {"case": "ORB-01", "quantity": "position", "difference": 1.0, "tolerance": 10.0, "unit": "m",
              "test": "tests/validation/test_a.py::test_b[1]"},
             {"program": "Orekit 13.1", "test": "tests/validation/test_a.py::test_b[2]"},
             {"case": "ORB-01", "quantity": "position", "difference": 2.34567, "tolerance": 10.0, "unit": "m",
              "test": "tests/validation/test_a.py::test_b[2]"},
             {"settings": {"OrbitConfig": ["type"]}, "test": "tests/validation/test_a.py::test_b[2]"}]
    source = tmp_path / "results.jsonl"
    source.write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
    monkeypatch.setattr(report, "RESULTS", tmp_path / "results.json")
    report.store(source)
    made = json.loads(report.RESULTS.read_text(encoding="utf-8"))
    assert made["measured"] == [{"case": "ORB-01", "quantity": "position", "difference": 2.35, "tolerance": 10.0, "unit": "m",
                                 "programs": ["GMAT", "Orekit"], "test": "tests/validation/test_a.py::test_b"}]
    assert made["settings"]["program"] == {"OrbitConfig": ["type"]}
