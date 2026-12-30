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

"""Runs with the link to cFS (docs/cfs/CFS_PLAN.md, section 14): the results
are those of a run without it, the messages hold the results, each command
acts in its step, and what cFS does cannot stop a run. The other side is a
stand-in, so that this also runs on Windows; ``test_cfs_real.py`` has the
real cFS."""

from __future__ import annotations

import collections
import contextlib
import copy
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from cfs_stand_in import StandIn, command, message_id, run_time, own_program, telemetry
from ground_link_runs import TEMPLATES, differences, fly, python_in_the_steps, scenario

from spacemissionstudio import api, cli, engine_host
from spacemissionstudio.cfs import describe, record, stored
from spacemissionstudio.cfs.errors import CfsError
from spacemissionstudio.cfs.report import CfsReport
from spacemissionstudio.cfs.flight_software import seconds_at
from spacemissionstudio.cfs.session import ADDRESS, CfsLink, CfsSession, link_from
from spacemissionstudio.engine import run_store, step_modules
from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.engine.service_errors import SimulationServiceError
from spacemissionstudio.ground_link import extension
from spacemissionstudio.schema import ScenarioValidationError
from spacemissionstudio.schema.cfs import CfsConfig, CfsLimitsConfig, CfsMessageConfig, CfsMissionConfig
from spacemissionstudio.schema.flight_software import (MODE_SIGNAL_NAMES, FlightSoftwareConfig, FswModeConfig,
                                                       ModeTransitionConfig)
from spacemissionstudio.sil.runner import SilOptions, run_sil

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

COMMANDS, HOUSEKEEPING, EVENTS, PARAMETERS = 0x1A00, 0x0A00, 0x0A02, 0x0A03
MONITOR, LC_SAMPLE = 0x0A01, 0x18A6
NAVIGATION, WHEELS, MOTORS = 0x0A10, 0x0A11, 0x0A12  # the ports of template 07 (test_a_scenario_is_described)
START_S = seconds_at(CfsMissionConfig(), "2030-01-01T00:00:00")


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    assert extension.extension() is not None


def fly_with(run_scenario, bus: StandIn, answer: int | None = NAVIGATION, **settings):
    """The results of a run that waits in each step for the message ``answer``, so that it needs no real time."""
    link = CfsLink(**{**bus.ports(), "pace": False, "wait_for": answer, "wait_limit_s": 5.0, "interval_s": 0.0, **settings})
    service = SimulationService(copy.deepcopy(run_scenario), model_base_dir=str(TEMPLATES))
    with CfsSession(link, run_scenario) as service.cfs:
        return service.run()


def at_steps(commands: dict[int, list[bytes]], flown):
    """For ``StandIn.on``: each command goes to the run right before the answer of the step before its own, so it acts in
    exactly this step."""
    start_s = seconds_at(CfsMissionConfig(), flown.epoch_utc)

    def on(message: bytes) -> None:
        if message_id(message) == NAVIGATION:
            step = round((run_time(message) - start_s) / flown.sim_settings.dynamics_task_rate_s)
            for each in commands.pop(step + 1, ()):
                bus.send(each)

    bus = StandIn()
    bus.on = on
    return bus


# -- a run with cFS is the same run ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("number, answer", [("07", 0x0A10), ("12", 0x0A10), ("19", 0x0A10), ("52", 0x0A10)])
def test_the_link_changes_no_result_and_the_messages_hold_the_results(number, answer):
    flown = scenario(number, 100)
    with StandIn() as bus:
        result = fly_with(flown, bus, answer)
    assert differences(fly(flown), result) == []
    report = result.cfs
    assert report.notes == [] and report.version == "7.0.2" and report.apps == 19 and report.late_answers == 0
    assert {each.count for each in report.sent if each.id >= 0x0A10 and each.id < 0x0B00} == {101}
    counts = [struct.unpack(">H", message[2:4])[0] & 0x3FFF for message in bus.seen[answer]]
    assert counts == list(range(101))


def test_a_message_has_the_numbers_and_the_time_of_its_step():
    flown = scenario("07", 50)
    with StandIn() as bus:
        result = fly_with(flown, bus)
    speeds = result.series["sat-1.rw_speeds"].data
    sent = np.array([struct.unpack_from("<4d", message, 16) for message in bus.seen[WHEELS]])
    assert np.array_equal(sent.view(np.uint64), speeds.view(np.uint64)) or np.allclose(sent, speeds * (2 * np.pi / 60), rtol=1e-15)
    step_s = flown.sim_settings.dynamics_task_rate_s
    for step, message in enumerate(bus.seen[WHEELS]):
        assert run_time(message) - START_S == pytest.approx(step * step_s, abs=1 / 65536)


def test_the_messages_follow_their_interval():
    flown = scenario("07", 100)
    flown.sim_settings.dynamics_task_rate_s = 0.1  # [s]
    flown.sim_settings.duration_days = 10.0 / 86400.0  # [day]
    with StandIn() as bus:
        fly_with(flown, bus, interval_s=1.0)
    assert len(bus.seen[WHEELS]) == 11 and len(bus.seen[HOUSEKEEPING]) == 11
    assert len(bus.seen[NAVIGATION]) == 101  # the run waits for this one in each step


