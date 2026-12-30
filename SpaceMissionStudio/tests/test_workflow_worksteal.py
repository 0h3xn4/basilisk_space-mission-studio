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
"""Every SpaceMissionStudio workflow that runs the whole suite (or the
GUI part) in parallel lets an idle worker take queued tests, and names
the slowest tests (decision CI-14). Without it the nightly crash-loop GUI
suite sat 35 to 43 min in its last few percent and hit its 120 min limit
(2026-12-29)."""

import re
from pathlib import Path

import pytest

from test_workflow_timing_tests import _pytest_runs

_WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def worksteal_breaches(text: str) -> list[str]:
    """The parallel runs (``-n auto``) of ``tests`` or ``tests/gui`` without
    ``--dist worksteal`` or without a durations report (``--durations``,
    or ``--record-durations`` with ``scripts/test_durations.py report``)."""
    parallel = [run for run in _pytest_runs(text) if "-n auto" in run and re.search(r"pytest tests(/gui)?\s", run)]
    return [run for run in parallel if "--dist worksteal" not in run or "durations" not in run]


def test_the_check_finds_a_parallel_run_that_does_not_steal_work():
    """The check names a parallel suite run without ``--dist worksteal``
    and passes one with it and ``--durations``."""
    assert worksteal_breaches("run: python -m pytest tests/gui -q -n auto -m \"not timing\"\n")
    assert not worksteal_breaches("run: python -m pytest tests -q -n auto --dist worksteal --durations=25\n")
    assert not worksteal_breaches("run: python -m pytest tests -q -n 0 -m timing\n")


@pytest.mark.skipif(not _WORKFLOWS.is_dir(), reason="the repository's workflows are not here")
def test_every_parallel_suite_run_steals_work_and_names_the_slowest_tests():
    """Each SpaceMissionStudio workflow's parallel run of the suite uses
    ``--dist worksteal`` and prints the slowest tests."""
    checked = 0
    for path in sorted(_WORKFLOWS.glob("spacemissionstudio*.yml")):
        breaches = worksteal_breaches(path.read_text(encoding="utf-8"))
        assert not breaches, f"{path.name}: {breaches}"
        checked += 1
    assert checked >= 5
