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
"""Deep trace (engine.deep_trace; slices TR-R1b-14 to TR-R1b-17,
decisions TR-3 and TR-60 to TR-63): the run again to the time of a sample
gives the recorded sample within 1e-6 of the series' scale, with the
messages that fed the series' module at that time."""

import dataclasses
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import deep_trace
from spacemissionstudio.engine.results import TimeSeries
from spacemissionstudio.schema import load_scenario

_TOOL = Path(__file__).resolve().parent.parent
_TEMPLATES = _TOOL / "spacemissionstudio" / "scenarios" / "templates"
_SHORT_DAYS = 0.02  # [day] a short run keeps the tests fast


def _template(prefix: str):
    """The template whose file name starts with ``prefix``, shortened."""
    scenario = load_scenario(next(_TEMPLATES.glob(prefix + "*.json")))
    scenario.sim_settings.duration_days = min(scenario.sim_settings.duration_days, _SHORT_DAYS)  # [day]
    return scenario


def _run(scenario):
    """The run of ``scenario``, as the app or the command line makes it."""
    from spacemissionstudio.engine.service import SimulationService

    return SimulationService(scenario).run()


def test_the_nearest_sample_is_traced():
    """``sample_index`` gives the sample nearest to the time asked."""
    series = TimeSeries("sat-1.position_N", [0.0, 30.0, 60.0], ("x", "y", "z"), np.zeros((3, 3)), "m")
    assert deep_trace.sample_index(series, 44.0) == 1
    assert deep_trace.sample_index(series, 46.0) == 2
    assert deep_trace.sample_index(series, -5.0) == 0


def test_the_upstream_messages_come_from_the_snapshot():
    """Each output that feeds a reader is listed once, with every input it
    feeds; outputs that feed other modules are left out."""
    snapshot = {"connections": [
        {"source": ["spice", "planetStateOutMsgs[0]"], "target": ["sat", "gravField.planetBodyInMsg"]},
        {"source": ["spice", "planetStateOutMsgs[0]"], "target": ["satDrag", "planetPosInMsg"]},
        {"source": ["atmo", "envOutMsgs[0]"], "target": ["satDrag", "atmoDensInMsg"]},
        {"source": ["spice", "planetStateOutMsgs[1]"], "target": ["eclipse", "sunInMsg"]}]}
    found = deep_trace.upstream_of(snapshot, {"sat", "satDrag"})
    assert found == {("atmo", "envOutMsgs[0]"): ["satDrag.atmoDensInMsg"],
                     ("spice", "planetStateOutMsgs[0]"): ["sat.gravField.planetBodyInMsg",
                                                          "satDrag.planetPosInMsg"]}


@pytest.mark.parametrize("name, reason", [
    ("sat-1.orbit_elements.semi_major_axis", "computed after the run"),
    ("sat-1.station_keeping.delta_v", "SpaceMissionStudio module"),
    ("no.such.series", "no lineage"),
])
def test_a_series_no_basilisk_module_writes_is_refused(name, reason):
    """Only a series a Basilisk module writes (kind C) has a deep trace;
    the others are refused with the reason, before any run."""
    scenario = _template("01_")
    series = TimeSeries(name, [0.0, 30.0], ("v",), np.zeros((2, 1)))
    with pytest.raises(deep_trace.DeepTraceError, match=reason):
        deep_trace.plan(scenario, None, series, 30.0)


def test_a_mission_sequence_and_a_monte_carlo_case_are_refused():
    """A Mission Sequence changes the simulation while it runs, and a Monte
    Carlo case sets its dispersed values on the built simulation: neither
    is made again from the scenario as run."""
    series = TimeSeries("sat-1.position_N", [0.0, 30.0], ("x", "y", "z"), np.zeros((2, 3)), "m")
    sequence = load_scenario(next(_TEMPLATES.glob("08_*.json")))
    name = sequence.spacecraft[0].name
    with pytest.raises(deep_trace.DeepTraceError, match="Mission Sequence"):
        deep_trace.plan(sequence, None, dataclasses.replace(series, name=f"{name}.position_N"), 30.0)
    with pytest.raises(deep_trace.DeepTraceError, match="Monte Carlo case"):
        deep_trace.plan(_template("01_"), {"monte_carlo_case": {"case": 3}}, series, 30.0)