def test_the_scenario_says_which_messages_go_with_which_numbers():
    """The block ``cfs``: another first ID, one port with its own ID and interval, one that does not go."""
    flown = scenario("07", 20)
    step_s = flown.sim_settings.dynamics_task_rate_s
    flown.spacecraft[0].cfs = CfsConfig(interval_s=5 * step_s, telemetry_base="0x0B00", command_base="0x1B00",
                                        mission=CfsMissionConfig("2000-01-01T00:00:00", "UTC"), messages=[
        CfsMessageConfig("reactionWheels_rwSpeedOutMsg", id="0x0C05", interval_s=2 * step_s),
        CfsMessageConfig("sunSafePoint_attGuidanceOutMsg", sent=False)])
    with StandIn() as bus:
        bus.on = lambda message: message_id(message) == 0x0C05 and len(bus.seen[0x0C05]) == 3 and bus.send(command(0x1B00, 0))
        result = fly_with(flown, bus, answer=0x0B10, interval_s=None)
    counts = {number: len(messages) for number, messages in bus.seen.items() if 0x0A00 <= number < 0x1000}
    assert counts[0x0B10] == 21 and counts[0x0C05] == 11 and counts[0x0B12] == counts[0x0B14] == 5
    assert not {0x0B11, 0x0B13} & counts.keys() and counts[0x0B02] == 1
    assert run_time(bus.seen[0x0B10][0]) == (datetime(2030, 1, 1) - datetime(2000, 1, 1)).total_seconds()
    assert result.cfs.accepted == 1 and result.cfs.left_out == ("sunSafePoint_attGuidanceOutMsg: the scenario says so",)
    for wrong, text in ((CfsMessageConfig("wheels"), "no port wheels. Its ports are: simpleNav"),
                        (CfsMessageConfig("reactionWheels_rwSpeedOutMsg", id="0x0A02"), "0x0A02 is the message ID of the link"),
                        (CfsMessageConfig("reactionWheels_rwSpeedOutMsg", id="0x0A10"), "0x0A10 is the message ID of simpleNav")):
        flown.spacecraft[0].cfs = CfsConfig(messages=[wrong])
        with pytest.raises(CfsError, match=text):
            describe.describe(flown)


# -- the commands ----------------------------------------------------------------------------------------------------------


def test_each_command_acts_in_its_step_and_is_answered():
    flown = scenario("07", 60)
    step_s = flown.sim_settings.dynamics_task_rate_s
    wrong_sum = bytearray(command(COMMANDS, 0))
    wrong_sum[7] ^= 1
    bus = at_steps({5: [command(COMMANDS, 0)], 10: [command(COMMANDS, 8, struct.pack("<HH", 1, 0))],
                    20: [command(COMMANDS, 6)], 21: [bytes(wrong_sum), command(COMMANDS, 99), command(COMMANDS, 0, b"12")],
                    22: [command(COMMANDS, 7, struct.pack("<HH", 1, 0xFFFF)), command(COMMANDS, 8, struct.pack("<HH", 4, 0)),
                         command(COMMANDS, 5, struct.pack("<I4xd", 5, float("nan")))], 30: [command(COMMANDS, 1)],
                    40: [command(COMMANDS, 8, struct.pack("<HH", 1, 1))]}, flown)
    with bus:
        result = fly_with(flown, bus)
    report = result.cfs
    assert [(round(each.time_s / step_s), each.text, each.result) for each in report.commands] == [
        (5, "NOOP", "accepted"), (10, "SET_WHEEL_AVAILABLE 1 0", "accepted"), (20, "DUMP_PARAMETERS", "accepted"),
        (21, "NOOP", "refused: wrong checksum"), (21, "function code 99", "refused: unknown function code"),
        (21, "NOOP", "refused: wrong length"), (22, "SET_MODE 1", "refused: not in this run"),
        (22, "SET_WHEEL_AVAILABLE 4 0", "refused: value out of range"),
        (22, "SET_PARAMETER 5 nan", "refused: value out of range"), (30, "RESET_COUNTERS", "accepted"),
        (40, "SET_WHEEL_AVAILABLE 1 1", "accepted")]
    assert (report.accepted, report.refused) == (5, 6)
    # Each has an event with its result, and the values come as messages of their own.
    events = [message[24:].split(b"\0")[0].decode() for message in bus.seen[EVENTS]]
    assert events[0] == "NOOP: accepted" and len(events) == 10 and "SET_WHEEL_AVAILABLE 4 0: refused: value out of range" in events
    values = [struct.unpack("<IId", message[16:]) for message in bus.seen[PARAMETERS]]
    described = describe.describe(flown).parameters
    assert [value for _, _, value in values] == [each.value for each in described] and values[0][1] == len(values)
    # The housekeeping has the counters since the last RESET_COUNTERS.
    accepted, refused, heartbeat = struct.unpack_from("<3I", bus.seen[HOUSEKEEPING][-1], 16)
    assert (accepted, refused, heartbeat) == (1, 0, 60)
    # The wheel gets no torque while the flight software may not use it.
    torque = np.array([struct.unpack_from("<4d", message, 16) for message in bus.seen[MOTORS]])
    assert np.flatnonzero(torque[:, 1] == 0.0).tolist()[-30:] == list(range(10, 40)) and np.all(torque[10:40, 0] != 0.0)


def test_a_parameter_that_is_set_before_the_first_step_is_that_of_a_scenario_with_this_value():
    flown = scenario("07", 60)
    parameters = {each.name: each for each in describe.describe(flown).parameters}
    changed = parameters["mrpFeedback.P"]
    other = copy.deepcopy(flown)
    other.spacecraft[0].control_params = {**other.spacecraft[0].control_params, "P": 1.25}
    assert {each.name: each.value for each in describe.describe(other).parameters}["mrpFeedback.P"] == 1.25
    with StandIn() as bus:
        # When the link asks for the time, the run is ready and its first step has not begun.
        bus.on = lambda message: bus.send(command(COMMANDS, 5, struct.pack("<I4xd", changed.number, 1.25))) if (
            message_id(message) == 0x1805 and message[6] == 7) else None
        result = fly_with(flown, bus)
    assert [each.time_s for each in result.cfs.commands] == [0.0]
    assert differences(fly(other), result) == []
    assert differences(fly(flown), result) != []


