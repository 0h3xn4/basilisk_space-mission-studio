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
"""Thermal tie-ins (thermal review R14, decisions TT-01 to TT-05): a
dissipation can follow a reaction wheel's motor heat over the run
(``source`` ``wheel:<name>``) and a thermal sensor can read a node
(``sensors``); both are thermal section version 7, which a model without
them never writes. The solve puts the wheel's heat into the node over
time and reports each sensor beside its node."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema import thermal as thermal_schema
from spacemissionstudio.schema.scenario import Scenario, ScenarioValidationError
from spacemissionstudio.thermal import tie_ins

_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "33_microsat_thermal.json")
_MOTOR = {"motor_thermal_initial_temp_c": 20.0, "motor_thermal_efficiency": 0.6,
          "motor_thermal_ambient_resistance_w_c": 2.0, "motor_thermal_heat_capacity_j_c": 150.0,
          "motor_thermal_ambient_temp_c": 15.0}
_SENSOR = {"name": "therm-1", "kind": "thermal", "params": {
    "nHat_B": [0.0, 0.0, 1.0], "area_m2": 0.05, "absorptivity": 0.25, "emissivity": 0.34, "mass_kg": 0.3,
    "specific_heat_j_kg_k": 890.0, "initial_temp_c": 0.0, "power_draw_w": 0.5}}


def _data(tied: bool = True) -> dict:
    """Template 33 with a motor-thermal model on wheel rw-x and a thermal
    sensor; ``tied``: the thermal model takes the wheel's heat on the
    avionics node and the sensor reads the bus."""
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    sc = data["spacecraft"][0]
    next(a for a in sc["actuators"] if a["name"] == "rw-x")["params"].update(_MOTOR)
    sc["sensors"].append(copy.deepcopy(_SENSOR))
    if tied:
        sc["thermal"]["dissipations"].append({"name": "rw-x motor", "node": "avionics", "source": "wheel:rw-x"})
        sc["thermal"]["sensors"] = [{"name": "therm-1", "node": "bus"}]
    return data


def _load(data: dict) -> Scenario:
    scenario = Scenario.from_dict(data)
    scenario.validate()
    return scenario


def test_a_wheel_motor_and_a_thermal_sensor_are_offered_and_checked():
    """The context offers ``wheel:rw-x`` (a wheel with a motor-thermal
    model) beside the power-budget loads, and the thermal sensors; a wheel
    without one, a sensor of another kind and an unknown node are refused
    by name."""
    scenario = _load(_data())
    sc = scenario.spacecraft[0]
    context = thermal_schema.context_for(sc)
    assert "wheel:rw-x" in context.power_loads and "wheel:rw-y" not in context.power_loads
    assert context.thermal_sensors == ("therm-1",)
    for change, message in (
            (lambda t: t["dissipations"][-1].update(source="wheel:rw-y"), "'wheel:rw-y' is not a power-budget load "
                                                                          "or a wheel motor"),
            (lambda t: t["sensors"][0].update(name="css-1"), "sensor 'css-1' is not a thermal sensor"),
            (lambda t: t["sensors"][0].update(node="ghost"), "sensor 'therm-1': 'ghost' is not a node"),
            (lambda t: t["sensors"].append({"name": "therm-1", "node": "battery"}), "sensors names must be unique")):
        data = _data()
        change(data["spacecraft"][0]["thermal"])
        with pytest.raises(ScenarioValidationError, match=message):
            _load(data)


def test_the_tie_ins_save_as_version_7_and_a_model_without_them_as_before():
    """A section with a wheel dissipation or a sensor saves as version 7
    and loads back equal; template 33's own section still saves as
    its own version (5, meshed) with no ``sensors`` key."""
    scenario = _load(_data())
    saved = scenario.to_dict()["spacecraft"][0]["thermal"]
    assert saved["version"] == 7 and saved["sensors"] == [{"name": "therm-1", "node": "bus"}]
    assert Scenario.from_dict(scenario.to_dict()).spacecraft[0].thermal == scenario.spacecraft[0].thermal
    for keep in ("sensors", "dissipations"):
        section = dict(saved)
        if keep == "sensors":
            section["dissipations"] = section["dissipations"][:-1]
        else:
            section.pop("sensors")
        assert thermal_schema.required_version(section) == 7
    plain = _load(json.loads(_TEMPLATE.read_text(encoding="utf-8"))).to_dict()["spacecraft"][0]["thermal"]
    assert plain["version"] < 7 and "sensors" not in plain  # template 33 is meshed: version 5


def _run(time_s, motor_c, sensor_c) -> ResultSet:
    result = ResultSet("synthetic")
    result.add(TimeSeries("sat.actuator.rw-x.motor_temperature", time_s, ("temperature",), motor_c[:, None], "C"))
    result.add(TimeSeries("sat.sensor.therm-1", time_s, ("temperature",), sensor_c[:, None], "C"))
    return result


def test_the_wheel_s_heat_is_what_its_motor_gives_its_mount():
    """(T_motor - T_ambient) / R from the run's motor temperature, put
    into the network by the dissipation's shares on the case's times; on a
    case's own pass the run's mean, said in a note; a wheel the run did
    not record gives 0 W and says so."""
    t = np.linspace(0.0, 6000.0, 61)
    motor = 15.0 + 4.0 * (1.0 + np.sin(t / 1000.0))
    sc = NS(name="sat", actuators=[NS(name="rw-x", kind="reaction_wheel", params=dict(_MOTOR))])
    result = _run(t, motor, 0 * t)
    times, heat = tie_ins.wheel_heat(result, sc, "rw-x")
    assert np.allclose(heat, (motor - 15.0) / 2.0) and np.array_equal(times, t)
    network = NS(names=["a", "b", "c"], profiles=[("wheel:rw-x", np.array([0.0, 0.25, 0.75]))])
    case_t = np.linspace(0.0, 6000.0, 7)
    internal, notes = tie_ins.internal_loads(network, sc, result, case_t)
    expected = np.interp(case_t, t, (motor - 15.0) / 2.0)
    assert np.allclose(internal[:, 0], 0.0) and np.allclose(internal[:, 1] + internal[:, 2], expected)
    assert np.allclose(internal[:, 2], 3 * internal[:, 1]) and "motor heat from the run" in notes[0]
    flown, notes = tie_ins.internal_loads(network, sc, result, case_t, own_pass=True)
    assert np.allclose(flown.sum(axis=1), np.mean((motor - 15.0) / 2.0)) and "its own pass" in notes[0]
    missing, notes = tie_ins.internal_loads(network, sc, ResultSet("empty"), case_t)
    assert np.allclose(missing, 0.0) and "no motor temperature" in notes[0]
    assert tie_ins.internal_loads(NS(names=["a"], profiles=[]), sc, result, case_t) == (None, [])


def test_a_sensor_is_read_beside_its_node_over_the_same_time():
    """Over the window's span: the node's min, max and mean beside the
    sensor's own, and the difference of the means (node minus sensor)."""
    t = np.linspace(0.0, 6000.0, 601)
    sensor = 10.0 + 0.001 * t
    result = _run(t, 0 * t, sensor)
    case_t = np.linspace(0.0, 6000.0, 61)
    node = 12.0 + 0.001 * case_t
    case = NS(time_s=case_t, network=NS(names=["bus"]), temperature_c=lambda name: node)
    thermal = NS(sensors=[thermal_schema.ThermalSensorConfig("therm-1", "bus")])
    reading, = tie_ins.sensor_readings(case, thermal, NS(name="sat"), result, slice(30, None))
    assert reading.node_min_c == pytest.approx(15.0) and reading.node_max_c == pytest.approx(18.0)
    assert reading.sensor_min_c == pytest.approx(13.0) and reading.sensor_max_c == pytest.approx(16.0)
    assert reading.difference_k == pytest.approx(2.0, abs=0.01)
    assert reading.row("hot")["difference_k"] == reading.difference_k
    unrecorded, = tie_ins.sensor_readings(case, thermal, NS(name="sat"), ResultSet("empty"), slice(None))
    assert unrecorded.sensor_mean_c is None and unrecorded.difference_k is None


