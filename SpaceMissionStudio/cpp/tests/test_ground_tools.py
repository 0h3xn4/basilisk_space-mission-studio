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

"""Two ground tools with the files that the app writes for them, and with
nothing else: Yamcs (``SMS_YAMCS``: its unpacked package) and AIT-Core
(``SMS_AIT``: the environment it is installed in). They are programs of
their own and are in no package of the app. Every value that they show is
the one of the run (docs/ground-link/GROUND_LINK_PLAN.md, section 11)."""

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[2] / "tests"))

from ground_link_packets import Reader  # noqa: E402
from ground_link_runs import GroundTool, differences, fly, free_port, scenario  # noqa: E402
from yamcs_server import YamcsServer  # noqa: E402

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine.service import SimulationService  # noqa: E402
from spacemissionstudio.ground_link import extension  # noqa: E402
from spacemissionstudio.ground_link.session import GroundLinkSession, LinkSettings  # noqa: E402

pytestmark = pytest.mark.skipif(extension.extension() is None, reason="the ground link's extension is not built")
_YAMCS, _AIT = os.environ.get("SMS_YAMCS"), os.environ.get("SMS_AIT")
_STEPS = 1000


@pytest.fixture(scope="module")
def flown():
    found = scenario("07", _STEPS)
    found.spacecraft[0].name = "sat 1"  # with a space
    return found


@pytest.fixture(scope="module")
def ports():
    """For TCP, and for UDP with its commands."""
    return free_port(), free_port()


@pytest.fixture(scope="module", params=["tcp", "udp"])
def link(request, ports):
    if request.param == "tcp":
        return LinkSettings(ports[0], commands=True, interval_s=0.0)
    return LinkSettings(ports[1], "udp", commands=True, command_port=ports[1] + 1, interval_s=0.0)


@pytest.fixture(scope="module")
def yamcs(flown, link, tmp_path_factory):
    if not _YAMCS:
        pytest.skip("SMS_YAMCS names no Yamcs package")
    folder = tmp_path_factory.mktemp("yamcs")
    api.ground_link_files(flown, folder / "with a space", link, tool="yamcs")
    server = YamcsServer(_YAMCS, folder / "with a space" / "yamcs", folder / "yamcs.log")
    yield server
    server.stop()


def _operate(run_scenario, session, actions, pause_s: float):
    """The run, with ``actions`` (at which step -> what an operator does then), in chunks of 10 steps with a pause: a
    receiver of UDP packets loses those that it cannot read in time."""
    service = SimulationService(run_scenario)
    service.ground_link = session
    step_s = run_scenario.sim_settings.dynamics_task_rate_s
    waiting = dict(actions)

    def progress(_partial, fraction):
        for step in [step for step in waiting if step <= fraction * _STEPS + 0.5]:
            waiting.pop(step)()
            time.sleep(0.5)  # the packet is on its way
        time.sleep(pause_s)

    result = service.run_live(progress, live_step_s=10 * step_s)
    assert not waiting
    return result


def test_yamcs_shows_the_run_and_commands_it(yamcs, flown, link):
    """The template gives an instance for each of two runs. Every packet is in the archive at its own time, the values
    are those of the results, a command has its answer as Yamcs' own acknowledgement, and the record repeats the run."""
    name, step_s = flown.spacecraft[0].name, flown.sim_settings.dynamics_task_rate_s
    template = yamcs.get("/instance-templates")["templates"][0]["name"]
    start = datetime.fromisoformat(flown.epoch_utc.replace("Z", ""))
    space = None
    for run in ("first", "second"):
        yamcs.new_instance(run, template)
        space = yamcs.get(f"/mdb/{run}")["spaceSystems"][0]["qualifiedName"]
        issue, issued = f"/processors/{run}/realtime/commands{space}/SET_WHEEL_AVAILABLE", []

        def send(wheel, state, issue=issue, issued=issued):
            issued.append(yamcs.post(issue, {"args": {"WHEEL": wheel, "AVAILABLE": state}}))

        with GroundLinkSession(link) as session:
            result = _operate(flown, session, {300: lambda: send("WHEEL_2", "NO"), 600: lambda: send("WHEEL_2", "YES")},
                              0.0 if link.transport == "tcp" else 0.03)
        report = session.reports()[0]
        assert (report.commands_accepted, report.commands_refused, report.packets_not_sent) == (2, 0, 0)
        least = report.packets_sent if link.transport == "tcp" else report.packets_sent // 2  # UDP promises nothing
        yamcs.wait(lambda run=run, least=least: yamcs.packet_count(run) >= least, 30.0, f"{report.packets_sent} packets were sent")
        time.sleep(1.0)
        assert yamcs.packet_count(run) <= report.packets_sent
        for axis in range(3):
            rows = yamcs.history(run, f"{space}/ORBIT_AND_ATTITUDE__position_{axis}")
            series = result.series[f"{name}.position_N"]
            places = [round((datetime.fromisoformat(at.replace("Z", "")) - start) / timedelta(seconds=step_s)) for at, _ in rows]
            if link.transport == "tcp":
                assert places == list(range(_STEPS + 1))
            assert [value for _, value in rows] == [series.data[place, axis] for place in places]
            for at, place in ((rows[0][0], places[0]), (rows[-1][0], places[-1])):  # the clocks of Yamcs count 1 ms
                late = datetime.fromisoformat(at.replace("Z", "")) - start - timedelta(seconds=place * step_s)
                assert abs(late) <= timedelta(milliseconds=5)  # and TDB is up to 3.4 ms from TAI
        answers = [value for _, value in yamcs.history(run, f"{space}/COMMAND_ANSWER__refused_because")]
        assert answers == ["NONE", "NONE"]
        for one in issued:
            yamcs.wait(lambda one=one, run=run: "OK" in yamcs.acknowledgements(run, one).values(), 10.0, "no acknowledgement")
        with pytest.raises(OSError, match="WHEEL"):  # Yamcs itself refuses what the description does not allow
            yamcs.post(issue, {"args": {"WHEEL": "WHEEL_7", "AVAILABLE": "NO"}})
        yamcs.post(f"/instances/{run}:stop")
        with GroundLinkSession(LinkSettings(None, repeat=((name, report.record),))) as session:
            assert differences(result, fly(flown, session)) == []