@pytest.mark.parametrize("number", ["07", "12", "13"])
def test_disable_gives_the_actuators_zero_and_enable_ends_it(number):
    flown = scenario(number, 40)
    bus = at_steps({10: [command(COMMANDS, 4)], 20: [command(COMMANDS, 3)]}, flown)
    with bus:
        result = fly_with(flown, bus)
    outputs = [port for port in describe.describe(flown).ports if port.direction == "output"]
    assert outputs
    for port in outputs:
        zero = [not any(message[16:]) for message in bus.seen[port.id]]
        assert all(zero[10:20]), port.name
    speeds = result.series[f"{flown.spacecraft[0].name}.rw_speeds"].data
    motors = bus.seen[next(port.id for port in outputs if port.message_type == "ArrayMotorTorque")]
    assert any(any(message[16:]) for message in motors[20:]) and any(any(message[16:]) for message in motors[:10])
    # The wheels have the torque of the step before: none from the second step of the ten on.
    assert np.ptp(np.diff(speeds[12:20], axis=0)) < 1e-3 * max(np.ptp(np.diff(speeds[:10], axis=0)), 1e-12) or number != "07"


def test_disable_is_refused_where_it_cannot_reach_an_actuator():
    flown = scenario("52", 20)
    assert not describe.describe(flown).can_disable
    with at_steps({5: [command(COMMANDS, 4)]}, flown) as bus:
        result = fly_with(flown, bus)
    assert [each.result for each in result.cfs.commands] == ["refused: not in this run"]
    assert differences(fly(flown), result) == []


def test_reset_calls_the_reset_functions_of_the_flight_software():
    """mrpFeedback starts its integral at 0 there."""
    flown = scenario("07", 60)
    flown.spacecraft[0].control_params = {"Ki": 1e-4, "integral_limit": 1.0}
    with at_steps({30: [command(COMMANDS, 2)]}, flown) as bus:
        result = fly_with(flown, bus)
    assert [each.text for each in result.cfs.commands] == ["RESET"]
    with StandIn() as other:
        fly_with(flown, other)
    torque, without = (np.array([struct.unpack_from("<3d", message, 16) for message in each.seen[0x0A15]]) for each in (bus, other))
    assert np.array_equal(torque[:30], without[:30]) and np.any(np.abs(torque[30] - without[30]) > 1e-6)


def test_a_device_is_switched_off_and_on():
    flown = scenario("48", 60)
    software = describe.describe(flown)
    assert software.devices
    with at_steps({20: [command(COMMANDS, 9, struct.pack("<HH", 0, 0))]}, flown) as bus:
        result = fly_with(flown, bus)
    assert [each.text for each in result.cfs.commands] == ["SET_DEVICE_POWER 0 0"]
    changed = differences(fly(flown), result)
    assert changed and all(".data" in name or ".power" in name or "battery" in name for name in changed), changed


# -- the modes -------------------------------------------------------------------------------------------------------------


def with_modes(steps: int):
    flown = scenario("07", steps)
    flown.sim_settings.dynamics_task_rate_s = 1.0  # [s]
    flown.sim_settings.duration_days = steps / 86400.0  # [day]
    craft = flown.spacecraft[0]
    craft.flight_software = FlightSoftwareConfig(
        modes=[FswModeConfig("inertial", "inertial3D"), FswModeConfig("nadir", "hillPoint")],
        transitions=[ModeTransitionConfig("nominal", "inertial", "pointing_error_deg", "below", 60.0, 10.0),
                     ModeTransitionConfig("inertial", "nadir", "time_in_mode_s", "above", 20.0),
                     ModeTransitionConfig("any", "nominal", "wheel_speed_fraction", "above", 0.05, 5.0),
                     ModeTransitionConfig("nadir", "nominal", "body_rate_deg_s", "above", 0.4),
                     ModeTransitionConfig("any", "inertial", "battery_fraction", "below", 0.1),
                     ModeTransitionConfig("any", "nadir", "sunlight_fraction", "below", 0.5),
                     ModeTransitionConfig("nadir", "inertial", "time_s", "above", 250.0)])
    return flown


def test_the_switch_in_c_plus_plus_does_what_the_one_in_python_does():
    flown = with_modes(400)
    with StandIn() as bus:
        result = fly_with(flown, bus, answer=NAVIGATION)
    without = fly(flown)
    modes = without.series["sat-1.pointing_modes.mode"]
    assert set(modes.data[:, 0]) == {0.0, 1.0, 2.0} and np.count_nonzero(np.diff(modes.data[:, 0])) >= 3
    # numpy adds the squares of a vector in another way, so the last bit of the logged angle can differ.
    assert set(differences(without, result)) <= {"sat-1.pointing_modes.pointing_error_deg"}
    angles = [each.series["sat-1.pointing_modes.pointing_error_deg"].data for each in (without, result)]
    assert np.allclose(*angles, rtol=1e-14, atol=0.0)
    events = [message[24:].split(b"\0")[0].decode() for message in bus.seen[EVENTS]]
    assert events and all(text.endswith("is in force") for text in events)


def test_a_command_sets_the_mode_and_can_ask_for_the_one_it_starts_from():
    flown = with_modes(60)
    flown.spacecraft[0].flight_software.transitions = [ModeTransitionConfig("any", name, "time_s", "above", 1e9)
                                                       for name in ("nominal", "inertial", "nadir")]
    with at_steps({10: [command(COMMANDS, 7, struct.pack("<HH", 2, 0xFFFF))],
                   20: [command(COMMANDS, 7, struct.pack("<HH", 1, 0))],  # another mode is in force
                   30: [command(COMMANDS, 7, struct.pack("<HH", 1, 2))],
                   40: [command(COMMANDS, 7, struct.pack("<HH", 3, 0xFFFF))]}, flown) as bus:
        result = fly_with(flown, bus)
    assert [each.result for each in result.cfs.commands] == ["accepted", "refused: another mode is in force", "accepted",
                                                             "refused: value out of range"]
    mode = result.series["sat-1.pointing_modes.mode"].data[:, 0]
    assert mode.tolist() == [0.0] * 10 + [2.0] * 20 + [1.0] * 31
    assert describe.describe(flown).modes == ("nominal", "inertial", "nadir")


# -- the mode changes and the plan in cFS ----------------------------------------------------------------------------------


