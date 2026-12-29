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
"""The SIL stress workflow splits each whole-suite run over two Windows
runners (decision CI-15). On one runner a run took 145 to 165 min, and
one was stopped at the 180 min limit with 100 % done (#647, 2026-12-29)."""

from pathlib import Path

import pytest
import yaml

_WORKFLOW = (Path(__file__).resolve().parents[2] / ".github" / "workflows"
             / "spacemissionstudio-sil-stress.yml")


def unsplit_suite_runs(job: dict) -> list[str]:
    """The ``python -m pytest`` steps of a suite job that do not run only
    their half (``--shard ${{ matrix.half }}/2``), or every step when the
    job's matrix has no two halves."""
    runs = [step["run"] for step in job.get("steps", []) if "python -m pytest" in str(step.get("run", ""))]
    if job.get("strategy", {}).get("matrix", {}).get("half") != [1, 2]:
        return runs
    return [run for run in runs if "--shard ${{ matrix.half }}/2" not in run]


def test_the_check_finds_a_suite_run_on_one_runner():
    """The check names a pytest step without its half, and every step of a
    job whose matrix has no halves."""
    halves = {"strategy": {"matrix": {"run": [1], "half": [1, 2]}},
              "steps": [{"run": "python -m pytest tests -q --shard ${{ matrix.half }}/2 -n auto"},
                        {"run": "python -m pytest tests -q -n 0 -m timing"}]}
    assert unsplit_suite_runs(halves) == ["python -m pytest tests -q -n 0 -m timing"]
    whole = {"strategy": {"matrix": {"run": [1]}}, "steps": halves["steps"][:1]}
    assert unsplit_suite_runs(whole) == [whole["steps"][0]["run"]]


@pytest.mark.skipif(not _WORKFLOW.is_file(), reason="the repository's workflows are not here")
def test_each_sil_stress_suite_run_is_split_over_two_runners():
    """Every pytest step of the SIL stress suite job runs only its half."""
    job = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["suite"]
    assert len([step for step in job["steps"] if "python -m pytest" in str(step.get("run", ""))]) == 3
    assert unsplit_suite_runs(job) == []
