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
"""Following a thermal solve (thermal coherence review TC-01, TC-02; slice
S1, ``thermal.progress``): the engine reports each case, stage, orbit of
the periodic start and step of a heater's sizing to a monitor, without
changing a single temperature; Cancel stops it at the next checkpoint;
and with ``on_failure`` a case that cannot be solved no longer drops the
cases that can."""

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.schema.thermal import ThermalCaseConfig
from spacemissionstudio.thermal import analysis, progress

from test_thermal_analysis import _scenario  # noqa: E402 -- the same 0.15-day run of template 32

pytestmark = pytest.mark.requires_basilisk


@pytest.fixture(scope="module")
def run():
    scenario = _scenario()
    return scenario, api.run(scenario)


def _watched(scenario, result, **kwargs):
    events = []
    with progress.watching(progress.Monitor(events.append)):
        solved = analysis.analyse(scenario, result, scenario.spacecraft[0].name, **kwargs)
    return solved, events


def test_a_monitor_hears_every_case_stage_and_orbit_and_changes_no_temperature(run):
    """Each case starts and ends in order, numbered of the three; the
    periodic start reports each orbit with what is left to go against the
    tolerance; the temperatures equal those of a solve nobody watches."""
    scenario, result = run
    name = scenario.spacecraft[0].name
    plain = analysis.analyse(scenario, result, name, size_heaters=False)
    watched, events = _watched(scenario, result, size_heaters=False)
    kinds = [e.kind for e in events]
    starts = [e for e in events if e.kind == progress.CASE_START]
    assert [(e.case, e.case_index, e.case_count) for e in starts] == [
        (c.name, k, 3) for k, c in enumerate(plain.cases)]
    assert kinds.count(progress.CASE_DONE) == 3 and progress.CASE_FAILED not in kinds
    assert kinds.index(progress.STAGE) < kinds.index(progress.CASE_START)  # the geometry and fluxes first
    orbits = [e for e in events if e.kind == progress.ORBIT and e.case == plain.cases[0].name]
    assert orbits and [e.orbit for e in orbits] == list(range(1, len(orbits) + 1))
    assert orbits[-1].residual_k < orbits[-1].tolerance_k  # it converged on the last orbit reported
    assert orbits[-1].orbit == plain.cases[0].solution.periodic.orbits
    assert all(e.max_orbits == scenario.spacecraft[0].thermal.solver.max_orbits for e in orbits)
    stages = [e.message for e in events if e.kind == progress.STAGE]
    assert any(m.startswith("solving the run window") for m in stages)
    assert any(m.startswith("checking the time step") for m in stages)
    assert [e.elapsed_s for e in events] == sorted(e.elapsed_s for e in events)
    for a, b in zip(plain.cases, watched.cases, strict=True):
        assert np.array_equal(a.solution.temperature_c, b.solution.temperature_c)


def test_heater_sizing_reports_its_steps_not_the_orbits_of_its_solves(run):
    """Sizing solves the orbit again and again: each step is one event with
    the power tried and the margin to the setpoint, and the orbits of those
    nested solves stay quiet."""
    scenario, result = run
    watched, events = _watched(scenario, result, case_names=["cold"], size_heaters=True)
    steps = [e for e in events if e.kind == progress.SIZING]
    assert steps and {e.heater for e in steps} == {"battery-heater"}
    assert all(e.power_w is not None and e.margin_k is not None for e in steps)
    first_sizing = events.index(steps[0])
    assert not any(e.kind == progress.ORBIT for e in events[first_sizing:])
    assert watched.cases[0].heaters[0].sized_w == pytest.approx(
        min(e.power_w for e in steps if e.margin_k >= 0.0))


def test_cancel_stops_the_solve_at_the_next_checkpoint(run):
    """Cancel asked for after the first orbit: the solve raises
    SolveCancelled before it finishes the first case."""
    scenario, result = run
    events = []
    monitor = progress.Monitor()

    def emit(event):
        events.append(event)
        if event.kind == progress.ORBIT:
            monitor.cancel()

    monitor._emit = emit
    with progress.watching(monitor), pytest.raises(progress.SolveCancelled):
        analysis.analyse(scenario, result, scenario.spacecraft[0].name, size_heaters=False)
    assert [e.kind for e in events].count(progress.ORBIT) == 1
    assert progress.CASE_DONE not in [e.kind for e in events]


def test_without_a_monitor_reporting_costs_nothing_and_cancel_has_nothing_to_stop():
    """Outside watching(), report and checkpoint return at once."""
    progress.report(progress.STAGE, "nobody listens")
    progress.checkpoint()
    progress.begin_case("nominal", 0, 1)
    progress.end_case("done")


def test_with_on_failure_a_bad_case_no_longer_drops_the_others(run):
    """A case whose override names no record cannot be solved: with
    on_failure it is reported, the others are solved, and each solved case
    reaches on_case as soon as it is done. Without on_failure the analysis
    still stops at the bad case, as before."""
    scenario, result = run
    thermal = scenario.spacecraft[0].thermal
    kept = thermal.cases
    thermal.cases = [ThermalCaseConfig("nominal", "nominal"),
                     ThermalCaseConfig("broken", "hot", {"faces[no such part].absorptance": 0.5}),
                     ThermalCaseConfig("cold", "cold")]
    try:
        name = scenario.spacecraft[0].name
        failures, partial = [], []
        watched, events = _watched(scenario, result, size_heaters=False, step_check=False,
                                   on_case=lambda a: partial.append([c.name for c in a.cases]),
                                   on_failure=lambda case, why: failures.append((case, why)))
        assert [c.name for c in watched.cases] == ["nominal", "cold"]
        assert [f[0] for f in failures] == ["broken"] and "no such part" in failures[0][1]
        assert partial == [["nominal"], ["nominal", "cold"]]
        failed = [e for e in events if e.kind == progress.CASE_FAILED]
        assert [e.case for e in failed] == ["broken"]
        with pytest.raises(analysis.ThermalAnalysisError, match="broken"):
            analysis.analyse(scenario, result, name, size_heaters=False, step_check=False)
    finally:
        thermal.cases = kept
