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
"""Tests for engine.service.SimulationService.run_live() -- the chunked
ExecuteSimulation() variant that streams intermediate ResultSets back via
an on_progress callback so gui.results_widget can show a live-updating
plot while a run is still in flight (see gui.run_worker.RunWorker's
``live`` flag and gui.main_window.MainWindow's "Live Plot" action).

Requires a Basilisk build (marked ``requires_basilisk``; see
tests/conftest.py for the auto-skip behavior in this development sandbox,
which does not have one).
"""

from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_basilisk

SCENARIO_PATH = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "two_body_validation.json"


def test_run_live_reports_progress_and_matches_run():
    """A live run reports progress more than once, never backwards, ending at
    1, with the same series and growing samples, and ends identical to a plain
    run."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(SCENARIO_PATH)
    sc_name = scenario.spacecraft[0].name

    calls = []
    live_service = SimulationService(load_scenario(SCENARIO_PATH))
    live_result = live_service.run_live(lambda partial, fraction: calls.append((partial, fraction)))

    assert len(calls) > 1, "expected more than one chunk over the scenario's duration"

    fractions = [fraction for _, fraction in calls]
    assert fractions == sorted(fractions), "fraction_complete must never go backwards"
    assert fractions[-1] == 1.0
    assert all(0.0 < f <= 1.0 for f in fractions)

    # Series names are fixed from the very first callback -- only the
    # amount of data grows.
    first_partial, _ = calls[0]
    assert set(first_partial.series) == set(live_result.series)

    # Each chunk's data is a strict, growing prefix in time of the final
    # result -- never fewer nor more series, monotonically more samples.
    sample_counts = [len(partial.series[f"{sc_name}.position_N"].time_s) for partial, _ in calls]
    assert sample_counts == sorted(sample_counts)
    assert sample_counts[-1] == len(live_result.series[f"{sc_name}.position_N"].time_s)

    # Running in chunks must not change the actual simulated dynamics --
    # same integrator, same fixed task rate, only the outer stop time
    # differs -- so the final result must match a plain, single-shot run()
    # on an identical scenario exactly.
    plain_service = SimulationService(load_scenario(SCENARIO_PATH))
    plain_result = plain_service.run()

    live_pos = live_result.series[f"{sc_name}.position_N"]
    plain_pos = plain_result.series[f"{sc_name}.position_N"]
    assert np.array_equal(live_pos.time_s, plain_pos.time_s)
    assert np.array_equal(live_pos.data, plain_pos.data)


def test_run_live_rejects_a_duration_too_small_to_simulate():
    """Regression test for an audit finding: sim_settings.validate() only
    requires duration_days > 0, not that it's large enough to survive
    macros.sec2nano() rounding to at least 1 ns -- run_live() used to
    divide by that (possibly zero) nanosecond count to compute
    fraction_complete, raising a bare ZeroDivisionError instead of a
    clear, actionable SimulationServiceError.
    """
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    scenario = load_scenario(SCENARIO_PATH)
    scenario.sim_settings.duration_days = 1e-16  # rounds to 0 ns via macros.sec2nano()

    service = SimulationService(scenario)
    with pytest.raises(SimulationServiceError, match="too small to simulate"):
        service.run_live(lambda partial, fraction: None)


def test_run_live_should_cancel_stops_early_and_raises():
    """The "abort a running simulation" GUI feature (see
    gui.run_worker.RunWorker.request_cancel): should_cancel is checked
    after every chunk, and stopping partway through must not lose the
    data already simulated -- SimulationCancelled carries it.
    """
    from spacemissionstudio.engine.service import SimulationCancelled, SimulationService

    scenario = load_scenario(SCENARIO_PATH)
    sc_name = scenario.spacecraft[0].name
    duration_s = scenario.sim_settings.duration_days * 86400.0

    calls = []

    def should_cancel():
        calls.append(1)
        return len(calls) >= 2  # let one chunk complete, stop after the second

    service = SimulationService(scenario)
    with pytest.raises(SimulationCancelled) as exc_info:
        service.run_live(lambda partial, fraction: None, live_step_s=duration_s / 8.0,
                          should_cancel=should_cancel)

    partial = exc_info.value.partial_result
    assert partial.series  # some data was simulated before cancelling
    full_service = SimulationService(load_scenario(SCENARIO_PATH))
    full_result = full_service.run()
    partial_samples = len(partial.series[f"{sc_name}.position_N"].time_s)
    full_samples = len(full_result.series[f"{sc_name}.position_N"].time_s)
    assert 0 < partial_samples < full_samples


def test_run_live_without_should_cancel_runs_to_completion_as_before():
    """should_cancel=None (the default, matching every pre-existing
    caller) must not change behavior at all.
    """
    from spacemissionstudio.engine.service import SimulationService

    calls = []
    service = SimulationService(load_scenario(SCENARIO_PATH))
    service.run_live(lambda partial, fraction: calls.append(fraction))

    assert calls[-1] == 1.0


def test_run_live_honors_explicit_step():
    """A live step of a quarter of the run gives three to six updates, ending
    at 1."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(SCENARIO_PATH)
    duration_s = scenario.sim_settings.duration_days * 86400.0

    calls = []
    service = SimulationService(scenario)
    service.run_live(lambda partial, fraction: calls.append(fraction), live_step_s=duration_s / 4.0)

    # ~4 chunks requested -> expect roughly that many callbacks (exact
    # count depends on how the dynamics task rate divides the duration,
    # since a chunk can never be shorter than one task tick).
    assert 3 <= len(calls) <= 6
    assert calls[-1] == 1.0


