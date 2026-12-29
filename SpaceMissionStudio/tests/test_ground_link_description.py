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

"""The description of a run's ground link and its XTCE file (milestone M1
of docs/ground-link/GROUND_LINK_PLAN.md), with Basilisk: every template
gives a file whose packets a reader finds, the values that a reader gets
from the file alone are the run's own, and the limits are the scenario's."""

import copy
import dataclasses
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from ground_link_packets import Reader, encode
from spacemissionstudio.config.registry import Configuration
from spacemissionstudio.engine.time_system import elapsed_to_utc, tai_ns_since_1958
from spacemissionstudio.fsw_export.packets import FIRST_APID, PacketField
from spacemissionstudio.ground_link.description import QUATERNIONS, _port_values
from spacemissionstudio.ground_link.commands import ANSWER_APID
from spacemissionstudio.ground_link.events import LINK_PACKETS, SEVERITIES
from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_basilisk

_TEMPLATES = sorted((Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates")
                    .glob("*.json"))
_XTCE = "{http://www.omg.org/spec/XTCE/20180204}"


def _template(number: str, steps: int | None = None):
    scenario = load_scenario(next(path for path in _TEMPLATES if path.name.startswith(number)))
    if steps is not None:
        scenario.sim_settings.duration_days = steps * scenario.sim_settings.dynamics_task_rate_s / 86400.0  # [day]
        scenario.sim_settings.record_interval_s = 0.0  # [s]
        scenario.mission_sequence = []
    return scenario


def _names(description) -> list[str]:
    return [packet.name for packet in description.packets]


@pytest.mark.parametrize("path", _TEMPLATES, ids=lambda path: path.name[:2])
def test_every_template_has_a_description_and_a_file(path, eros_files_if_installed):
    """Each spacecraft's packets have their own APIDs and names, the file
    has a container for each and reads a blank packet of each."""
    if path.name.startswith("31_") and not eros_files_if_installed:
        pytest.skip("Eros ephemeris and shape not installed (spacemissionstudio small-bodies --fetch)")
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.ground_link.description import Place, describe
    from spacemissionstudio.ground_link.xtce import xtce

    scenario = load_scenario(path)
    service = SimulationService(copy.deepcopy(scenario), model_base_dir=str(path.parent))
    service.build(initialize=False)
    for config in scenario.spacecraft[:3]:
        found = describe(service, config.name)
        description, reader = found.description, Reader(xtce(found.description))
        assert "ORBIT_AND_ATTITUDE" in _names(description)
        for part in (_names(description), [packet.apid for packet in description.packets]):
            assert len(set(part)) == len(part)
        ports = [packet.apid for packet in description.packets if packet.apid < 0x200]
        assert ports == list(range(FIRST_APID, FIRST_APID + len(ports)))
        assert bool(ports) != bool(description.left_out)
        blank = (np.zeros(32, dtype=np.int64)).ctypes.data  # a header that says: not written
        for packet in description.packets:
            assert packet in LINK_PACKETS or packet.apid == ANSWER_APID or len(found.places[packet.apid]) == len(packet.values)
            read = reader.read(encode(packet, [Place(blank, blank)] * len(packet.values), 0, 0))
            assert read["container"] == packet.name and read[f"{packet.name}__written"] == 0
            assert [read[packet.parameter(value)] for value in packet.values] == [
                "" if value.is_text else value.meanings[0] if value.meanings else 0 for value in packet.values]


def _fly(scenario, spacecraft: str):
    """The run, and each packet of each step as the XTCE file reads it."""
    from Basilisk.architecture import sysModel

    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.ground_link.description import describe
    from spacemissionstudio.ground_link.xtce import xtce

    service = SimulationService(scenario, model_base_dir=str(_TEMPLATES[0].parent))
    service.build(initialize=False)
    found = describe(service, spacecraft)
    reader, start_ns = Reader(xtce(found.description)), tai_ns_since_1958(scenario.epoch_utc)
    steps: list[dict] = []

    class Tap(sysModel.SysModel):
        def UpdateState(self, now_ns):
            steps.append({packet.name: reader.read(encode(packet, found.places[packet.apid], now_ns, start_ns + now_ns,
                                                          len(steps))) for packet in found.description.packets if packet.apid in found.places})

    tap = Tap()
    service.scSim.AddModelToTask(service.dyn_task_name, tap, -10**5)
    service.initialize()
    return service, service.run(), found.description, steps


def _column(steps, packet: str, value: str) -> list:
    return [step[packet][f"{packet}__{value}"] for step in steps]


def test_the_packets_hold_the_values_of_the_run():
    """Template 26 (wheels, battery, drives, a memory and a station): the
    values read by the file alone are those of the results."""
    scenario = _template("26", steps=6)
    name = scenario.spacecraft[0].name
    service, result, description, steps = _fly(scenario, name)
    assert len(steps) == 7
    handle = service.spacecraft_handles[name]

    def same(packet, values, expected):
        read = np.column_stack([_column(steps, packet, value) for value in values])
        assert np.array_equal(read, np.asarray(expected, dtype=float).reshape(read.shape)), packet

    axes = range(3)
    same("ORBIT_AND_ATTITUDE", [f"position_{i}" for i in axes], handle.recorder.r_BN_N)
    same("ORBIT_AND_ATTITUDE", [f"velocity_{i}" for i in axes], handle.recorder.v_BN_N)
    same("ORBIT_AND_ATTITUDE", [f"attitude_{i}" for i in axes], handle.recorder.sigma_BN)
    same("ORBIT_AND_ATTITUDE", [f"body_rate_{i}" for i in axes], handle.recorder.omega_BN_B)
    speeds = result.series[f"{name}.rw_speeds"]
    assert np.ptp(speeds.data) > 0.0
    same("WHEELS", [f"speed_{i}" for i in range(speeds.data.shape[1])], speeds.data)
    same("POWER", ["battery_charge"], handle.battery_recorder.storageLevel)
    same("POWER", ["net_power"], handle.battery_recorder.currentNetPower)
    same("SUN", ["illumination"], handle.eclipse_recorder.shadowFactor)
    same("SUN", [f"direction_{i}" for i in axes], (handle.truth_nav_recorder or handle.nav_recorder).vehSunPntBdy)
    same("DATA_STORAGE", ["stored"], handle.data_handling.storage_recorder.storageLevel)
    station = scenario.ground_stations[0].name
    for value, series in (("visible_0", "has_access"), ("range_0", "slant_range")):
        same("CONTACTS", [value], result.series[f"{station}.access_to_{name}.{series}"].data)
    drive = handle.solar_arrays.drive_recorders[0]
    same("JOINTS", ["position_0"], drive.theta)
    port = next(p for p in description.packets if p.text.endswith("NavAtt"))
    same(port.name, [f"sigma_BN_{i}" for i in axes], handle.nav_recorder.sigma_BN)


def test_the_time_of_a_packet_is_tai():
    """The time code is TAI: the UTC date that the app gives for the
    simulation time, plus the leap seconds."""
    scenario = _template("17", steps=3)
    _, _, _, steps = _fly(scenario, scenario.spacecraft[0].name)
    for step in steps:
        packet = step["TANKS_AND_THRUSTERS"]
        assert packet["TIME_CODE_PREAMBLE"] == 0x1F
        utc = elapsed_to_utc(scenario.epoch_utc, [packet["SIMULATION_TIME"] * 1e-9])[0]
        tai = datetime(1958, 1, 1) + timedelta(seconds=packet["PACKET_TIME"] - 37.0)  # [s] 37 leap seconds since 2017
        assert abs((tai - utc).total_seconds()) < 1e-5


def _limits(description, packet: str, value: str):
    return next(v.limits for p in description.packets if p.name == packet for v in p.values if v.name == value)


def test_the_limits_are_those_of_the_scenario():
    """The wheel's largest speed, the memory's capacity, the plan's lowest
    charge and the empty tank; the warning fraction is a parameter of the
    app, and a limit the scenario does not have is not made up."""
    from spacemissionstudio.ground_link.description import description_of

    scenario = _template("35")
    planned = scenario.operations.spacecraft[0]
    planned.min_soc = 0.4  # [-]
    name = planned.spacecraft
    description = description_of(scenario, name)
    config = next(sc for sc in scenario.spacecraft if sc.name == name)
    capacity_j = config.power.battery_capacity_wh * 3600.0  # [J]
    charge = _limits(description, "POWER", "battery_charge")
    assert charge.critical == (pytest.approx(0.4 * capacity_j), None) and charge.inclusive
    speed = _limits(description, "WHEELS", "speed_0")
    assert speed.critical[1] > 0.0 and speed.critical[0] == -speed.critical[1]
    assert speed.warning[1] == pytest.approx(0.9 * speed.critical[1])
    stored = _limits(description, "DATA_STORAGE", "stored")
    assert stored.critical == (None, config.data_handling.storage_capacity_gbit * 1e9)
    planned.min_soc = None
    scenario.configuration = Configuration(overrides={"ground_link.warning_fraction": 0.8})  # [-]
    changed = description_of(scenario, name)
    assert _limits(changed, "POWER", "battery_charge") is None
    assert _limits(changed, "WHEELS", "speed_0").warning[1] == pytest.approx(0.8 * speed.critical[1])
    tank = description_of(_template("17"), _template("17").spacecraft[0].name)
    assert _limits(tank, "TANKS_AND_THRUSTERS", "propellant").critical == (0.0, None)


def test_the_file_gives_the_limits_as_alarms():
    """The ranges are the good values; a value on the wheel's largest speed
    is outside, one on the lowest planned charge is not."""
    from spacemissionstudio.ground_link.description import description_of
    from spacemissionstudio.ground_link.xtce import xtce

    scenario = _template("35")
    scenario.operations.spacecraft[0].min_soc = 0.4  # [-]
    root = ET.fromstring(xtce(description_of(scenario, scenario.operations.spacecraft[0].spacecraft)))  # noqa: S314
    ranges = {element.get("name"): {bounds.tag.removeprefix(_XTCE): bounds.attrib for bounds in
                                    element.iterfind(f"{_XTCE}DefaultAlarm/{_XTCE}StaticAlarmRanges/*")}
              for element in root.iter(f"{_XTCE}FloatParameterType")}
    assert set(ranges["WHEELS__speed_0_type"]["CriticalRange"]) == {"minExclusive", "maxExclusive"}
    assert set(ranges["WHEELS__speed_0_type"]) == {"CriticalRange", "WarningRange"}
    assert set(ranges["POWER__battery_charge_type"]) == {"CriticalRange"}
    assert set(ranges["POWER__battery_charge_type"]["CriticalRange"]) == {"minInclusive"}


def test_an_event_has_the_severities_of_a_program():
    """The events of a flight software program go out with the same numbers."""
    from spacemissionstudio.sil import contract

    assert SEVERITIES == contract.SEVERITIES


def test_a_quaternion_has_its_scalar_last():
    """GL-29: q1 to q4 as Markley and Crassidis write them, though Basilisk's message has the scalar first; and no
    message has another quaternion that the link would send as it is."""
    from Basilisk.architecture import messaging
    from Basilisk.utilities.RigidBodyKinematics import MRP2C, MRP2EP

    values = _port_values(PacketField("qInrtl2Case", "<f8", 4, 8), None, "From the inertial to the case frame")
    assert [value.name for _, value in values] == [f"qInrtl2Case_q{number}" for number in (1, 2, 3, 4)]
    assert "Scalar part" in values[3][1].text and "Vector part" in values[0][1].text
    sigma = [0.1, -0.2, 0.3]
    basilisk = MRP2EP(sigma)
    q1, q2, q3, q4 = (basilisk[element] for element, _ in values)
    vector = np.array([q1, q2, q3])
    cross = np.array([[0, -q3, q2], [q3, 0, -q1], [-q2, q1, 0]])
    # Markley and Crassidis, Fundamentals of Spacecraft Attitude Determination and Control, the attitude matrix A(q)
    matrix = (q4**2 - vector @ vector) * np.eye(3) - 2 * q4 * cross + 2 * np.outer(vector, vector)
    assert matrix == pytest.approx(np.array(MRP2C(sigma)), abs=1e-14)

    layouts = [getattr(getattr(messaging, name), "__dtype__", None) for name in dir(messaging) if name.endswith("Payload")]
    of_four = {field for layout in layouts if layout for field in layout.names if layout.fields[field][0].shape == (4,)}
    assert of_four - {"colorRGBA"} == set(QUATERNIONS)


def test_the_identifier_depends_on_the_bytes_alone():
    """Another text keeps it, another name, unit or order changes it."""
    from spacemissionstudio.ground_link.description import Description, Packet, Value

    values = (Value("a", "<f8", "m", "one"), Value("b", "<f8", None, "two"))
    description = Description("sat", "run", (Packet(0x200, "P", "text", values),))

    def with_values(*changed):
        return dataclasses.replace(description, packets=(Packet(0x200, "P", "other", changed),)).identifier

    assert with_values(*values) == description.identifier
    assert with_values(dataclasses.replace(values[0], text="another"), values[1]) == description.identifier
    others = [with_values(values[1], values[0]), with_values(values[0]),
              with_values(dataclasses.replace(values[0], unit="km"), values[1]),
              with_values(dataclasses.replace(values[0], kind="<f4"), values[1])]
    assert description.identifier not in others and len(set(others)) == len(others)
