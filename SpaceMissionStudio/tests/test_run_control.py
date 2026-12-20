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
"""Step and inspect in a debug run (``engine.run_control``; slices TR-R5-01
to TR-R5-06, TR-R5-11 and TR-R5-12): the breakpoints as data, the
conditions, the events, and, with Basilisk, that a normal run builds no
debug part, that a debug run (also paused and stepped) gives the normal
run's series bit for bit, and that pause, step, run to, breakpoints,
cancel, the message and state reader and segmented runs work."""

import queue
import threading
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine import run_control as rc
from spacemissionstudio.engine.run_control import Breakpoint, DebugError, DebugSession
from spacemissionstudio.engine.watch_probe import WatchField

_STATE = WatchField("my-sat", "scStateOutMsg", "r_BN_N", 0)


# -- breakpoints as data ----------------------------------------------------------------------------------
def test_each_kind_of_breakpoint_goes_to_plain_data_and_back():
    """Time, event and condition breakpoints keep their kind, values and
    enabled flag through ``to_dict``/``from_dict`` (the saved list, TR-R5-13)."""
    for breakpoint in (Breakpoint(kind="time", time_s=120.5),  # [s]
                       Breakpoint(kind="event", event=rc.ECLIPSE_ENTRY, spacecraft="sat-1", enabled=False),
                       Breakpoint(kind="event"),
                       Breakpoint(kind="condition", field=_STATE, test=rc.CROSSES, value=-2.5e6)):  # [m]
        back = Breakpoint.from_dict(breakpoint.to_dict())
        assert back.to_dict() == breakpoint.to_dict()
        assert back.text == breakpoint.text


@pytest.mark.parametrize("data", [{"kind": "time", "time_s": -1.0}, {"kind": "event", "event": "lunch"},
                                  {"kind": "condition", "field": "a/b/c", "test": "near", "value": 1.0},
                                  {"kind": "condition", "field": "a/b", "value": 1.0},
                                  {"kind": "teleport"}, {"time_s": 3.0}])
def test_a_breakpoint_that_is_not_complete_is_refused(data):
    """A stored breakpoint with a missing or wrong kind, time, event or condition is refused."""
    with pytest.raises(ValueError):
        Breakpoint.from_dict(data)


def test_a_condition_holds_at_the_step_where_it_becomes_true():
    """Above and below hold when they become true (also at the first step
    checked), not at every step after; crosses holds between two steps on
    either side of the value, or on reaching it."""
    holds = rc._condition_holds
    assert holds(rc.ABOVE, 1.0, None, 2.0) and holds(rc.ABOVE, 1.0, 0.5, 1.5)
    assert not holds(rc.ABOVE, 1.0, 1.5, 2.0) and not holds(rc.ABOVE, 1.0, 0.5, 1.0)
    assert holds(rc.BELOW, 1.0, None, 0.0) and holds(rc.BELOW, 1.0, 1.5, 0.5) and not holds(rc.BELOW, 1.0, 0.5, 0.2)
    assert holds(rc.CROSSES, 0.0, -1.0, 1.0) and holds(rc.CROSSES, 0.0, 1.0, -1.0) and holds(rc.CROSSES, 0.0, 1.0, 0.0)
    assert not holds(rc.CROSSES, 0.0, None, 1.0) and not holds(rc.CROSSES, 0.0, 1.0, 2.0)
    assert not holds(rc.ABOVE, 1.0, None, float("nan"))


def test_controls_that_need_a_paused_run_say_so():
    """Before the run pauses: Step, Continue and a read are refused with
    the reason; Run to refuses a time that is not after the stop."""
    session = DebugSession()
    for control in (session.step, session.continue_, session.run_to_event, session.run_to_command):
        with pytest.raises(DebugError, match="not paused"):
            control()
    with pytest.raises(DebugError, match="pause it first"):
        session.submit(rc.read_states)
    session.stop = rc.Stop(rc.PAUSE, 50.0, "", "paused")
    with pytest.raises(ValueError, match="not after"):
        session.run_to_time(10.0)  # [s]


