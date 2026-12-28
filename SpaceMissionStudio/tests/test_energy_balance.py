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
"""Power › Energy balance's read-out (workspaces review 2026-12, slice
P-3, WK-03): the run's recorded net power orbit by orbit, set against the
power budget of the equipment list, and the differences it says
(analyses.energy_balance)."""

from pathlib import Path

import numpy as np
import pytest

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _spacecraft(number: str = "26"):
    from spacemissionstudio.schema import load_scenario

    return load_scenario(next(_TEMPLATES.glob(f"{number}_*.json"))).spacecraft[0]


def _result(name: str, time_s, net, charge=None):
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name="test")
    time_s = np.asarray(time_s, dtype=float)  # [s]
    result.add(TimeSeries(f"{name}.battery_net_power", time_s, ("net_power",), np.asarray(net, dtype=float)[:, None],
                          "W"))
    if charge is not None:
        result.add(TimeSeries(f"{name}.battery_charge", time_s, ("charge",), np.asarray(charge, dtype=float)[:, None],
                              "W*hr"))
    return result


def test_the_run_is_read_orbit_by_orbit_with_its_generation_load_and_energy():
    """Template 26's eo-sat (60 W housekeeping load, 300 W*h battery): a net
    power of +10 W in the first orbit and -5 W in the second gives two rows,
    their generation the net plus the load, their energy the net times the
    period, and the lowest charge of each as a share of the capacity."""
    from spacemissionstudio.analyses.energy_balance import energy_balance

    spacecraft = _spacecraft()
    period = 6000.0  # [s]
    time_s = np.linspace(0.0, 2 * period, 241)  # [s] the second orbit's end is a sample
    net = np.where(time_s <= period, 10.0, -5.0)  # [W]
    charge = np.linspace(270.0, 240.0, time_s.size)  # [W*h]
    balance = energy_balance(_result("eo-sat", time_s, net, charge), spacecraft, period)
    assert balance.simulated
    assert [o.number for o in balance.orbits] == [1, 2]
    first, second = balance.orbits
    assert first.load_w == 60.0 and first.net_w == pytest.approx(10.0, abs=0.2)
    assert first.generation_w == pytest.approx(70.0, abs=0.2)
    assert first.energy_wh == pytest.approx(10.0 * period / 3600.0, rel=0.02)
    assert second.net_w == pytest.approx(-5.0, abs=0.2)
    assert first.lowest_charge_percent == pytest.approx(255.0 / 300.0 * 100.0, abs=0.1)
    assert second.lowest_charge_percent == pytest.approx(80.0)
    whole = balance.whole_run()
    assert whole.net_w == pytest.approx(2.5, abs=0.2) and whole.lowest_charge_percent == pytest.approx(80.0)


def test_the_budget_modes_are_set_against_the_generation():
    """Each system mode of template 26's budget is a row: its need with the
    margins, the run's mean generation and the balance; the modes whose
    need the generation does not meet are named."""
    from spacemissionstudio.analyses.energy_balance import energy_balance

    spacecraft = _spacecraft()
    time_s = np.linspace(0.0, 6000.0, 121)  # [s]
    balance = energy_balance(_result("eo-sat", time_s, np.full(time_s.size, 15.0)), spacecraft, 6000.0)
    assert [m.mode for m in balance.modes] == ["safe", "imaging", "downlink"]
    generation = balance.whole_run().generation_w
    assert generation == pytest.approx(75.0)
    for mode in balance.modes:
        assert mode.generation_w == pytest.approx(75.0)
        assert mode.balance_w == pytest.approx(75.0 - mode.budget_w)
    assert balance.budget_average_w == pytest.approx(73.18, abs=0.01)
    assert any("system mode downlink" in text for text in balance.findings)
    assert not any("battery loses" in text for text in balance.findings)


def test_the_findings_say_a_losing_battery_and_a_load_the_budget_does_not_have():
    """A net power below zero over the whole orbits, a generation below the
    budget's duty-cycle average, and a simulated load (65 W) that differs
    from the budget's load (54.70 W) by more than ten per cent are each a
    finding; a run that agrees has none of them."""
    from spacemissionstudio.analyses import energy_balance as module

    spacecraft = _spacecraft()
    time_s = np.linspace(0.0, 6000.0, 121)  # [s]
    spacecraft.power.bus_idle_power_w = 65.0  # [W]
    losing = module.energy_balance(_result("eo-sat", time_s, np.full(time_s.size, -3.0)), spacecraft, 6000.0)
    text = " ".join(losing.findings)
    assert "The battery loses 3.00 W on average over 1 whole orbit" in text
    assert "below the budget's duty-cycle average with margins (73.18 W)" in text
    assert "differs from the budget's duty-cycle average load (54.70 W) by +19 %" in text
    spacecraft.power.bus_idle_power_w = 50.0  # [W] within ten per cent of the budget's load
    agreeing = module.energy_balance(_result("eo-sat", time_s, np.full(time_s.size, 45.0)), spacecraft, 6000.0)
    assert agreeing.findings == []


def test_without_a_run_or_a_period_the_page_still_has_rows_and_says_why():
    """No run: the budget's modes alone, no orbit rows and no finding. A run
    shorter than the period (or no period): one row for the whole run,
    said in a note. A spacecraft without a power system: a note."""
    from spacemissionstudio.analyses.energy_balance import energy_balance

    spacecraft = _spacecraft()
    alone = energy_balance(None, spacecraft)
    assert not alone.simulated and alone.orbits == [] and alone.findings == [] and len(alone.modes) == 3
    time_s = np.linspace(0.0, 1000.0, 11)  # [s]
    short = energy_balance(_result("eo-sat", time_s, np.full(time_s.size, 20.0)), spacecraft, 6000.0)
    assert [o.number for o in short.orbits] == [0]
    assert any("shorter than one orbit" in note for note in short.notes)
    spacecraft.power = None
    unpowered = energy_balance(_result("eo-sat", time_s, np.full(time_s.size, 20.0)), spacecraft, 6000.0)
    assert not unpowered.simulated and any("no power system" in note for note in unpowered.notes)
