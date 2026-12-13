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
"""Validation and integrator accuracy (audit 2026-12, fix thread F6):
SIM-01 (rk2 and euler far off at the default step, with no warning),
SIM-02 (an epoch outside the planetary ephemeris passed validation, then
SPICE ended the process), SIM-10 ('Record every' silently rounded up to
whole steps), SIM-11 (an inclination outside 0 to 180 deg accepted
without a word)."""

import struct
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine import scenario_checks
from spacemissionstudio.engine.findings import RULES
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (PLANETARY_EPHEMERIS_SPAN, Scenario, ScenarioValidationError,
                                                SimSettings)

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES_DIR.glob(f"{prefix}_*.json")))


def _rule_ids(warnings):
    return [getattr(w, "rule_id", None) for w in warnings]


# -- SIM-02: the planetary ephemeris span --------------------------------------------------------


@pytest.mark.parametrize("epoch", ["2700-01-01T00:00:00", "1500-01-01T00:00:00"])
def test_an_epoch_outside_the_planetary_ephemeris_is_refused_with_third_bodies(epoch):
    """Template 02 (Sun and Moon as third bodies) at the year 2700 or 1500:
    refused at validation, naming the ephemeris's span, instead of SPICE
    ending the process at the first step."""
    scenario = _template("02")
    assert set(scenario.gravity.third_body_perturbers) - {scenario.gravity.central_body}
    scenario.epoch_utc = epoch
    with pytest.raises(ScenarioValidationError, match="planetary ephemeris \\(DE430\\)") as caught:
        scenario.validate()
    assert caught.value.finding.rule_id == "schema.ephemeris_span"
    assert "1550-01-01 to 2650-01-24" in str(caught.value)


def test_a_run_that_ends_past_the_ephemeris_is_refused():
    """The whole run counts, not just the epoch: 60 days from 2649-12-01
    ends past 2650-01-24."""
    scenario = _template("02")
    scenario.epoch_utc = "2649-12-01T00:00:00"
    scenario.sim_settings.duration_days = 60.0
    with pytest.raises(ScenarioValidationError, match="ephemeris"):
        scenario.validate()
    scenario.sim_settings.duration_days = 30.0
    scenario.validate()


def test_a_run_with_the_central_body_alone_keeps_any_epoch():
    """Template 01 (two-body, no third bodies) asks SPICE for no state from
    the file, ran at 2700 in the audit, and still validates there."""
    scenario = _template("01")
    assert not set(scenario.gravity.third_body_perturbers) - {scenario.gravity.central_body}
    scenario.epoch_utc = "2700-01-01T00:00:00"
    scenario.validate()


def test_a_file_outside_the_span_is_refused_when_loaded(tmp_path):
    """A scenario file with such an epoch is refused by load_scenario, as
    every other invalid file is."""
    data = _template("02").to_dict()
    data["epoch_utc"] = "2700-01-01T00:00:00"
    path = tmp_path / "late.json"
    import json

    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ScenarioValidationError, match="ephemeris"):
        load_scenario(path)


def _spk_coverage(path):
    """(first, last) of an SPK file's segments, as naive datetimes from
    J2000 TDB (its DAF summaries; no SPICE needed)."""
    with open(path, "rb") as file:
        record = file.read(1024)
        nd, ni = struct.unpack("<ii", record[8:16])
        forward = struct.unpack("<i", record[76:80])[0]
        size = nd + (ni + 1) // 2  # [double] one summary
        spans = []
        while forward:
            file.seek((forward - 1) * 1024)
            block = file.read(1024)
            following, _, count = struct.unpack("<ddd", block[:24])
            for index in range(int(count)):
                start = 24 + index * size * 8
                spans.append(struct.unpack("<dd", block[start:start + 16]))
            forward = int(following)
    j2000 = datetime(2000, 1, 1, 12)
    return (j2000 + timedelta(seconds=max(s[0] for s in spans)), j2000 + timedelta(seconds=min(s[1] for s in spans)))