class Checker(StandIn):
    """As the apps LC and SC with the tables of ``flown`` (test_cfs_real.py has them): it counts on each sample command, tells
    in an event which limit it found, and sends the command of the first. ``values``: what the messages for LC had."""

    def __init__(self, flown):
        super().__init__(self.look)
        self.limits = stored.limits_in(flown, flown.spacecraft[0].name)
        self.found = dict.fromkeys(self.limits.limits, 0)
        self.values: list[tuple] = []

    def look(self, message: bytes) -> None:
        if message_id(message) == MONITOR:
            self.values.append(struct.unpack("<7fI", message[16:]))
        elif message_id(message) == LC_SAMPLE:
            assert struct.unpack("<4H", message[8:]) == (0, len(self.limits.limits) - 1, 1, 0)
            *signals, mode = self.values[-1]
            due = []
            for limit in self.limits.limits:
                change = self.limits.changes[limit.transition]
                value, bound = signals[MODE_SIGNAL_NAMES.index(change.signal)], stored.as_seen(change.value)
                holds = mode == limit.from_mode and (value > bound if change.test == "above" else value < bound)
                self.found[limit] = self.found[limit] + 1 if holds else 0
                due += [limit] if self.found[limit] == limit.count else []
            for limit in due:
                self.event("LC", 1000 + limit.number, 2, "found")
            for limit in due[:1]:
                self.send(command(COMMANDS, 7, struct.pack("<HH", limit.to_mode, limit.from_mode)))


def decided_by_cfs(steps: int):
    flown = with_modes(steps)
    flown.spacecraft[0].cfs = CfsConfig(limits=CfsLimitsConfig("cfs", 1.0, 20))
    return flown


def test_lc_gets_what_the_mode_changes_look_at_and_its_commands_make_them():
    """Each change that the app finds is found in the messages in the same step, also those from any mode and with a
    time to hold. The command acts one step later."""
    flown = decided_by_cfs(400)
    with Checker(flown) as bus:
        result = fly_with(flown, bus, answer=LC_SAMPLE)
    report, modes = result.cfs, result.series["sat-1.pointing_modes.mode"]
    assert len(report.changes) >= 3 and report.refused == 0 and report.accepted == len(report.changes)
    assert all(each.app_s == each.cfs_s and each.done_s == each.cfs_s + 1.0 for each in report.changes), report.changes
    assert not any("mode change" in note for note in report.notes)
    assert len(bus.values) == 401
    seen = np.array(bus.values)
    assert seen[:, 7].tolist() == modes.data[:, 0].tolist() and set(seen[:, 7]) == {0.0, 1.0, 2.0}
    assert np.allclose(seen[:, 0], result.series["sat-1.pointing_modes.pointing_error_deg"].data[:, 0], rtol=1e-6)
    assert np.array_equal(seen[:, 6], np.arange(401.0)) and CfsReport.from_dict(json.loads(json.dumps(report.to_dict()))) == report


def test_a_cfs_with_other_limits_or_none_is_named():
    """LC says nothing: the modes stay, and the report has the changes that are missing."""
    flown = decided_by_cfs(100)
    with StandIn() as bus:
        result = fly_with(flown, bus, answer=LC_SAMPLE)
    assert set(result.series["sat-1.pointing_modes.mode"].data[:, 0]) == {0.0}
    assert any("cFS did not find 1 mode change(s) of the scenario. The first: nominal to inertial" in note for note in result.cfs.notes)


def test_a_run_whose_mode_changes_are_in_cfs_needs_one():
    flown = decided_by_cfs(10)
    with pytest.raises(ScenarioValidationError, match="this run has no cFS"):
        api.run(flown)
    with StandIn() as bus:
        bus.deaf = True
        with pytest.raises(CfsError, match="This run needs cFS: it decides the mode changes"):
            fly_with(flown, bus, answer=None, connect_s=0.5)
    flown.spacecraft[0].cfs.limits.sample_s = 0.75
    with StandIn() as bus, pytest.raises(CfsError, match="must be a multiple of the step of the run, 1 s"):
        fly_with(flown, bus, answer=None)
    flown.spacecraft[0].cfs.limits.sample_s = 1.0
    with StandIn() as bus:
        bus.said[0x18A9, 16] = "SC", "it cannot: Invalid RTS ID"
        with pytest.raises(CfsError, match="cFS cannot decide the mode changes. SC says: it cannot"):
            fly_with(flown, bus, answer=None)


def test_the_plan_is_loaded_and_started_with_the_run():
    """Load, validate and activate, one after the other; the start comes after the time. The run ends what it started."""
    flown = scenario("07", 1)
    flown.sim_settings.duration_days = 1.0 / 86400.0  # [day]
    with StandIn() as bus:
        result = fly_with(flown, bus, answer=None, pace=True, start_plan=True)
        sequence = [message[6] for message in bus.seen[0x18A9]]
        tables = [(message[6], message[8:].split(b"\0")[0].decode()) for message in bus.seen[0x1804]]
    assert sequence == [3, 2, 3] and result.cfs.time_is_set
    assert [function for function, _ in tables] == [2, 4, 5] * 2 and tables[0][1] == "/cf/sc_ats1.tbl"
    assert tables[2][1] == "SC.ATS_TBL1" and tables[3][1] == "/cf/sc_ats2_test.tbl"
    with StandIn() as bus:
        bus.said[0x1804, 2] = "CFE_TBL", "it cannot open the file"
        with pytest.raises(CfsError, match="cannot load the stored commands of the plan.*cfs files --plan"):
            fly_with(flown, bus, answer=None, pace=True, start_plan=True)
    with pytest.raises(ValueError, match="must go at real time"):
        CfsLink(pace=False, start_plan=True)


# -- cFS is not there, stops, or says something wrong ----------------------------------------------------------------------


# -- the record of a run, and a run that repeats it ------------------------------------------------------------------------