class _Msg:
    """A linked output message whose payload a test sets."""

    def __init__(self, **payload):
        self.payload = SimpleNamespace(**payload)

    def isLinked(self):  # noqa: N802 -- Basilisk's name
        return True

    def read(self):
        return self.payload


def test_the_event_detector_sees_passes_eclipses_burns_and_mode_changes():
    """Edges from one step to the next: a pass starts and ends, the
    eclipse starts below full sunlight, a thruster fires, an impulsive
    burn is added, the attitude entry changes. The first step only
    seeds the state."""
    access, eclipse, thruster = _Msg(hasAccess=0), _Msg(shadowFactor=1.0), _Msg(thrustFactor=0.0)
    timeline = SimpleNamespace(active=-1)
    handle = SimpleNamespace(sc_object=SimpleNamespace(ModelTag="sat-1"), eclipse_out_msg=eclipse,
                             thruster_effector=SimpleNamespace(thrusterOutMsgs=[thruster]), attitude_timeline=timeline)
    service = SimpleNamespace(spacecraft_handles={"sat-1": handle}, _access_out_msgs={("gs-1", "sat-1"): access},
                              _impulsive_burns={})
    detector = rc._EventDetector(service)
    assert detector.events() == []
    access.payload.hasAccess, eclipse.payload.shadowFactor = 1, 0.4
    assert {(e.kind, e.spacecraft, e.detail) for e in detector.events()} == {
        (rc.PASS_START, "sat-1", "gs-1"), (rc.ECLIPSE_ENTRY, "sat-1", "")}
    thruster.payload.thrustFactor, timeline.active = 1.0, 0
    service._impulsive_burns["sat-1"] = [object()]
    kinds = sorted(e.kind for e in detector.events())
    assert kinds == sorted([rc.BURN_START, rc.MODE_CHANGE, rc.BURN_START])
    access.payload.hasAccess, eclipse.payload.shadowFactor, thruster.payload.thrustFactor = 0, 1.0, 0.0
    assert {e.kind for e in detector.events()} == {rc.PASS_END, rc.ECLIPSE_EXIT, rc.BURN_END}
    assert detector.events() == []


# -- with Basilisk ------------------------------------------------------------------------------------------
def _template(name, days):
    from spacemissionstudio import api

    scenario = api.load(api.template(name))
    scenario.sim_settings.duration_days = days  # [day]
    return scenario


def _identical(a, b):
    assert set(a.series) == set(b.series)
    for name in a.series:
        np.testing.assert_array_equal(a.series[name].time_s, b.series[name].time_s, err_msg=name)
        np.testing.assert_array_equal(a.series[name].data, b.series[name].data, err_msg=name)
    assert a.warnings == b.warnings
    assert a.provenance.rng_seeds == b.provenance.rng_seeds


class _Run:
    """A debug run on a thread: :meth:`next_stop` waits for its next stop
    (None once it ended); :meth:`result` waits for its end."""

    def __init__(self, scenario, session=None, *, mission=False, **kwargs):
        from spacemissionstudio.engine.service import SimulationService

        self.stops: queue.Queue = queue.Queue()
        self.session = session or DebugSession(**kwargs)
        self.session.on_stop = self.stops.put
        self.session.on_end = lambda: self.stops.put(None)
        self.service = SimulationService(scenario)
        self.service.debug = self.session
        self.outcome: dict = {}

        def work():
            try:
                if mission:
                    from spacemissionstudio.engine.mission_engine import MissionEngine

                    self.outcome["result"], _ = MissionEngine(
                        scenario, service=self.service, should_cancel=self.session.should_cancel,
                        on_step=self.session.at_command).run()
                else:
                    self.outcome["result"] = self.service.run_live(lambda _p, _f: None,
                                                                   should_cancel=self.session.should_cancel)
            except BaseException as error:  # noqa: BLE001 - the test reads it
                self.outcome["error"] = error
            finally:
                self.session.ended()

        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def next_stop(self, timeout=120.0):  # [s]
        return self.stops.get(timeout=timeout)

    def result(self, timeout=300.0):  # [s]
        self.thread.join(timeout)
        assert not self.thread.is_alive()
        if "error" in self.outcome:
            raise self.outcome["error"]
        return self.outcome["result"]


