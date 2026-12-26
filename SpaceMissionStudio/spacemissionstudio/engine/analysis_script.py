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
"""The script that **Copy as script** puts on the clipboard: an analysis
page's numbers again, from the Python API (release R3, slices TR-R3-19
and TR-R3-20, decision TR-133).

:func:`analysis_script` writes a short program: the scenario's values
as Python literals (the same ``SCENARIO`` and ``PARAMETERS`` as an
exported script, so values not saved yet are in it too), a run of the
scenario when the page took its numbers from a run, the API call with
the page's options, and one ``print`` per figure that the page shows.
It needs no Basilisk to write.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

from .script_literals import literal, parameters_of


@dataclass(frozen=True)
class Figure:
    """A figure of the page that the script prints: its label (with its
    unit) and the Python expression of its value."""

    label: str
    expression: str


def analysis_script(title: str, scenario, base_dir, call: str, arguments: dict, figures: list[Figure],
                    run=None, prelude: list[str] | None = None, subject: str = "scenario",
                    guarded: bool = False) -> str:
    """The program that gives ``title`` (a page's analysis) again:
    ``found = <call>(scenario, **arguments)`` after the scenario's values,
    then one line per figure. ``run``: the scenario of the run that the
    page took numbers from (``scenario`` itself, or the last run's
    scenario when the editor changed since), made again as ``result``
    (its scenario is ``run_scenario``), which ``arguments`` can name.
    ``call`` is an API function (``api.lifetime``) or another importable
    function; ``prelude`` holds the import lines it needs. ``arguments``
    maps each keyword to its Python source; ``subject`` is the source of
    the call's first argument (default: the scenario). ``guarded``: the
    work under ``if __name__ == "__main__":``, for a call that starts
    worker processes, which import the file again (a Monte Carlo batch)."""
    base_dir = base_dir if base_dir is not None else getattr(scenario, "_base_dir", None)  # the file's folder
    folder = None if base_dir is None else str(Path(base_dir).resolve())
    lines = [
        "#!/usr/bin/env python3",
        f"# SpaceMissionStudio: {title}, as the page computed it (Copy as script).",
        "# Run it with the Python that has SpaceMissionStudio and Basilisk installed.",
        "",
        "from spacemissionstudio import api",
        "from spacemissionstudio.engine import script_export",
        *(prelude or []),
        "",
        "SCENARIO = " + literal(scenario.to_dict()),
        "PARAMETERS = " + literal(parameters_of(scenario)),
        f"SCENARIO_FOLDER = {folder!r}  # where the scenario's relative paths are read",
        "",
        "scenario = script_export.scenario_from_values(SCENARIO, PARAMETERS, base_dir=SCENARIO_FOLDER)",
    ]
    if run is not None:
        if run is scenario or run.to_dict() == scenario.to_dict():
            lines.append("run_scenario = scenario")
        else:
            lines += ["", "# The last run was of these values (the scenario changed since):",
                      "RUN_SCENARIO = " + literal(run.to_dict()),
                      "RUN_PARAMETERS = " + literal(parameters_of(run)),
                      "run_scenario = script_export.scenario_from_values(RUN_SCENARIO, RUN_PARAMETERS, "
                      "base_dir=SCENARIO_FOLDER)"]
        lines.append("result = api.run(run_scenario, allow_scripts=True)  # the run the page took numbers from; "
                     "it runs the scenario's script blocks")
    keywords = "".join(f", {key}={value}" for key, value in arguments.items())
    lines.append(f"found = {call}({subject}{keywords})")
    lines += [f"print({figure.label!r}, {figure.expression})" for figure in figures]
    if guarded:
        start = lines.index(next(line for line in lines if line.startswith("SCENARIO = ")))
        lines = (lines[:start] + ['if __name__ == "__main__":  # the batch\'s worker processes import this file again']
                 + [f"    {line}" if line else "" for line in lines[start:]])
    return "\n".join(lines) + "\n"


def with_spacecraft(scenario, spacecraft):
    """A copy of ``scenario`` with its spacecraft of ``spacecraft``'s name
    replaced by a copy of ``spacecraft`` (the one a page computed from,
    which can hold edits that the scenario has not taken yet)."""
    found = copy.deepcopy(scenario)
    found.spacecraft = [copy.deepcopy(spacecraft) if sc.name == spacecraft.name else sc for sc in found.spacecraft]
    return found


def value(item) -> str:
    """``item`` as Python source (a number exact, text quoted)."""
    return literal(item)


@dataclass(frozen=True)
class ComparedRun:
    """A run that Results › Compare shows: its label, its scenario as it
    ran (``Scenario.to_dict()``), the project parameters it ran with
    (``{name: value}``) and the folder its relative paths are read from
    (None: not known)."""

    label: str
    scenario: dict
    parameters: dict
    folder: str | None


def comparison_script(runs: list[ComparedRun]) -> str:
    """The program that gives Results › Compare again (Copy as script,
    decision TR-135): each run's scenario run again, then ``api.compare``
    of the first (the base) with each other run, and one ``print`` per
    figure of the summary (the base's value, the run's value, the
    difference) and per event (count and minutes)."""
    names = ", ".join(run.label for run in runs)
    lines = [
        "#!/usr/bin/env python3",
        f"# SpaceMissionStudio: the comparison of {names}, as Results › Compare showed it (Copy as script).",
        "# Run it with the Python that has SpaceMissionStudio and Basilisk installed.",
        "",
        "from spacemissionstudio import api",
        "from spacemissionstudio.engine import script_export",
        "",
        "# Each run: its label, its scenario's values as it ran, the project parameters it ran with, and the",
        "# folder that the scenario's relative paths are read from. The first is the base.",
        "RUNS = [",
    ]
    for run in runs:
        folder = None if run.folder is None else str(Path(run.folder).resolve())
        lines += [f"    ({run.label!r},", "     " + literal(run.scenario) + ",",
                  "     " + literal(run.parameters) + ",", f"     {folder!r}),"]
    lines += [
        "]",
        "",
        "ran = []",
        "for label, values, parameters, folder in RUNS:",
        "    scenario = script_export.scenario_from_values(values, parameters, base_dir=folder)",
        "    ran.append((label, scenario, api.run(scenario, allow_scripts=True)))  # it runs the script blocks",
        "base_label, base_scenario, base_result = ran[0]",
        "for label, scenario, result in ran[1:]:",
        "    found = api.compare(base_scenario, base_result, scenario, result)",
        "    for _key, figure, unit, first, second in found.figures:",
        "        if label == ran[1][0]:",
        "            print(f\"{figure} [{unit}], {base_label}\", first)",
        "        print(f\"{figure} [{unit}], {label}\", second)",
        "        if first is not None and second is not None:",
        "            print(f\"{figure} [{unit}], {label} - {base_label}\", second - first)",
        "    for event, (first_count, first_minutes), (count, minutes) in found.events:",
        "        if label == ran[1][0]:",
        "            print(f\"{event}: count, {base_label}\", first_count)",
        "            print(f\"{event}: total [min], {base_label}\", first_minutes)",
        "        print(f\"{event}: count, {label}\", count)",
        "        print(f\"{event}: total [min], {label}\", minutes)",
    ]
    return "\n".join(lines) + "\n"
