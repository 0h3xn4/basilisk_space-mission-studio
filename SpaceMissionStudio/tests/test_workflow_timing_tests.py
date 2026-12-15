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
"""The timing tests (marker ``timing``, design rule 6) run alone in every
workflow that runs them, and no parallel run includes them (audit CQ-07): beside other
pytest-xdist workers a 50 ms step of ``test_pipeline_view`` took 51 to
58 ms in the crash-loop and SIL stress workflows (2026-12-14)."""

import re
from pathlib import Path

import pytest

_WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def _pytest_runs(text: str) -> list[str]:
    """Each ``python -m pytest`` command of a workflow's text, with its
    continued lines (a trailing backslash or PowerShell backtick) joined."""
    joined = re.sub(r"[\\`]\s*\n\s*", " ", text)
    return [match.group(0) for match in re.finditer(r"python -m pytest [^\n]*", joined)]


def timing_rule_breaches(text: str) -> list[str]:
    """The parallel runs (``-n auto``) of ``tests`` or ``tests/gui`` that do
    not leave out the timing tests."""
    parallel = [run for run in _pytest_runs(text) if "-n auto" in run and re.search(r"pytest tests(/gui)?\s", run)]
    return [run for run in parallel if '-m "not timing"' not in run]


def runs_timing_tests_alone(text: str) -> bool:
    """True when the workflow runs the timing tests in one process."""
    return any("-m timing" in run and "-n 0" in run for run in _pytest_runs(text))


# The workflows that run the timing tests at all; the newest-dependencies
# job (spacemissionstudio-latest-deps.yml) checks compatibility and leaves
# them out.
_RUN_TIMING_TESTS = ("spacemissionstudio.yml", "spacemissionstudio-crash-loop.yml",
                     "spacemissionstudio-sil-stress.yml")


@pytest.mark.skipif(not _WORKFLOWS.is_dir(), reason="the repository's workflows are not here")
def test_every_parallel_suite_run_leaves_the_timing_tests_for_a_run_alone():
    """Each SpaceMissionStudio workflow that runs the tests in parallel
    leaves out the timing tests there and runs them alone afterwards."""
    checked = 0
    for path in sorted(_WORKFLOWS.glob("spacemissionstudio*.yml")):
        text = path.read_text(encoding="utf-8")
        if re.search(r"pytest tests(/gui)?\s[^\n]*-n auto", re.sub(r"[\\`]\s*\n\s*", " ", text)):
            checked += 1
        assert timing_rule_breaches(text) == [], path.name
        assert runs_timing_tests_alone(text) == (path.name in _RUN_TIMING_TESTS), path.name
    assert checked >= 4


def test_the_rule_finds_a_parallel_run_with_the_timing_tests():
    """The check itself: a parallel run without ``-m "not timing"`` is
    found, continued lines count, and the run alone is recognised."""
    assert timing_rule_breaches("run: python -m pytest tests -q -n auto\n") == ["python -m pytest tests -q -n auto"]
    good = ('run: |\n  python -m pytest tests -q -n auto \\\n    -m "not timing"\n'
            "run: python -m pytest tests -q -n 0 -m timing\n")
    assert timing_rule_breaches(good) == [] and runs_timing_tests_alone(good)
    assert not runs_timing_tests_alone("run: python -m pytest tests -q -n auto -m timing\n")
    assert timing_rule_breaches("run: python -m pytest tests/test_sil.py -q -n auto\n") == []