@pytest.mark.requires_basilisk
def test_a_normal_run_builds_no_debug_part():
    """TR-4: without a debug session no probe is in the task and no
    Cancel event is in the simulation."""
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(_template("22_starter_first_leo_satellite", 0.001))
    service.build()
    tags = [model.ModelTag for task in service.scSim.TaskList for model in task.TaskModels]
    assert rc.watch_probe.PROBE_TAG not in tags
    assert rc.CANCEL_EVENT not in service.scSim.eventMap


@pytest.mark.requires_basilisk
def test_a_debug_run_not_paused_gives_the_normal_run_bit_for_bit():
    """Template 22: a debug run with a watch and breakpoints that never
    hold has every series, warning and seed of the normal run; the probe
    has no seed and is not in the provenance."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("22_starter_first_leo_satellite", 0.05)
    plain = SimulationService(scenario).run_live(lambda _p, _f: None)
    run = _Run(scenario, stop_at_start=False, watches=[_STATE],
               breakpoints=[Breakpoint(kind="time", time_s=1.0e7),  # [s] after the end
                            Breakpoint(kind="condition", field=_STATE, test=rc.ABOVE, value=1.0e9)])  # [m]
    debugged = run.result()
    assert run.next_stop() is None
    _identical(plain, debugged)
    assert rc.watch_probe.PROBE_TAG not in debugged.provenance.rng_seeds
    assert run.session.cost_per_step_us() > 0.0


@pytest.mark.requires_basilisk
def test_pause_step_and_run_to_stop_where_asked_and_change_no_result():
    """Template 06 (0.1 s step): the run stops at its start (t = 0), each
    Step runs one task step, Run to 0.35 s stops at the first step at or
    after it (0.4 s), Pause stops at the next step; read while paused; the
    series equal an uninterrupted run, bit for bit (TR-R5-02, TR-R5-03)."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("06_attitude_pointing_basic", 0.002)
    plain = SimulationService(scenario).run_live(lambda _p, _f: None)
    run = _Run(scenario)
    stop = run.next_stop()
    assert (stop.reason, stop.t_s, stop.utc) == (rc.START, 0.0, "2030-01-01T00:00:00.000Z")
    for expected_s in (0.1, 0.2, 0.3):  # [s]
        run.session.step()
        stop = run.next_stop()
        assert stop.reason == rc.STEP and stop.t_s == pytest.approx(expected_s)
    run.session.run_to_time(0.35)  # [s]
    stop = run.next_stop()
    assert stop.reason == rc.TIME and stop.t_s == pytest.approx(0.4)
    position = run.session.submit(rc.read_states).result(30)["sat-1"][0]
    assert position["name"] == "position r_BN_N" and position["unit"] == "m" and len(position["value"]) == 3
    run.session.continue_()
    run.session.pause()
    stop = run.next_stop()
    assert stop.reason == rc.PAUSE and stop.t_s > 0.4
    run.session.continue_()
    _identical(plain, run.result())