def test_a_debug_run_with_values_set_by_hand_is_refused():
    """TR-R5-19: values set while a debug run was paused are not in the
    scenario as run, so a run again would not be the same run."""
    series = TimeSeries("sat-1.position_N", [0.0, 30.0], ("x", "y", "z"), np.zeros((2, 3)), "m")
    edit = {"t_s": 0.0, "kind": "state", "target": "sat-1: velocity v_BN_N", "field": "v", "index": 0}
    with pytest.raises(deep_trace.DeepTraceError, match="set by hand"):
        deep_trace.plan(_template("01_"), {"debug_edits": [edit]}, series, 30.0)


@pytest.mark.requires_basilisk
def test_the_two_body_template_reproduces_its_sample():
    """Template 01: the run again to t = 600 s gives the recorded position
    within 1e-6 of its scale (TR-3), and names the Earth's state that feeds
    the spacecraft's gravity as the input of the hub."""
    scenario = _template("01_")
    result = _run(scenario)
    series = result.series["sat-1.position_N"]
    fractions = []
    found = deep_trace.inputs_at(scenario, result.provenance, series, 600.0, on_progress=fractions.append)
    assert found.time_s == pytest.approx(600.0)  # [s]
    assert found.index == deep_trace.sample_index(series, 600.0)
    assert found.agrees and found.relative_difference <= 1e-6
    assert found.recorded == tuple(series.data[found.index])
    assert found.module == "sat-1"
    names = {message.name: message for message in found.upstream}
    assert "midStepOrientation_earth.planetOutMsg" in names
    assert names["midStepOrientation_earth.planetOutMsg"].readers == (
        "sat-1.gravField.gravBodies[0].planetBodyInMsg",)
    assert fractions and fractions[-1] == pytest.approx(1.0)
    assert found.to_dict()["agrees"] is True


@pytest.mark.requires_basilisk
def test_the_recorded_seeds_are_used():
    """Template 07's gyro has noise: with the run's seeds the sample
    agrees; with another seed for the gyro it does not. Thus the deep trace
    uses the recorded seeds, not new ones."""
    scenario = _template("07_")
    result = _run(scenario)
    series = result.series["sat-1.sensor.imu-1.gyro"]
    found = deep_trace.inputs_at(scenario, result.provenance, series, 300.0)
    assert found.agrees, found.relative_difference
    key = next(k for k in result.provenance.rng_seeds if k.endswith("imu-1"))
    seeds = dict(result.provenance.rng_seeds, **{key: result.provenance.rng_seeds[key] + 1})
    changed = deep_trace.inputs_at(scenario, {"rng_seeds": seeds}, series, 300.0)
    assert not changed.agrees


class _Payload:
    """A payload as SWIG shows it: plain attributes and one method."""

    def __init__(self):
        self.r_BN_N = [1.0, 2.0, 3.0]
        self.name = "sat"
        self.handle = object()

    def getStructSize(self):
        return 0


class _Message:
    def read(self):
        return _Payload()


class _Recorder:
    """Records ``r_BN_N`` only, at two times."""

    r_BN_N = np.array([[0.0, 0.0, 0.0], [7.0, 8.0, 9.0]])

    def times(self):
        return np.array([0, 30_000_000_000])  # [ns]


def test_a_payload_is_read_field_by_field():
    """A field the recorder has comes from the recorder at the sample; one
    it has not comes from the message, with a note; an uncommon type is
    its repr, with a note; methods are left out."""
    fields = {f.name: f for f in deep_trace.payload_fields(_Message(), _Recorder(), 1)}
    assert set(fields) == {"handle", "name", "r_BN_N"}
    assert fields["r_BN_N"].value == [7.0, 8.0, 9.0] and fields["r_BN_N"].note == ""
    assert fields["r_BN_N"].text == "7, 8, 9"
    assert fields["name"].value == "sat" and "recorder has no such field" in fields["name"].note
    assert fields["handle"].value.startswith("<object") and "uncommon type" in fields["handle"].note
    assert deep_trace.PayloadField("dcm", [[1.0, 0.0], [0.0, 1.0]]).text == "1, 0; 0, 1"