def repeat(path, what):
    """The results of a run of ``what`` that repeats the record at ``path``."""
    service = SimulationService(copy.deepcopy(what), model_base_dir=str(TEMPLATES))
    with CfsSession(CfsLink(repeat=str(path)), what) as service.cfs:
        return service.run()


def test_a_run_from_the_record_is_the_same_run(tmp_path):
    """20 repeats of a run with a command in each other step, one before the first step and one that is refused. Each
    series, event, command and count is that of the first run, and none of the repeats needs a cFS."""
    flown = scenario("07", 60)
    steps = {step: [command(COMMANDS, 8, struct.pack("<HH", 1, step // 2 % 2))] for step in range(3, 55, 2)}
    with at_steps(steps | {20: [command(COMMANDS, 99)]}, flown) as bus:
        at_each = bus.on

        def on(message: bytes) -> None:
            if message_id(message) == 0x1805 and message[6] != 7:  # the clock is set: the run starts now
                bus.event("SC", 7, 2, "a text")
                bus.send(command(COMMANDS, 0))
            at_each(message)

        bus.on = on
        first = fly_with(flown, bus, record_dir=str(tmp_path))
    path, report = tmp_path / record.MESSAGES_NAME, first.cfs
    assert (report.accepted, report.refused, report.record) == (27, 1, str(path)) and record.is_record(path)
    assert report.events[0].text == "a text" and report.commands[0].time_s == 0.0
    assert differences(first, fly(flown))
    lines = (tmp_path / record.COMMANDS_NAME).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 28 and lines[0] == "0 NOOP: accepted" and lines[1].endswith(" SET_WHEEL_AVAILABLE 1 1: accepted")

    for _ in range(20):
        again = repeat(path, flown)
        assert not differences(first, again)
    assert replace(again.cfs, sent=(), received=()) == replace(
        report, sent=(), received=(), record="", repeats=str(path), repeats_run_of=again.cfs.repeats_run_of, late_answers=0,
        record_end_s=again.cfs.record_end_s, **{name: getattr(again.cfs, name) for name in ("in_module", "round_trip", "command_port", "telemetry_port")})
    assert not again.cfs.notes and again.cfs.record_end_s == max(report.commands[-1].time_s, again.cfs.record_end_s)
    asked = {0x1808, 0x180D, 0x1880, 0x1805}  # what the link itself asks of cFS
    assert [each for each in report.sent if each.id not in asked] == list(again.cfs.sent)
    assert first.provenance.ground_commands == again.provenance.ground_commands
    assert first.provenance.ground_commands[0]["from"] == "cFS" and first.provenance.ground_commands[0]["count"] == 27


def test_a_record_and_another_scenario(tmp_path):
    """Another value runs, and the report says that cFS did not see it; another wheel does not. A shorter run has messages
    left, and a line that was cut off is left out."""
    flown = scenario("07", 20)
    with at_steps({15: [command(COMMANDS, 8, struct.pack("<HH", 1, 0))]}, flown) as bus:
        fly_with(flown, bus, record_dir=str(tmp_path))
    path = tmp_path / record.MESSAGES_NAME

    other = copy.deepcopy(flown)
    other.spacecraft[0].dry_mass_kg += 1.0
    found = repeat(path, other).cfs
    assert found.accepted == 1 and any("cFS did not see the change" in note for note in found.notes)
    short = scenario("07", 10)
    found = repeat(path, short).cfs
    assert found.accepted == 0 and any("after the end of this run" in note for note in found.notes)
    less = copy.deepcopy(flown)
    del less.spacecraft[0].actuators[3]  # a wheel
    with pytest.raises(CfsError, match="does not fit this scenario: .*the wheels.* changed"):
        repeat(path, less)

    whole = path.read_text(encoding="utf-8")
    path.write_text(whole + "99000000000000 < 5 0a", encoding="utf-8")
    assert repeat(path, flown).cfs.accepted == 1
    path.write_text(whole + "5 < x\n", encoding="utf-8")
    with pytest.raises(CfsError, match=r"line \d+ of the record is no message"):
        repeat(path, flown)
    with pytest.raises(CfsError, match="cfs_messages.txt beside it"):
        CfsSession(CfsLink(repeat=str(tmp_path / record.COMMANDS_NAME)), flown)


def test_without_cfs_the_run_goes_on_and_says_so():
    flown = scenario("07", 30)
    with StandIn() as bus:
        bus.deaf = True
        result = fly_with(flown, bus, answer=None, connect_s=0.3)
    assert "sends nothing" in result.cfs.notes[0] and "went on without cFS" in result.cfs.notes[1]
    with StandIn() as gone:
        pass
    again = fly_with(flown, gone, answer=None, connect_s=0.3)
    assert "Start core-cpu1" in again.cfs.notes[0]
    assert differences(fly(flown), result) == [] and differences(result, again) == []


def test_when_cfs_stops_the_run_goes_on():
    flown = scenario("07", 60)
    with StandIn() as bus:
        bus.on = lambda message: setattr(bus, "deaf", bus.deaf or len(bus.seen[NAVIGATION]) == 20)
        result = fly_with(flown, bus, wait_limit_s=0.11)
    assert result.cfs.late_answers == 41 and any("in the last" in note for note in result.cfs.notes)
    assert differences(fly(flown), result) == []


def test_messages_with_a_wrong_layout_are_counted_and_not_used():
    flown = scenario("07", 30)
    good = telemetry(0x0ABC, bytes(8))
    with StandIn() as bus:
        def on(message: bytes) -> None:
            if len(bus.seen[NAVIGATION]) == 5 and message_id(message) == NAVIGATION:
                for wrong in (good[:-1], b"\x18", b"\x00" + good[1:]):
                    bus.send(wrong)
                bus.event("SC", 73, 3, "a text\nwith two lines")
        bus.on = on
        result = fly_with(flown, bus)
    assert result.cfs.wrong_messages == 3 and any("3 message(s) from cFS were wrong" in note for note in result.cfs.notes)
    assert [(each.app, each.number, each.kind, each.text) for each in result.cfs.events] == [
        ("SC", 73, "error", "a text with two lines")]
    assert differences(fly(flown), result) == []


def test_a_port_in_use_is_named():
    with StandIn() as bus, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind((ADDRESS, bus.telemetry_port))
        with pytest.raises(CfsError, match=f"{bus.telemetry_port}"):
            CfsSession(CfsLink(**bus.ports()), scenario("07", 1))


def test_a_copy_of_each_message_goes_to_the_second_port():
    flown = scenario("07", 20)
    with StandIn() as bus, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tool:
        tool.bind((ADDRESS, 0))
        tool.settimeout(0.2)
        fly_with(flown, bus, copy_port=tool.getsockname()[1])
        got = collections.Counter()
        with contextlib.suppress(TimeoutError):
            while True:
                got[message_id(tool.recv(65536))] += 1
    assert got[WHEELS] == 21 and got[NAVIGATION] == 42 and got[0x0800] >= 2  # the answer comes back as well


# -- what cannot have cFS --------------------------------------------------------------------------------------------------


def test_scenarios_and_settings_that_cannot_have_cfs_are_refused():
    flown = scenario("07", 10)
    two = copy.deepcopy(flown)
    two.spacecraft.append(replace(copy.deepcopy(two.spacecraft[0]), name="sat-2"))
    with pytest.raises(CfsError, match="Say which one"):
        CfsSession(None, two)
    with pytest.raises(CfsError, match="no spacecraft sat-9"):
        CfsSession(CfsLink(spacecraft="sat-9"), two)
    early = copy.deepcopy(flown)
    early.epoch_utc = "1979-01-01T00:00:00"
    with pytest.raises(CfsError, match="counts from 1980"):
        CfsSession(None, early)
    none = scenario("01", 10)
    with StandIn() as bus, pytest.raises(CfsError, match="cannot take part"):
        fly_with(none, bus, answer=None)
    with pytest.raises(ValueError, match="must run on this computer"):
        link_from("192.0.2.1:1234:2234")
    with pytest.raises(ValueError, match="different"):
        CfsLink(command_port=2234)


def test_each_template_with_flight_software_is_described():
    """The addresses of the parameters are those of the modules' own numbers, or describe() leaves them out."""
    found = 0
    for path in sorted(TEMPLATES.glob("*.json")):
        flown = scenario(path.name[:2], 1)
        for craft in flown.spacecraft[:1]:
            try:
                software = describe.describe(flown, craft.name, str(TEMPLATES))
            except (CfsError, SimulationServiceError):  # no flight software in Basilisk, or data that is not installed
                continue
            found += 1
            left_out = (f"{craft.cfs.messages[1].message}: the scenario says so",) if craft.cfs else ()  # template 56
            assert software.ports and software.left_out == left_out and all(port.octets <= 752 for port in software.ports)
            assert len({port.id for port in software.ports}) == len(software.ports)
            assert "\n".join(describe.lines(software)).count("0x0A") == len(software.ports) + 4
    assert found >= 20


# -- the clock, and no Python in a step ------------------------------------------------------------------------------------


def test_the_time_of_a_scenario_in_cfs():
    mission = CfsMissionConfig()
    assert seconds_at(mission, "2030-01-01T00:00:00") == 1577923237 == seconds_at(mission, "2030-01-01T00:00:00Z")
    assert seconds_at(CfsMissionConfig(time_scale="UTC"), "1980-01-01T00:00:10") == 10


def test_at_real_time_the_steps_keep_the_time_and_cfs_has_that_of_the_run():
    flown = scenario("07", 10)
    flown.sim_settings.dynamics_task_rate_s = 0.1  # [s]
    flown.sim_settings.duration_days = 12.0 / 86400.0  # [day]
    with StandIn() as bus:
        result = fly_with(flown, bus, answer=None, pace=True)
    report = result.cfs
    assert report.time_is_set and report.step_late.count == 121 and report.step_late.median_ms < 5.0
    assert len(report.clock_ms) == 1 and abs(report.clock_ms[0][1]) < 20.0  # a stand-in in Python is not quick
    assert differences(fly(flown), result) == []


@pytest.mark.parametrize("signal_after_s", [1.0, 60.0])
def test_cfs_gets_the_time_after_its_clock_has_a_signal(signal_after_s):
    """Before the first 1 Hz signal the clock of cFS jumps. A cFS that never has one gets the time after 3 s."""
    with StandIn(signal_after_s=signal_after_s) as bus:
        began_s = time.monotonic()
        report = fly_with(scenario("07", 3), bus).cfs
        assert report.time_is_set
        assert bus.set_s > bus.signal_s if signal_after_s < 3.0 else bus.set_s - began_s > 3.0


@pytest.mark.parametrize("pace", [False, True])
def test_the_link_runs_no_python_in_a_step(pace):
    """Decision NP-1."""
    flown = scenario("07", 200)
    if pace:
        flown.sim_settings.dynamics_task_rate_s = 0.05  # [s]
        flown.sim_settings.duration_days = 10.0 / 86400.0  # [day]
    without = python_in_the_steps(lambda: fly(flown), 100)
    if step_modules.extension() is None:  # else there is no Python to count
        assert sum(without.values()) > 100 * 200  # the count sees Basilisk's thread
    with StandIn() as bus:
        linked = python_in_the_steps(lambda: fly_with(flown, bus, None if pace else NAVIGATION, pace=pace), 100,
                                     leave_out=("cfs_stand_in", "threading"))
    assert linked == without


# -- the command line, the API, the engine host, the run store ----------------------------------------------------------------


def _saved(tmp_path: Path, seconds: float = 3.0) -> Path:
    flown = scenario("07", 1)
    flown.sim_settings.dynamics_task_rate_s = 0.1  # [s]
    flown.sim_settings.duration_days = seconds / 86400.0  # [day]
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps(flown.to_dict()), encoding="utf-8")
    return path


def test_the_command_line(tmp_path, capsys):
    path = _saved(tmp_path)
    with StandIn() as bus:
        ports = f"127.0.0.1:{bus.command_port}:{bus.telemetry_port}"
        assert cli.main(["cfs", "status", "--cfs", ports]) == 0
        assert "Connected: cFE 7.0.2, 19 apps" in capsys.readouterr().out
        assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--cfs", ports, "--cfs-lockstep", "0x0A10"]) == 0
        said = capsys.readouterr().out
        assert "0 command(s) accepted" in said and "messages written: " in said
        assert cli.main(["cfs", "send", "SET_WHEEL_AVAILABLE", "1", "0", "--cfs", ports]) == 0
        assert cli.main(["cfs", "send", "0x1808:0", "--cfs", ports]) == 0
        assert cli.main(["cfs", "start-plan", "--cfs", ports]) == 0
        while len(bus.seen[0x18A9]) < 2:  # the test's limit of time ends it
            time.sleep(0.01)
        assert [message[6] for message in bus.seen[0x18A9]] == [3, 2] and len(bus.seen[0x1804]) == 6
        assert cli.main(["cfs", "send", "SET_WHEEL_AVAILABLE", "1", "--cfs", ports]) == 3
        assert "takes 2 argument(s): wheel, available" in capsys.readouterr().err
    assert bus.seen[COMMANDS] == [command(COMMANDS, 8, struct.pack("<HH", 1, 0))]
    assert cli.main(["cfs", "describe", str(path)]) == 0
    assert "0x0A11  reactionWheels_rwSpeedOutMsg" in capsys.readouterr().out
    messages = str(tmp_path / "out" / record.MESSAGES_NAME)
    for number, text in enumerate((messages, f"sat-1={messages}")):
        assert cli.main(["run", str(path), "--out-dir", str(tmp_path / f"again{number}"), "--repeat-commands", text]) == 0
        found = capsys.readouterr()
        assert "without cFS" in found.out and "did not write" not in found.err
        assert (tmp_path / f"again{number}" / record.COMMANDS_NAME).read_text(encoding="utf-8") == ""
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--cfs", ports, "--repeat-commands", messages]) == 3
    assert "a run has a cFS or repeats the record of one" in capsys.readouterr().err
    assert cli.main(["cfs", "status", "--cfs", ports]) == 3
    assert cli.main(["cfs", "send", "NOOP", "--cfs", ports]) == 3
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--cfs-copy", "9"]) == 3
    assert "need --cfs" in capsys.readouterr().err


def test_ctrl_c_ends_a_run_at_real_time(tmp_path, capsys):
    """The run is one call into Basilisk, so Python alone acts on the signal after 10 minutes."""
    path = _saved(tmp_path, 600.0)
    with StandIn() as bus:
        def interrupt() -> None:
            while len(bus.seen[NAVIGATION]) < 5:
                time.sleep(0.01)
            signal.raise_signal(signal.SIGINT)

        typed = threading.Thread(target=interrupt)
        typed.start()
        started_s = time.monotonic()
        assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--cfs",
                         f"127.0.0.1:{bus.command_port}:{bus.telemetry_port}"]) == 130
        typed.join()
    assert time.monotonic() - started_s < 120.0
    assert "Interrupted." in capsys.readouterr().err
    assert (tmp_path / "out" / record.MESSAGES_NAME).read_text(encoding="utf-8").endswith("\n"), "the record is whole"
    assert signal.set_wakeup_fd(-1) == -1, "the run leaves nothing behind"


def test_the_api_and_the_run_store(tmp_path):
    flown = scenario("07", 20)
    with StandIn() as bus:
        link = CfsLink(**bus.ports(), pace=False, wait_for=NAVIGATION)
        assert api.cfs_status(link).connected
        result = api.run(flown, cfs=link)
        api.cfs_send("SET_PARAMETER", 5, 0.25, cfs=link)
    assert bus.seen[COMMANDS] == [command(COMMANDS, 5, struct.pack("<I4xd", 5, 0.25))]
    assert api.cfs_description(flown).wheels == 4
    assert CfsReport.from_dict(json.loads(json.dumps(result.cfs.to_dict()))) == result.cfs
    saved = run_store.save(tmp_path, 1, flown.to_dict(), result, flown.epoch_utc, datetime(2026, 12, 29, tzinfo=UTC))
    assert run_store.load_result(tmp_path, run_store.load_index(tmp_path)[0]).cfs == result.cfs and saved.cfs is not None


def test_a_run_in_a_process_of_its_own(tmp_path):
    path = _saved(tmp_path)
    with StandIn() as bus:
        host = subprocess.Popen([sys.executable, "-m", "spacemissionstudio.engine_host"], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE)
        assert host.stdin is not None and host.stdout is not None
        engine_host.write_frame(host.stdin, {"op": "run", "id": 1, "path": str(path), "cfs": {
            **bus.ports(), "pace": False, "wait_for": NAVIGATION, "wait_limit_s": 5.0}})
        heads = []
        while (frame := engine_host.read_frame(host.stdout)) is not None:
            heads.append(frame[0])
            if frame[0]["event"] in ("finished", "failed"):
                engine_host.write_frame(host.stdin, {"op": "exit"})
        assert host.wait(60) == 0
    assert heads[-1]["event"] == "finished", heads[-1]
    report = CfsReport.from_dict(heads[-1]["cfs"])
    assert report.version == "7.0.2" and report.round_trip.count == 31


def test_the_adapter_builds_as_c99(tmp_path):
    """It is for programs without C++ as well."""
    compiler = os.environ.get("CC", "gcc")
    source = Path(__file__).resolve().parents[1] / "cfs" / "adapter.c"
    done = subprocess.run([compiler, "-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Wconversion", "-Werror", "-c", str(source),
                           "-o", str(tmp_path / "adapter.o")], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr


# -- the user's own program ------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def program(tmp_path_factory) -> str:
    return own_program(scenario("07", 5), tmp_path_factory.mktemp("program") / "export")


def sil_with(flown, bus: StandIn, program: str, record_dir: str | None = None, **options):
    link = CfsLink(**bus.ports(), pace=False, wait_for=NAVIGATION, wait_limit_s=5.0, interval_s=0.0, record_dir=record_dir)
    with CfsSession(link, flown) as session:
        return run_sil(flown, flown.spacecraft[0].name, SilOptions(program, cfs=session, **options))


def test_commands_from_cfs_reach_the_users_own_program(program, tmp_path):
    """Each acts in its step and is answered after the program has answered; what cannot act on a program is refused."""
    flown = scenario("07", 60)
    torque = [command(COMMANDS, 32, struct.pack("<d", value)) for value in (0.002, 0.5)]
    folder = tmp_path / "trace"
    bus = at_steps({5: [torque[0]], 10: [torque[1], command(COMMANDS, 1)], 20: [command(COMMANDS, 33)], 25: [torque[0]],
                    30: [command(COMMANDS, 2)], 35: [torque[0]], 40: [command(COMMANDS, 4)], 50: [command(COMMANDS, 3)],
                    55: [command(COMMANDS, 34), command(COMMANDS, 32), command(COMMANDS, 6),
                         command(COMMANDS, 8, struct.pack("<HH", 1, 0))]}, flown)
    with bus:
        result, report = sil_with(flown, bus, program, trace_dir=str(folder), record_dir=str(folder))
    step_s = flown.sim_settings.dynamics_task_rate_s
    assert [(round(each.time_s / step_s), each.text, each.result) for each in result.cfs.commands] == [
        (5, "program torque 0.002", "accepted"), (10, "RESET_COUNTERS", "accepted"),
        (10, "program torque 0.5", "refused: by the program"), (20, "program safe", "accepted"),
        (25, "program torque 0.002", "accepted"), (30, "RESET", "accepted"), (35, "program torque 0.002", "accepted"),
        (40, "DISABLE", "accepted"), (50, "ENABLE", "accepted"), (55, "function code 34", "refused: unknown function code"),
        (55, "PROGRAM_COMMAND", "refused: wrong length"), (55, "DUMP_PARAMETERS", "refused: not in this run"),
        (55, "SET_WHEEL_AVAILABLE 1 0", "refused: not in this run")]
    assert (result.cfs.accepted, result.cfs.refused) == (8, 5)
    # What the actuator read in each step, as cFS saw it: 0 from DISABLE to ENABLE and after the RESET.
    motors = np.array([struct.unpack_from("<d", message, 16)[0] for message in bus.seen[MOTORS]])
    expected = np.zeros(61)
    expected[5:20] = expected[25:30] = expected[35:40] = expected[50:] = 0.002
    assert motors.tolist() == expected.tolist()
    events = [(message[20], message[24:].split(b"\0")[0].decode()) for message in bus.seen[EVENTS]]
    assert events[:2] == [(2, "reset: at 0"), (2, "program torque 0.002: accepted")]
    assert (3, "program torque 0.5: refused: by the program") in events
    assert (2, f"warning: reset: at {30 * step_s:g}") in events
    code, why = bus.seen[HOUSEKEEPING][-1][31], bus.seen[HOUSEKEEPING][-1][32]
    assert (code, why) == (8, 5)
    # The report of the program has the same commands, and says that the recorded inputs lack the RESET.
    assert [(each["name"], each["accepted"]) for each in report.commands] == [
        ("torque", True), ("torque", False), ("safe", True), ("torque", True), ("torque", True)]
    assert "cFS reset the program 1 time(s)" in " ".join(report.warnings)
    # The record gives the program the same commands without cFS.
    with CfsSession(CfsLink(repeat=str(folder / record.MESSAGES_NAME)), flown) as session:
        again, _ = run_sil(copy.deepcopy(flown), flown.spacecraft[0].name, SilOptions(program, cfs=session))
    assert not differences(result, again) and again.cfs.commands == result.cfs.commands


def test_the_link_changes_no_result_of_a_run_with_a_program(program):
    flown = scenario("07", 40)
    plain, _ = run_sil(flown, flown.spacecraft[0].name, SilOptions(program))
    with StandIn() as bus:
        bus.on = lambda message: message_id(message) == NAVIGATION and bus.send(message)
        linked, _ = sil_with(flown, bus, program)
    assert linked.cfs.sent and differences(plain, linked) == []


def test_the_files_and_the_command_line_know_the_program(program, tmp_path, capsys):
    path = tmp_path / "scenario.json"
    scenario("07", 20).save(path)
    assert cli.main(["cfs", "describe", str(path), "--sil", program]) == 0
    shown = capsys.readouterr().out
    assert "32  torque" in shown and "SET_PARAMETER        number, value  (not in this run)" in shown
    folder = tmp_path / "files"
    assert cli.main(["cfs", "files", str(path), "--out", str(folder), "--sil", program]) == 0
    assert "SMS_PROGRAM_TORQUE_CC" in (folder / "inc" / "sms_msgids.h").read_text()
    assert "double Arguments[1];" in (folder / "inc" / "sms_msgs.h").read_text()
    rows = (folder / "commands.csv").read_text().splitlines()
    assert "torque,0x1A00,32,argument_1,double,,,a command of the program" in rows
    name = scenario("07", 1).spacecraft[0].name
    with StandIn() as bus:
        bus.on = lambda message: message_id(message) == NAVIGATION and bus.send(message)
        address = f"{ADDRESS}:{bus.command_port}:{bus.telemetry_port}"
        arguments = ["sil", str(path), "--spacecraft", name, "--binary", program, "--cfs", address]
        assert cli.main([*arguments, "--cfs-lockstep", hex(NAVIGATION)]) == 0
        assert "cFS" in capsys.readouterr().out and bus.seen[NAVIGATION]
        assert cli.main([*arguments, "--pace", "1"]) == 1
    assert "leave out the pace" in capsys.readouterr().err
    with pytest.raises(CfsError, match="function codes 32 to 127"):
        describe.send("9", [])
