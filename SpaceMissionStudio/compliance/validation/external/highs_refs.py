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
"""References from HiGHS (MIT), the solver of linear programs with whole
numbers in SciPy (BSD): the best plan that the windows allow.

    python highs_refs.py"""

from __future__ import annotations

import json
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import reference_file
from scipy.optimize import Bounds, LinearConstraint, milp

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

MADE_WITH = "highs_refs.py"


def plan() -> None:
    """OPS-02: the pictures of each priority, the most of the first, then of the second, then of the third. The turns of
    the spacecraft are left out, so no plan can have more. The windows are Orekit's (OPS-01)."""
    case = cases.OPERATIONS
    windows = json.loads((reference_file.DATA / "orekit_windows.json").read_text(encoding="utf-8"))["results"]
    step, long = 2.0, case["picture_s"] + case["apart_s"]
    starts = [(k, t) for k, city in enumerate(case["cities"]) for a, b in windows[city[0]]
              for t in np.arange(np.ceil(a / step) * step, b - case["picture_s"] + 1e-9, step)]
    of_city, times = np.array([k for k, _ in starts]), np.array([t for _, t in starts])
    priorities = np.array([case["cities"][k][3] for k in of_city])
    weight = np.array([0.0, 169.0, 13.0, 1.0])[priorities]
    once = [of_city == k for k in range(len(case["cities"]))]
    together = [(times > t - long) & (times <= t) for t in np.unique(times)]
    found = milp(-weight, integrality=np.ones(len(starts)), bounds=Bounds(0, 1),
                 constraints=LinearConstraint(np.array([*once, *together], dtype=float), ub=1.0), options={"time_limit": 120})
    assert found.status == 0, found.message
    taken = found.x > 0.5
    reference_file.write("highs_plan", f"HiGHS in SciPy {version('scipy')}", MADE_WITH, case,
                         {"pictures": [int(np.sum(taken & (priorities == p))) for p in (1, 2, 3)]},
                         "the most pictures of each priority")


if __name__ == "__main__":
    plan()
