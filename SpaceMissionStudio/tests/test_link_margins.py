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
"""Comms › Results › Link margins (workspaces review 2026-12, slice C-3,
WK-05): every RF link's margin over the run, read from the recorded
series (analyses.link_margins)."""

from pathlib import Path

import numpy as np
import pytest

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _scenario(number: str):
    from spacemissionstudio.schema import load_scenario

    return load_scenario(next(_TEMPLATES.glob(f"{number}_*.json")))


def _add(result, name: str, time_s, values, unit: str = "-") -> None:
    from spacemissionstudio.engine.results import TimeSeries

    result.add(TimeSeries(name, np.asarray(time_s, dtype=float), (name.rsplit(".", 1)[-1],),
                          np.asarray(values, dtype=float)[:, None], unit))


def test_a_downlink_to_a_station_counts_its_passes_and_its_margin_in_view():
    """Template 26's eo-sat to berlin-gs: two passes of 3 samples each (60 s
    apart), the margin a number only in view; the lowest and mean margin
    over the samples in view, and closed where the margin reaches the
    required margin (link.required_margin_db, 0 dB by default)."""
    from spacemissionstudio.analyses.link_margins import DOWNLINK, link_margins
    from spacemissionstudio.engine.results import ResultSet

    scenario = _scenario("26")
    time_s = np.arange(10) * 60.0  # [s]
    view = np.array([0, 1, 1, 1, 0, 0, 1, 1, 1, 0])
    margin = np.where(view > 0, [0, 6, 8, 10, 0, 0, -2, 4, 8, 0], np.nan)  # [dB]
    result = ResultSet(scenario_name="test")
    _add(result, "berlin-gs.access_to_eo-sat.has_access", time_s, view)
    _add(result, "berlin-gs.access_to_eo-sat.link_margin_db", time_s, margin, "dB")
    (row,) = link_margins(result, scenario)
    assert (row.name, row.kind, row.transmitter, row.receiver) == ("eo-sat to berlin-gs", DOWNLINK, "eo-sat",
                                                                   "berlin-gs")
    assert row.recorded and row.passes == 2
    assert row.in_view_min == pytest.approx(6.0)
    assert row.lowest_db == pytest.approx(-2.0) and row.mean_db == pytest.approx(34.0 / 6.0)
    assert row.closed_percent == pytest.approx(5 / 6 * 100.0)  # only the -2 dB sample is below 0 dB
    assert row.doppler_khz is None and row.data_gbit is None
    assert row.margin_series == "berlin-gs.access_to_eo-sat.link_margin_db"


def test_a_scenario_link_takes_its_recorded_closure_doppler_and_data():
    """Template 49's links: the recorded link_closed, the largest Doppler
    shift and the last data volume of each; a link the run did not record
    has a row that says so."""
    from spacemissionstudio.analyses.link_margins import link_margins
    from spacemissionstudio.engine.results import ResultSet

    scenario = _scenario("49")
    first = scenario.links[0].name
    time_s = np.arange(6) * 10.0  # [s]
    result = ResultSet(scenario_name="test")
    _add(result, f"link.{first}.in_view", time_s, [0, 1, 1, 1, 1, 0])
    _add(result, f"link.{first}.margin", time_s, [np.nan, 5.0, 4.0, 2.0, 1.0, np.nan], "dB")
    _add(result, f"link.{first}.link_closed", time_s, [0, 1, 1, 0, 0, 0])
    _add(result, f"link.{first}.doppler", time_s, [-2000.0, -3000.0, -1000.0, 0.0, 2000.0, 2500.0], "Hz")
    _add(result, f"link.{first}.data_volume", time_s, [0.0, 0.0, 1e9, 2e9, 2e9, 2e9], "bit")
    rows = {row.name: row for row in link_margins(result, scenario)}
    assert list(rows) == [link.name for link in scenario.links]
    row = rows[first]
    assert row.passes == 1 and row.lowest_db == pytest.approx(1.0)
    assert row.closed_percent == pytest.approx(50.0)
    assert row.doppler_khz == pytest.approx(3.0) and row.data_gbit == pytest.approx(2.0)
    others = [row for name, row in rows.items() if name != first]
    assert others and not any(row.recorded for row in others)


def test_without_a_run_every_link_is_listed_unrecorded():
    """No run: a row per RF link, none recorded; no scenario: no row."""
    from spacemissionstudio.analyses.link_margins import link_margins

    scenario = _scenario("49")
    rows = link_margins(None, scenario)
    assert rows and not any(row.recorded for row in rows)
    assert link_margins(None, None) == []