@pytest.mark.requires_basilisk
def test_breakpoints_stop_at_the_first_step_where_they_hold():
    """Template 22 (30 s step): a time breakpoint at 100 s stops at 120 s;
    a condition (x crosses 0) at the first step where x changed sign; the
    eclipse entry and the pass start at their first samples in the results
    (TR-R5-11, TR-R5-12)."""
    scenario = _template("22_starter_first_leo_satellite", 0.05)
    plain = _Run(scenario, stop_at_start=False).result()
    x = plain.series["my-sat.position_N"].data[:, 0]  # [m]
    t = plain.series["my-sat.position_N"].time_s  # [s]
    crossing_s = t[int(np.flatnonzero(np.sign(x[1:]) != np.sign(x[:-1]))[0]) + 1]
    light = plain.series["my-sat.eclipse.illumination_factor"]
    access = plain.series["berlin-gs.access_to_my-sat.has_access"]
    eclipse_s = light.time_s[int(np.flatnonzero(light.data < 1.0)[0])]
    pass_s = access.time_s[int(np.flatnonzero(access.data > 0.5)[0])]
    run = _Run(scenario, stop_at_start=False, breakpoints=[
        Breakpoint(kind="time", time_s=100.0),  # [s]
        Breakpoint(kind="condition", field=_STATE, test=rc.CROSSES, value=0.0),  # [m]
        Breakpoint(kind="event", event=rc.ECLIPSE_ENTRY, spacecraft="my-sat"),
        Breakpoint(kind="event", event=rc.PASS_START)])
    found = {}
    while (stop := run.next_stop()) is not None:
        found.setdefault(stop.breakpoint, stop)
        run.session.continue_()
    run.result()
    assert found[1].t_s == pytest.approx(120.0)
    assert found[2].t_s == crossing_s and "now" in found[2].detail
    assert abs(found[3].t_s - eclipse_s) <= 30.0 and found[3].event.kind == rc.ECLIPSE_ENTRY  # [s] one step
    assert abs(found[4].t_s - pass_s) <= 30.0 and found[4].event.detail == "berlin-gs"  # [s]
    assert [b.hits for b in run.session.breakpoints()][:1] == [1]


@pytest.mark.requires_basilisk
def test_run_to_next_event_and_the_message_reader():
    """Run to next event stops at the next pass or eclipse edge; while
    paused, the output messages are listed with their producers and the
    spacecraft state's payload is read with units (TR-R5-05, TR-R5-06)."""
    run = _Run(_template("22_starter_first_leo_satellite", 0.05))
    assert run.next_stop().reason == rc.START
    run.session.run_to_event()
    stop = run.next_stop()
    assert stop.reason == rc.EVENT and stop.event.kind == rc.PASS_START and stop.t_s > 0.0
    found = run.session.submit(rc.messages).result(30)
    state = next(m for m in found if m["message"] == "scStateOutMsg" and m["module"] == "my-sat")
    assert state["module"] == "my-sat" and state["spacecraft"] == "my-sat" and state["linked"]
    assert all(m["module"] != rc.watch_probe.PROBE_TAG for m in found)
    payload = run.session.submit(lambda s: rc.read_message(s, "my-sat", "scStateOutMsg")).result(30)
    r_field = next(f for f in payload["fields"] if f["name"] == "r_BN_N")
    assert r_field["unit"] == "m" and payload["t_s"] == stop.t_s
    states = run.session.submit(rc.read_states).result(30)["my-sat"]
    np.testing.assert_array_equal(r_field["value"], states[0]["value"])
    assert ("r_BN_N", 0, "m") in rc.numeric_fields(payload["fields"])
    run.session.cancel()
    from spacemissionstudio.engine.service import SimulationCancelled

    with pytest.raises(SimulationCancelled):
        run.result()


@pytest.mark.requires_basilisk
def test_cancel_while_paused_ends_the_run_at_once():
    """Cancel while paused: the run ends as a cancelled run within the
    Cancel event's steps, not at the end of its chunk; its partial result
    goes no further than that (TR-R5-04)."""
    from spacemissionstudio.engine.service import SimulationCancelled

    run = _Run(_template("22_starter_first_leo_satellite", 0.2))
    run.next_stop()
    run.session.run_to_time(600.0)  # [s]
    assert run.next_stop().t_s == 600.0
    run.session.cancel()
    with pytest.raises(SimulationCancelled) as caught:
        run.result()
    end_s = caught.value.partial_result.series["my-sat.position_N"].time_s[-1]  # [s]
    assert 600.0 <= end_s <= 600.0 + 30.0 * rc.CANCEL_CHECK_STEPS  # [s]


