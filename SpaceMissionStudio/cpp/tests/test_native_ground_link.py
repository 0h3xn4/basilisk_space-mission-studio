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

"""The ground link in C++ (cpp/ground_link, decision GL-28): the packets it
makes in a run are, byte for byte, those that the description of the run
gives when the tests make them from the same memory.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_GROUND_LINK_LIBRARY."""

from __future__ import annotations

import ctypes
import math
import os
import struct
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

from ground_link_packets import encode  # noqa: E402 -- the folder is on the path only now

from spacemissionstudio.engine.time_system import tai_ns_since_1958  # noqa: E402
from spacemissionstudio.ground_link import extension as extension_module  # noqa: E402
from spacemissionstudio.ground_link.description import describe  # noqa: E402
from spacemissionstudio.ground_link.events import EVENT_APID  # noqa: E402
from spacemissionstudio.ground_link.model import Described, Description, Packet, Place, Value  # noqa: E402

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

_TEMPLATES = _ROOT / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    """A build that cannot be loaded fails here, not as a skip."""
    assert extension_module.extension() is not None


def _split(data: bytes) -> list[bytes]:
    packets = []
    while data:
        octets = struct.unpack(">H", data[4:6])[0] + 7
        packets.append(data[:octets])
        data = data[octets:]
    return packets


def _apid(packet: bytes) -> int:
    return struct.unpack(">H", packet[:2])[0] & 0x7FF


def _made(module) -> list[bytes]:
    return _split(ctypes.string_at(module.lastAddress(), module.lastOctets()))


@pytest.mark.parametrize("number", ["07", "15", "32", "49"])
def test_the_packets_of_a_run_are_those_of_its_description(number):
    """Each packet of each step, on a run with wheels, sunlight, a battery
    and the rest of the state; with one packet at a longer interval."""
    from Basilisk.architecture import sysModel

    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    path = next(_TEMPLATES.glob(f"{number}_*.json"))
    scenario = load_scenario(path)
    step_s = scenario.sim_settings.dynamics_task_rate_s
    scenario.sim_settings.duration_days = 40 * step_s / 86400.0  # [day]
    scenario.sim_settings.record_interval_s = 0.0  # [s]
    scenario.mission_sequence = []
    service = SimulationService(scenario, model_base_dir=str(path.parent))
    service.build(initialize=False)
    found = describe(service, scenario.spacecraft[0].name)
    of_the_run = [packet for packet in found.description.packets if packet.apid in found.places]
    slow = of_the_run[-1].apid
    start_ns, interval_ns = tai_ns_since_1958(scenario.epoch_utc), round(3 * step_s * 1e9)
    link = extension_module.extension().GroundLink()
    link.setStart(start_ns)
    module = extension_module.telemetry(found, link, {slow: interval_ns})
    steps, wanted, made = [], [], []

    class Tap(sysModel.SysModel):
        def UpdateState(self, now_ns):
            for packet in of_the_run:
                every = 3 if packet.apid == slow else 1
                if len(steps) % every == 0:
                    wanted.append(encode(packet, found.places[packet.apid], now_ns, start_ns + now_ns, len(steps) // every))
            steps.append(now_ns)
            made.extend(packet for packet in _made(module) if _apid(packet) < EVENT_APID)

    tap = Tap()
    service.scSim.AddModelToTask(service.dyn_task_name, module, -10**5)
    service.scSim.AddModelToTask(service.dyn_task_name, tap, -10**5 - 1)
    service.initialize()
    service.run()
    assert len(steps) >= 40 and len(made) >= 2 * len(steps)
    assert made == wanted
    assert any(packet[22] for packet in made)  # and they hold values: "written" is 1


def _memory(**values):
    """A packet of values in memory of the test, with the header of a message that is written."""
    kinds = {"flag": ("|u1", ctypes.c_uint8), "number": ("<u2", ctypes.c_uint16), "integer": ("<i4", ctypes.c_int32),
             "single": ("<f4", ctypes.c_float), "double": ("<f8", ctypes.c_double)}
    header = (ctypes.c_int64 * 2)(0, 1)
    kept = {name: kinds[name][1](value) for name, value in values.items()}
    packet = Packet(0x7FF, "TEST", "", tuple(Value(name, kinds[name][0], None, "") for name in values))
    places = tuple(Place(ctypes.addressof(value), ctypes.addressof(header)) for value in kept.values())
    return Described(Description("a", "b", (packet,)), {0x7FF: places}), kept, header


def test_every_kind_of_number_and_the_count():
    """Integers with a sign, singles, infinity and the 14-bit count that starts again."""
    found, kept, header = _memory(flag=200, number=0xABCD, integer=-2, single=-1.5, double=-math.inf)
    link = extension_module.extension().GroundLink()
    link.setStart(10**18 + 999_999_999)
    module = extension_module.telemetry(found, link)
    (packet,), places = found.description.packets, found.places[0x7FF]
    for count in range(0x4000 + 2):
        module.UpdateState(count)
        if count in (0, 1, 2, 0x3FFF, 0x4000, 0x4001):
            assert _made(module) == [encode(packet, places, count, 10**18 + 999_999_999 + count, count)]
    assert _made(module)[0][-19:] == struct.pack(">BHifd", 200, 0xABCD, -2, -1.5, -math.inf)
    header[1] = 0
    module.UpdateState(0x4002)
    assert _made(module) == [encode(packet, places, 0x4002, 10**18 + 999_999_999 + 0x4002, 0x4002)]
    assert _made(module)[0][22:] == bytes(20)
    assert kept  # the memory lives until here


def test_a_wrong_table_is_refused():
    """The errors reach Python as Basilisk's own."""
    from Basilisk.architecture.bskLogging import BasiliskError

    module = extension_module.extension().GroundTelemetry()
    with pytest.raises(BasiliskError, match="needs a packet"):
        module.addValue(1, 8, 1)
    with pytest.raises(BasiliskError, match="11 bits"):
        module.addPacket(0x800, 0)
    with pytest.raises(BasiliskError, match="no link"):
        module.UpdateState(0)


def test_an_extension_for_another_basilisk_is_left_out(tmp_path, monkeypatch, caplog):
    """The app says why and goes on without the ground link."""
    (tmp_path / "sms_ground_link.py").write_text("raise AssertionError('loaded')")
    (tmp_path / "_bsk_compatibility.py").write_text(
        "def check_basilisk_compatibility():\n    raise ImportError('built for Basilisk 9.9.9')\n")
    monkeypatch.setenv("SMS_GROUND_LINK_LIBRARY", str(tmp_path))
    kept = {name: module for name, module in sys.modules.items() if name.startswith("_sms_native_ground_link")}
    for name in kept:
        monkeypatch.delitem(sys.modules, name)
    try:
        assert extension_module.extension.__wrapped__() is None
    finally:
        for name in [name for name in sys.modules if name.startswith("_sms_native_ground_link")]:
            del sys.modules[name]
        sys.modules.update(kept)
    assert "9.9.9" in caplog.text