def test_the_span_lies_inside_the_kernel_the_runs_load():
    """PLANETARY_EPHEMERIS_SPAN is inside every segment of the installed
    de430.bsp, with at least a day to spare at each end (SPICE reads dates
    before 1582 as Julian; TDB is about a minute ahead of UTC)."""
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile, get_path

    try:
        path = get_path(DataFile.EphemerisData.de430)
    except Exception as exc:  # noqa: BLE001 -- not installed here
        pytest.skip(f"de430.bsp not installed: {exc}")
    first, last = _spk_coverage(path)
    span_first, span_last = (datetime.fromisoformat(part) for part in PLANETARY_EPHEMERIS_SPAN)
    assert span_first - first >= timedelta(days=1)
    assert last - span_last >= timedelta(days=1)


def test_a_mission_sequence_is_stopped_at_the_end_of_the_ephemeris():
    """A Mission Sequence can run past the Duration: check_stop_time
    refuses a stop past the ephemeris's end with an error, not SPICE's
    abort of the process."""
    from spacemissionstudio.engine import service

    scenario = _template("02")
    scenario.epoch_utc = "2650-01-01T00:00:00"
    span = service._ephemeris_span(scenario)
    assert span is not None and span[1] == datetime(2650, 1, 24)
    fake = SimpleNamespace(_earth_orientation_span=None, _ephemeris_span=span,
                           check_space_weather=lambda *args, **kwargs: None)
    service.SimulationService.check_stop_time(fake, 22 * 86400 * 10**9)  # inside: no error
    with pytest.raises(service.SimulationServiceError, match="planetary ephemeris"):
        service.SimulationService.check_stop_time(fake, 30 * 86400 * 10**9)
    assert service._ephemeris_span(_template("01")) is None


# -- SIM-01: rk2 and euler ---------------------------------------------------------------------


def test_rk2_at_the_default_step_is_flagged():
    """rk2 at 10 s (the default step): a warning naming the measured error
    and the limit, instead of nothing."""
    scenario = _template("01")
    scenario.sim_settings.integrator = "rk2"
    scenario.sim_settings.dynamics_task_rate_s = 10.0
    warnings = scenario_checks.scenario_warnings(scenario)
    rk2 = [w for w in warnings if w.rule_id == "step.low_order"]
    assert len(rk2) == 1 and "130 km" in rk2[0] and "rkf78" in rk2[0]
    assert (rk2[0].actual, rk2[0].limit) == ("10 s", "0.03 s")
    assert RULES["step.low_order"].parameter == "checks.long_step_rk2_s"


def test_rk2_at_a_short_enough_step_is_not_flagged():
    scenario = _template("01")
    scenario.sim_settings.integrator = "rk2"
    scenario.sim_settings.dynamics_task_rate_s = 0.03
    assert "step.low_order" not in _rule_ids(scenario_checks.scenario_warnings(scenario))


@pytest.mark.parametrize("step_s", [10.0, 0.001])
def test_euler_is_flagged_at_any_step(step_s):
    scenario = _template("01")
    scenario.sim_settings.integrator = "euler"
    scenario.sim_settings.dynamics_task_rate_s = step_s
    scenario.sim_settings.record_interval_s = 600.0
    assert "step.euler" in _rule_ids(scenario_checks.scenario_warnings(scenario))


@pytest.mark.parametrize("integrator", ["rkf45", "rkf78"])
def test_the_adaptive_integrators_keep_the_long_step_rule(integrator):
    """rkf45/rkf78 at 10 s: no step warning; at 120 s: step.long, as before."""
    scenario = _template("01")
    scenario.sim_settings.integrator = integrator
    scenario.sim_settings.dynamics_task_rate_s = 10.0
    scenario.sim_settings.record_interval_s = 600.0
    assert not {"step.low_order", "step.euler", "step.long"} & set(_rule_ids(scenario_checks.scenario_warnings(scenario)))
    scenario.sim_settings.dynamics_task_rate_s = 120.0
    assert "step.long" in _rule_ids(scenario_checks.scenario_warnings(scenario))