@pytest.mark.requires_basilisk
def test_a_mission_sequence_pauses_before_each_command():
    """Template 08: Run to next command stops before each command of the
    sequence; the results equal a run not paused."""
    from spacemissionstudio.engine.mission_engine import MissionEngine
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("08_mission_sequence_orbit_raise", 1.0)
    plain, _ = MissionEngine(scenario, service=SimulationService(scenario)).run()
    run = _Run(scenario, mission=True)
    commands = []
    while (stop := run.next_stop()) is not None:
        if stop.reason == rc.COMMAND:
            commands.append(stop.detail)
        run.session.run_to_command()
    total = sum(1 for command in scenario.mission_sequence if command.enabled)
    assert len(commands) == total and commands[0].startswith(f"before Mission Sequence command 1 of {total}")
    _identical(plain, run.result())


@pytest.mark.requires_basilisk
def test_one_session_runs_across_the_segments_of_a_long_run(monkeypatch):
    """A run split into segments (engine.long_run): one session, its
    times go on across the segments, a time breakpoint in the third
    segment stops there, and the results equal the normal run's."""
    from spacemissionstudio.engine import long_run
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SimSettings, SpacecraftConfig

    monkeypatch.setattr(long_run, "SEGMENT_DAYS", 0.25)  # [day]
    monkeypatch.setattr(SimSettings, "_MAX_SINGLE_RUN_DAYS", 0.25)  # [day]
    scenario = Scenario(name="long", epoch_utc="2030-01-01T00:00:00",
                        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=30.0),
                        spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
                            type="classical_elements", semi_major_axis_km=6778.0, eccentricity=0.0,  # [km]
                            inclination_deg=97.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))])
    plain = SimulationService(scenario).run_live(lambda _p, _f: None)
    run = _Run(scenario, stop_at_start=False, breakpoints=[Breakpoint(kind="time", time_s=0.6 * 86400.0)])  # [s]
    stop = run.next_stop()
    assert stop.t_s == pytest.approx(0.6 * 86400.0, abs=30.0) and stop.utc.startswith("2030-01-01T14:")
    run.session.continue_()
    assert run.next_stop() is None
    _identical(plain, run.result())


@pytest.mark.requires_basilisk
def test_a_state_set_while_paused_changes_the_run_and_is_in_its_provenance():
    """TR-R5-19: a hub state set while paused is where the next task step
    starts; the edit (time, target, value before and after, unit) is kept
    in the run's provenance. A normal run's record has no such entry."""
    import numpy as np

    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("22_starter_first_leo_satellite", 0.01)
    normal = SimulationService(scenario).run()
    assert "debug_edits" not in normal.provenance.to_dict()
    run = _Run(scenario, stop_at_start=False, breakpoints=[Breakpoint(kind="time", time_s=300.0)])  # [s]
    stop = run.next_stop()
    assert stop.reason == rc.BREAKPOINT
    before = run.session.submit(rc.read_states).result(30)["my-sat"]
    velocity = next(row for row in before if row["name"] == "velocity v_BN_N")["value"]
    edit = run.session.submit(lambda s: rc.set_state(s, "my-sat", "velocity v_BN_N", 0, velocity[0] + 1.0)).result(30)
    assert edit["kind"] == "state" and edit["index"] == 0 and edit["unit"] == "m/s"
    assert edit["old"] == velocity[0] and edit["new"] == pytest.approx(velocity[0] + 1.0)  # [m/s]
    assert edit["t_s"] == stop.t_s and edit["utc"] == stop.utc
    after = run.session.submit(rc.read_states).result(30)["my-sat"]
    assert next(row for row in after if row["name"] == "velocity v_BN_N")["value"][0] == pytest.approx(edit["new"])
    for call, match in ((lambda s: rc.set_state(s, "my-sat", "fuel", 0, 1.0), "not a state"),
                        (lambda s: rc.set_state(s, "my-sat", "velocity v_BN_N", 3, 1.0), "element 3"),
                        (lambda s: rc.set_state(s, "nobody", "velocity v_BN_N", 0, 1.0), "not a spacecraft"),
                        (lambda s: rc.set_state(s, "my-sat", "velocity v_BN_N", 0, float("nan")), "finite")):
        with pytest.raises(DebugError, match=match):
            run.session.submit(call).result(30)
    run.session.continue_()
    assert run.next_stop() is None
    result = run.result()
    assert result.provenance.debug_edits == [edit]
    assert result.provenance.to_dict()["debug_edits"] == [edit]
    position, reference = result.series["my-sat.position_N"], normal.series["my-sat.position_N"]
    early = position.time_s < stop.t_s
    assert np.array_equal(np.asarray(position.data)[early], np.asarray(reference.data)[early])
    assert not np.allclose(np.asarray(position.data)[-1], np.asarray(reference.data)[-1], atol=10.0)  # [m]