def test_run_live_logs_its_progress_at_debug_only(caplog):
    """UI audit UI-31: a run's progress lines ("run_live: x% complete") are
    DEBUG records, so the window's Log (INFO and above) keeps the records
    that matter; the log file, which takes DEBUG, still has every one. The
    status bar shows the progress itself."""
    import logging

    from spacemissionstudio.engine.service import SimulationService

    caplog.set_level(logging.DEBUG, logger="spacemissionstudio.engine.service")
    fractions = []
    SimulationService(load_scenario(SCENARIO_PATH)).run_live(lambda partial, fraction: fractions.append(fraction))
    progress = [record for record in caplog.records if "% complete" in record.getMessage()]
    assert len(progress) == len(fractions) > 1
    assert {record.levelno for record in progress} == {logging.DEBUG}


@pytest.mark.parametrize("partials", ["every", "chosen", "none"])
def test_the_partial_results_change_nothing_about_the_run(partials, monkeypatch):
    """Whatever ``on_progress`` gets with each part of a run, the results are
    those of a plain run. "none" gives no results on the way and reads them
    once, at the end. A function chooses the parts, and is not asked for the
    last one, which the full results follow (decision FAST-1)."""
    from spacemissionstudio.engine import service as module

    reads = []
    read = module.SimulationService._extract_results
    monkeypatch.setattr(module.SimulationService, "_extract_results", lambda self: reads.append(1) or read(self))
    calls = []
    service = module.SimulationService(load_scenario(SCENARIO_PATH))
    asked = []
    service.partials = partials if partials != "chosen" else (
        lambda read: asked.append(1) or (read() if len(asked) in (1, 5) else None))
    result = service.run_live(lambda partial, fraction: calls.append((partial, fraction)))
    assert [fraction for _, fraction in calls] == sorted(fraction for _, fraction in calls) and calls[-1][1] == 1.0
    given = [partial for partial, _ in calls if partial is not None]
    assert len(reads) == len(given) + 1
    if partials == "every":
        assert len(given) == len(calls)
    elif partials == "none":
        assert not given
    else:
        assert [k for k, (partial, _) in enumerate(calls) if partial is not None] == [0, 4]
        assert len(asked) == len(calls) - 1
    plain = module.SimulationService(load_scenario(SCENARIO_PATH)).run()
    assert list(result.series) == list(plain.series)
    for name, series in plain.series.items():
        assert np.array_equal(result.series[name].time_s, series.time_s), name
        assert np.array_equal(result.series[name].data, series.data), name


def test_a_cancelled_run_without_partial_results_still_gives_what_it_has():
    """Cancel keeps what was simulated, also when no part's results were read."""
    from spacemissionstudio.engine.service import SimulationCancelled, SimulationService

    service = SimulationService(load_scenario(SCENARIO_PATH))
    service.partials = "none"
    seen = []
    with pytest.raises(SimulationCancelled) as cancelled:
        service.run_live(lambda partial, fraction: seen.append(partial), should_cancel=lambda: len(seen) >= 3)
    assert seen == [None] * 3
    times = next(iter(cancelled.value.partial_result.series.values())).time_s
    assert len(times) > 1
