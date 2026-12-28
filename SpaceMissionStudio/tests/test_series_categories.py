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
"""Every series the templates record has a plot category (audit CQ-09:
``plot_categories.py`` decides axis titles and units and was 76 % covered).

The golden files (``tests/golden/``) hold each template's series with its
columns and recorded unit, so this table test needs no run. A series
:func:`plot_categories.categorize` does not know is shown with its raw name
as title and its unit unconverted (``legacy_display``). The series that are
shown that way today are listed below; a new series must get a category,
and a listed one that gets a category leaves the list."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import plot_categories
from spacemissionstudio.engine.results import TimeSeries

_GOLDEN = Path(__file__).resolve().parent / "golden"

# Shown with the fallback display today (December 2026); giving them a
# category changes what the Results plots show, so it is a change of its
# own, not part of this test.
_UNCATEGORIZED = frozenset({
    "disturbance.aero_force", "disturbance.aero_torque", "disturbance.gravity_gradient_torque",
    "disturbance.magnetic_field_body", "disturbance.magnetic_torque", "disturbance.srp_force",
    "disturbance.srp_torque", "disturbance.total_torque", "earth.dcm_PN", "impulsive_burn.delta_v_N",
    "impulsive_burn.position_at_burn_N", "impulsive_burn.velocity_before_burn_N", "phasing_keeping.force",
    "roe_formation.delta_v", "roe_formation.drag_da_rate", "roe_formation.min_rn_separation", "roe_formation.roe",
    "roe_formation.roe_error", "roe_formation.state", "roe_formation.target_index", "shading.cells +y",
    "shading.cells -y", "shading.outer cells +y", "shading.outer cells -y", "shading.power",
})


def _generic(name: str) -> str:
    """A series name without its owner: ``sat-1.position_N`` gives ``position_N``."""
    return re.sub(r"^[^.]+\.", "", name, count=1)


def _recorded() -> dict[str, TimeSeries]:
    """One series of every kind in the golden files (the first file and
    spacecraft that records it), by its full name, as an empty series with
    the recorded columns and unit."""
    found = {}
    for path in sorted(_GOLDEN.glob("*.json")):
        for name, series in json.loads(path.read_text(encoding="utf-8"))["run"]["series"].items():
            if any(_generic(other) == _generic(name) for other in found):
                continue
            columns = series["columns"]
            found.setdefault(name, TimeSeries(name, np.zeros(0), columns, np.zeros((0, len(columns))),
                                              series.get("units", "")))
    return found


_SERIES = _recorded()


def test_the_golden_files_give_series_to_check():
    """A guard: the golden files hold well over a hundred kinds of series."""
    assert len({_generic(name) for name in _SERIES}) > 100


@pytest.mark.parametrize("name", sorted(_SERIES))
def test_each_recorded_series_has_a_category_title_and_unit(name):
    """Each series a template records has a category with a title, a unit
    (the recorded one, converted, or "-" for a ratio) and a plot group,
    unless it is in the list of series shown with the fallback display."""
    series = _SERIES[name]
    display = plot_categories.categorize(name, series)
    if _generic(name) in _UNCATEGORIZED:
        assert display is None, f"{_generic(name)} has a category now: remove it from _UNCATEGORIZED"
        return
    assert display is not None, f"{name} ({series.units}) has no plot category"
    assert display.title and display.unit, display
    assert plot_categories.plot_group(name, series) in plot_categories.PLOT_GROUPS


def test_the_list_of_uncategorized_series_holds_only_recorded_ones():
    """Each entry of the fallback list is a series some template records:
    a renamed or removed one leaves the list."""
    assert _UNCATEGORIZED <= {_generic(name) for name in _SERIES}