@pytest.mark.requires_basilisk
def test_a_message_field_set_while_paused_holds_until_its_producer_writes():
    """TR-R5-19: a number of a linked output message is set while paused
    and read back; the producer writes the message again at the next task
    step. The edit is kept; a field that is not a number is refused."""
    run = _Run(_template("22_starter_first_leo_satellite", 0.002))
    assert run.next_stop().reason == rc.START
    edit = run.session.submit(lambda s: rc.set_message_field(s, "my-sat", "scStateOutMsg", "r_BN_N", 0,
                                                             1.0e7)).result(30)  # [m]
    assert edit["kind"] == "message" and edit["target"] == "my-sat.scStateOutMsg" and edit["unit"] == "m"
    assert edit["new"] == 1.0e7 and edit["old"] != 1.0e7
    read = run.session.submit(lambda s: rc.read_message(s, "my-sat", "scStateOutMsg")).result(30)
    assert next(f for f in read["fields"] if f["name"] == "r_BN_N")["value"][0] == 1.0e7
    with pytest.raises(rc.watch_probe.WatchError):
        run.session.submit(lambda s: rc.set_message_field(s, "my-sat", "scStateOutMsg", "nothing", None, 1.0)).result(30)
    run.session.step()
    assert run.next_stop().reason == rc.STEP
    written = run.session.submit(lambda s: rc.check_field(s, _STATE))
    assert written.result(30) != 1.0e7  # the producer wrote it again
    run.session.continue_()
    assert run.next_stop() is None
    assert run.result().provenance.debug_edits == [edit]


@pytest.mark.requires_basilisk
def test_a_debug_run_keeps_the_controllers_decisions_and_traces_show_them():
    """TR-R5-17, -18: the downlink gate and the data ledger record why a
    link closes and when the transmitter switches, in a debug run only;
    the trace of a logged link sample names the decision."""
    from spacemissionstudio.engine import point_trace
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("26_earth_observation_data_downlink", 0.01)
    normal_service = SimulationService(scenario)
    normal = normal_service.run()
    assert normal.decisions == []
    assert all(handle.data_handling.gate.decisionLog is None for handle in normal_service.spacecraft_handles.values())
    run = _Run(scenario, stop_at_start=False)
    assert run.next_stop() is None
    result = run.result()
    closes = [d for d in result.decisions if d["family"] == "link" and d["outcome"].startswith("link closes")]
    assert closes, result.decisions[:5]
    first = closes[0]
    assert "reaches the required margin" in first["rule"]
    values = {v["name"]: v["value"] for v in first["values"]}
    assert values["link margin"] >= values["required margin"]
    assert any(d["family"] == "data_handling" and d["outcome"] == "transmitter on" for d in result.decisions)
    station = first["outcome"].rsplit(" to ", 1)[1]
    name = f"{station}.access_to_{first['spacecraft']}.link_closed"
    series = result.series[name]
    index = int(np.searchsorted(series.time_s, first["t_s"]))
    trace = point_trace.at(result, name, index=index)
    assert any("link closes to" in note and "Decision of" in note for note in trace.notes)
    for decision, before in zip(result.decisions[1:], result.decisions):
        assert decision["t_s"] >= before["t_s"]