def test_rk2_at_ten_seconds_is_far_from_rkf78():
    """What the warning says, measured: a quarter day of template 01 at
    10 s, rk2 against rkf78, is kilometres apart (the audit: 1 947 km after
    a day at 30 s)."""
    from spacemissionstudio.engine.service import SimulationService

    ends = {}
    for integrator in ("rkf78", "rk2"):
        scenario = _template("01")
        scenario.sim_settings.duration_days = 0.25
        scenario.sim_settings.dynamics_task_rate_s = 10.0
        scenario.sim_settings.record_interval_s = 600.0
        scenario.sim_settings.integrator = integrator
        ends[integrator] = SimulationService(scenario).run().series["sat-1.position_N"].data[-1]
    assert np.linalg.norm(ends["rk2"] - ends["rkf78"]) > 1e3  # [m]


# -- SIM-11: inclination outside 0 to 180 deg ---------------------------------------------------


@pytest.mark.parametrize("inclination_deg", [200.0, -10.0])
def test_an_inclination_outside_the_range_is_warned_about(inclination_deg):
    scenario = _template("01")
    scenario.spacecraft[0].orbit.inclination_deg = inclination_deg
    scenario.validate()  # still valid: Basilisk flies the equivalent orbit
    warnings = [w for w in scenario_checks.plausibility_warnings(scenario) if w.rule_id == "orbit.inclination_range"]
    assert len(warnings) == 1 and f"{inclination_deg:g} deg" in warnings[0]


@pytest.mark.parametrize("inclination_deg", [0.0, 97.6, 180.0])
def test_an_inclination_inside_the_range_is_not(inclination_deg):
    scenario = _template("01")
    scenario.spacecraft[0].orbit.inclination_deg = inclination_deg
    assert "orbit.inclination_range" not in _rule_ids(scenario_checks.plausibility_warnings(scenario))


# -- SIM-10: 'Record every' rounded up to whole steps -------------------------------------------


@pytest.mark.parametrize(("step_s", "interval_s", "effective_s"),
                         [(30.0, 45.0, 60.0), (30.0, 100.0, 120.0), (30.0, 60.0, 60.0), (30.0, 0.0, 30.0),
                          (10.0, 5.0, 10.0), (0.1, 0.3, 0.3)])
def test_the_effective_recording_interval(step_s, interval_s, effective_s):
    settings = SimSettings(dynamics_task_rate_s=step_s, record_interval_s=interval_s)
    assert settings.effective_record_interval_s() == pytest.approx(effective_s, abs=1e-12)


def test_an_interval_that_is_not_whole_steps_is_flagged():
    scenario = _template("01")
    scenario.sim_settings.dynamics_task_rate_s = 30.0
    scenario.sim_settings.record_interval_s = 45.0
    rounded = [w for w in scenario_checks.scenario_warnings(scenario) if w.rule_id == "recording.rounded"]
    assert len(rounded) == 1 and "recorded every 60 s" in rounded[0]
    scenario.sim_settings.record_interval_s = 60.0
    assert "recording.rounded" not in _rule_ids(scenario_checks.scenario_warnings(scenario))


def test_the_provenance_records_the_interval_asked_and_used():
    """A run at a 30 s step asked to record every 45 s: the samples are 60 s
    apart, and the provenance says 45 asked, 60 used; a record from before
    (without the fields) still loads."""
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("01")
    scenario.sim_settings.duration_days = 0.05
    scenario.sim_settings.dynamics_task_rate_s = 30.0
    scenario.sim_settings.record_interval_s = 45.0
    result = SimulationService(scenario).run()
    assert set(np.round(np.diff(result.series["sat-1.position_N"].time_s), 6)) == {60.0}
    record = result.provenance.to_dict()
    assert (record["record_interval_s"], record["effective_record_interval_s"]) == (45.0, 60.0)
    del record["record_interval_s"], record["effective_record_interval_s"]
    old = run_store._provenance(record)
    assert old.record_interval_s is None and old.effective_record_interval_s is None


def test_old_files_still_load():
    """Nothing in the file format changes: every template loads and
    round-trips."""
    for path in sorted(_TEMPLATES_DIR.glob("*.json")):
        scenario = load_scenario(path)
        assert Scenario.from_dict(scenario.to_dict()).to_dict() == scenario.to_dict()