def test_a_time_past_the_first_segment_of_a_long_run_is_refused():
    """A run of 200 days is a chain of segments (engine.long_run). A sample
    in the first segment is traced on that segment, with a note; a sample
    past its end is refused with the reason."""
    from spacemissionstudio.engine import long_run

    scenario = _template("01_")
    scenario.sim_settings.duration_days = 200.0  # [day]
    boundary_s = long_run.segment_lengths_s(scenario)[0]  # [s]
    series = TimeSeries("sat-1.position_N", [0.0, boundary_s, boundary_s + 60.0], ("x", "y", "z"),
                        np.zeros((3, 3)), "m")
    inside = deep_trace.plan(scenario, None, series, boundary_s)
    assert inside.scenario.sim_settings.duration_days == pytest.approx(boundary_s / 86400.0)  # [day]
    assert any("first segment" in note for note in inside.notes)
    with pytest.raises(deep_trace.DeepTraceError, match="past the first segment"):
        deep_trace.plan(scenario, None, series, boundary_s + 60.0)


@pytest.mark.requires_basilisk
def test_the_adcs_template_traces_its_control_torque_to_the_guidance_and_the_wheels():
    """TR-R1b-17: template 07 (ADCS hardware) at t = 300 s. The control
    torque comes from the MRP feedback law; its run again agrees within
    1e-6 of its scale (it agrees to 0.0), and its inputs are the attitude
    guidance error (sigma_BR, omega_BR_B) and the wheels' speeds, field by
    field. The wheels' speeds in turn come from the motor torque command."""
    scenario = _template("07_")
    result = _run(scenario)
    found = deep_trace.inputs_at(scenario, result.provenance, result.series["sat-1.control_torque"], 300.0)
    assert found.agrees and found.relative_difference <= 1e-6, found.relative_difference
    assert found.module == "sat-1_mrpFeedback"
    messages = {message.name: message for message in found.upstream}
    guidance = next(m for name, m in messages.items() if name.endswith(".attGuidanceOutMsg"))
    assert guidance.payload_type == "AttGuidMsgPayload" and guidance.readers == ("sat-1_mrpFeedback.guidInMsg",)
    fields = {f.name: f.value for f in guidance.fields}
    assert len(fields["sigma_BR"]) == 3 and len(fields["omega_BR_B"]) == 3
    wheels = messages["sat-1_reactionWheels.rwSpeedOutMsg"]
    assert wheels.readers == ("sat-1_mrpFeedback.rwSpeedsInMsg",)
    assert "wheelSpeeds" in {f.name for f in wheels.fields}
    speeds = deep_trace.inputs_at(scenario, result.provenance, result.series["sat-1.rw_speeds"], 300.0)
    assert speeds.agrees and speeds.module == "sat-1_reactionWheels"
    assert [m.name for m in speeds.upstream] == ["sat-1_rwMotorTorque.rwMotorTorqueOutMsg"]


@pytest.mark.requires_basilisk
def test_the_drag_template_returns_the_atmospheres_payload():
    """Template 22 flies with drag: the inputs of its state at t = 900 s
    hold the atmosphere's payload (a density of low Earth orbit), the
    wind's and the Sun's, each field by field, and the sample agrees."""
    scenario = _template("22_")
    result = _run(scenario)
    name = scenario.spacecraft[0].name
    found = deep_trace.inputs_at(scenario, result.provenance, result.series[f"{name}.position_N"], 900.0)
    assert found.agrees, found.relative_difference
    messages = {message.name: message for message in found.upstream}
    atmosphere = messages["msisAtmosphere.envOutMsgs[0]"]
    assert atmosphere.payload_type == "AtmoPropsMsgPayload"
    assert atmosphere.readers == (f"{name}Drag.atmoDensInMsg",)
    fields = {f.name: f.value for f in atmosphere.fields}
    assert 1e-16 < fields["neutralDensity"] < 1e-9  # [kg/m^3]
    assert fields["localTemp"] > 0.0  # [K]
    assert "zeroWind.envOutMsgs[0]" in messages
    sun = {f.name: f.value for f in messages["midStepOrientation_sun.planetOutMsg"].fields}
    assert sun["PlanetName"] == "sun"
    assert np.linalg.norm(sun["PositionVector"]) > 1.4e11  # [m]
    record = found.to_dict()["upstream"]
    assert any(f["name"] == "neutralDensity" for m in record for f in m["fields"])


@pytest.mark.requires_basilisk
def test_a_cancel_stops_the_run():
    """``should_cancel`` is checked during the run; True raises
    ``DeepTraceCancelled``."""
    scenario = _template("01_")
    result = _run(scenario)
    with pytest.raises(deep_trace.DeepTraceCancelled):
        deep_trace.inputs_at(scenario, result.provenance, result.series["sat-1.position_N"], 600.0,
                             should_cancel=lambda: True)