@pytest.mark.requires_basilisk
def test_the_solve_feeds_the_wheel_heat_and_reports_the_sensor():
    """Template 33 with the tie-ins, run for 0.05 days: the avionics
    node's dissipation is its bus load plus the wheel's motor heat over
    time; each case reports the sensor beside the bus node, and the record
    tables gain thermal_sensors. Without the tie-ins neither appears."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario = _load(_data())
    scenario.sim_settings.duration_days = 0.05
    result = api.run(scenario)
    analysis = api.thermal(scenario, result, base_dir=_TEMPLATE.parent, size_heaters=False)
    sc = scenario.spacecraft[0]
    times, heat = tie_ins.wheel_heat(result, sc, "rw-x")
    assert len(times) > 10
    case = analysis.cases[0]
    bus_load = case.network.dissipation_w[case.network.index("avionics")]
    expected = bus_load + np.interp(case.time_s, times, heat)
    assert np.allclose(case.flows["avionics"]["dissipation"], expected, atol=1e-9)
    assert any("wheel rw-x: motor heat from the run" in note for note in case.notes)
    reading, = case.sensors
    assert (reading.sensor, reading.node) == ("therm-1", "bus") and reading.sensor_mean_c is not None
    rows = records.tables(analysis)["thermal_sensors"]
    assert [r["case"] for r in rows] == [c.name for c in analysis.cases]
    plain = _load(_data(tied=False))
    plain.sim_settings.duration_days = 0.05
    other = api.thermal(plain, result, base_dir=_TEMPLATE.parent, size_heaters=False)
    assert "thermal_sensors" not in records.tables(other) and not other.cases[0].sensors
    assert not other.cases[0].network.profiles