def test_yamcs_has_the_limits_as_alarms(yamcs, flown):
    """The alarm ranges of a wheel's speed are those of the wheel."""
    template = yamcs.get("/instance-templates")["templates"][0]["name"]
    yamcs.new_instance("limits", template)
    space = yamcs.get("/mdb/limits")["spaceSystems"][0]["qualifiedName"]
    alarm = yamcs.get(f"/mdb/limits/parameters{space}/WHEELS__speed_0")["type"]["defaultAlarm"]
    yamcs.post("/instances/limits:stop")
    description = api.ground_link_description(flown)[0]
    limits = next(v.limits for p in description.packets if p.name == "WHEELS" for v in p.values if v.name == "speed_0")
    ranges = {one["level"]: (one["minExclusive"], one["maxExclusive"]) for one in alarm["staticAlarmRanges"]}
    assert ranges == {"WARNING": limits.warning, "CRITICAL": limits.critical}


def test_ait_reads_every_value(flown, ports, tmp_path):
    """The dictionary, the limits and the server's configuration of the writer: AIT decodes each packet of a run to the
    values that the XTCE file gives. One plugin is added to the configuration, as a user does."""
    if not _AIT:
        pytest.skip("SMS_AIT names no environment with AIT-Core")
    name = flown.spacecraft[0].name
    flown.sim_settings.duration_days = 200 * flown.sim_settings.dynamics_task_rate_s / 86400.0  # [day]
    settings = LinkSettings(free_port(), "udp", interval_s=0.0)
    paths = api.ground_link_files(flown, tmp_path, settings, tool="ait")
    folder = next(path for path in paths if path.name == "tlm.yaml").parent
    configuration = (folder / "config.yaml").read_text(encoding="utf-8")
    (folder / "config.yaml").write_text(configuration + """        plugins:
            - plugin:
                name: ait_reader.Reader
                inputs:
                    - sms_telemetry
""", encoding="utf-8")
    values, tests = tmp_path / "values.jsonl", str(Path(__file__).parent)
    environment = {**{k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, "AIT_ROOT": str(folder), "PYTHONPATH": tests,
                   "AIT_CONFIG": str(folder / "config.yaml"), "SMS_AIT_VALUES": str(values)}
    with (tmp_path / "ait.log").open("w") as log:
        server = subprocess.Popen([str(Path(_AIT) / "bin" / "ait-server")], env=environment, stdout=log, stderr=log)
        try:
            end_s = time.monotonic() + 60.0
            while not values.exists():
                assert server.poll() is None and time.monotonic() < end_s, (tmp_path / "ait.log").read_text()[-4000:]
                time.sleep(0.2)
            time.sleep(1.0)  # its streams start after its plugins

            def progress(_partial, _fraction):
                time.sleep(0.05)  # AIT reads slowly, and UDP waits for nobody

            service = SimulationService(flown)
            with GroundLinkSession(settings) as session:
                service.ground_link = session
                service.run_live(progress, live_step_s=2 * flown.sim_settings.dynamics_task_rate_s)
            sent = session.reports()[0].packets_sent
            end_s = time.monotonic() + 30.0
            while len(values.read_text(encoding="utf-8").splitlines()) < sent and time.monotonic() < end_s:
                time.sleep(0.2)
        finally:
            server.terminate()
            server.wait(30)
    read = [json.loads(line) for line in values.read_text(encoding="utf-8").splitlines()]
    tool = GroundTool(ports[0])
    with GroundLinkSession(LinkSettings(ports[0], interval_s=0.0)) as session:
        fly(flown, session)
    reader = Reader(next(path for path in paths if path.name == "ground_link.xtce.xml").read_text(encoding="utf-8"))
    expected = {}
    for packet in tool.packets():
        one = reader.read(packet)
        expected[one["container"], one["SIMULATION_TIME"], one.get("EVENT__text")] = one
    assert len(read) > sent // 2
    compared = 0
    for one in read:
        reference = expected[one["packet"], one["values"]["SIMULATION_TIME"], one["values"].get("text")
                             if one["packet"] == "EVENT" else None]
        assert one["alarms"] == []
        for field, value in one["values"].items():
            if f"{one['packet']}__{field}" in reference:
                compared += 1
                assert value == reference[f"{one['packet']}__{field}"], (one["packet"], field, name)
    assert compared > 5 * len(read)
