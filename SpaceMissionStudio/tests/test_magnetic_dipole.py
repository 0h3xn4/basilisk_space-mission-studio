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

"""engine.magnetic_dipole: the magnetic field of Mercury and Jupiter
(decision GF-3) for the devices that read the World Magnetic Model around
the Earth: its size and polarity, a magnetometer against an independent
dipole in the planet's own frame, magnetic momentum management, a residual
dipole and momentum-bias rods, and the refusal around the other bodies."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.scenario import MAGNETIC_FIELDS, ActuatorConfig, ModelAnalysesConfig, SensorConfig

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
# Published dipoles: the size at the equator [T], the tilt [rad], the east longitude of the tilt [rad], the reference
# radius [m], and the direction of the moment along the pole (+1: the field at the equator points south).
_DIPOLES = {
    "mercury": (200e-9, 0.0, 0.0, 2440e3, -1.0),
    "jupiter barycenter": (4.177e-4, math.radians(10.25), math.radians(163.62), 71492e3, 1.0),
}
_ORBIT_KM = {"mercury": 2840.0, "jupiter barycenter": 100000.0}


def _around(body: str):
    """Template 13 (wheels and torque rods), moved to a low orbit of
    ``body`` for twenty minutes."""
    scenario = load_scenario(next(_TEMPLATES.glob("13_*.json")))
    scenario.gravity.central_body = body
    scenario.gravity.central_body_degree = 2
    scenario.gravity.central_body_order = None
    scenario.gravity.third_body_perturbers = ["sun"]
    scenario.ground_stations = []
    scenario.mission_sequence = []
    sc = scenario.spacecraft[0]
    sc.orbit.semi_major_axis_km = _ORBIT_KM.get(body, 8000.0)
    sc.enable_drag = False
    sc.rf_link = None
    scenario.sim_settings.duration_days = 1200.0 / 86400.0  # [day]
    return scenario


def _dipole_field(body: str, r_p: np.ndarray) -> np.ndarray:
    """The dipole's field [T] at ``r_p`` [m], both in the planet's frame."""
    size, tilt, longitude, radius, sign = _DIPOLES[body]
    moment = sign * size * np.array([math.sin(tilt) * math.cos(longitude), math.sin(tilt) * math.sin(longitude),
                                     math.cos(tilt)])
    distance = np.linalg.norm(r_p)
    r_hat = r_p / distance
    return (radius / distance) ** 3 * (3.0 * r_hat * float(r_hat @ moment) - moment)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", sorted(_DIPOLES))
def test_a_magnetometer_reads_the_planets_dipole(body):
    """A magnetometer without noise around Mercury and Jupiter reads the
    published dipole, computed here from the recorded position, attitude
    and planet orientation, to 0.1 % (the planet turns by up to 9e-4 rad
    within a recording step of Jupiter's rotation)."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    from spacemissionstudio.engine.service import SimulationService

    scenario = _around(body)
    sc = scenario.spacecraft[0]
    sc.sensors = [SensorConfig(kind="magnetometer", name="mag-1")]
    scenario.validate()
    service = SimulationService(scenario)
    service.build(initialize=False)
    recorder = service._planet_state_out_msgs[body].recorder()
    service.scSim.AddModelToTask(service.dyn_task_name, recorder)
    service.initialize()
    result = service.run()

    measured = next(series for name, series in result.series.items() if "mag-1" in name)
    position = result.series[f"{sc.name}.position_N"]
    attitude = result.series[f"{sc.name}.attitude_sigma_BN"].data
    times = np.asarray(recorder.times()) * 1e-9  # [s]
    turns = np.asarray(recorder.J20002Pfix).reshape(-1, 3, 3)
    size = _DIPOLES[body][0]
    for k in range(1, len(measured.time_s), max(1, len(measured.time_s) // 5)):
        assert measured.time_s[k] == position.time_s[k]
        dcm_pn = turns[int(np.argmin(np.abs(times - measured.time_s[k])))]
        expected = rbk.MRP2C(attitude[k]) @ dcm_pn.T @ _dipole_field(body, dcm_pn @ position.data[k])
        assert np.linalg.norm(measured.data[k] - expected) < 1e-3 * size


@pytest.mark.requires_basilisk
def test_jupiters_field_points_south_at_its_equator_and_mercurys_north():
    """Jupiter's polarity is the opposite of the Earth's, Mercury's the
    same: the field at the equator points along minus the pole at Jupiter
    and along the pole at Mercury. Basilisk's helper gives every planet the
    Earth's; this fails if the model goes back to it."""
    from types import SimpleNamespace

    from Basilisk.architecture import messaging

    from spacemissionstudio.engine import magnetic_dipole

    sim = SimpleNamespace(AddModelToTask=lambda task, module: None)
    planet = messaging.SpicePlanetStateMsg().write(messaging.SpicePlanetStateMsgPayload())
    jupiter = magnetic_dipole.build(sim, "task", "jupiter barycenter", planet)
    mercury = magnetic_dipole.build(sim, "task", "mercury", planet)
    # JRM33's coefficients [T] from its published size, tilt and longitude.
    assert (jupiter.g10, jupiter.g11, jupiter.h11) == pytest.approx((4.1103e-4, -7.131e-5, 2.096e-5), rel=1e-3)
    assert (mercury.g10, mercury.g11, mercury.h11) == pytest.approx((-200e-9, 0.0, 0.0))
    assert set(magnetic_dipole.SOURCES) == set(MAGNETIC_FIELDS) - {"earth"}


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("mode", ["magnetic momentum management", "momentum bias"])
@pytest.mark.parametrize("body", sorted(_DIPOLES))
def test_torque_rods_work_in_the_planets_field(body, mode):
    """Magnetic momentum management (template 13) and a momentum-bias
    spacecraft's rods run around Mercury and Jupiter: the rods are
    commanded in the dipole model's field, and no coefficient file is an
    input of the run."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _around(body)
    if mode == "momentum bias":
        _momentum_bias(scenario.spacecraft[0])
    scenario.validate()
    service = SimulationService(scenario)
    result = service.run()
    rods = next(series for name, series in result.series.items() if "dipole" in name)
    assert np.abs(rods.data).max() > 0.0
    assert service._mag_field_model.ModelTag == "magneticFieldCenteredDipole"
    assert "magnetic_field" not in service._data_files


@pytest.mark.requires_basilisk
def test_a_residual_dipole_feels_mercurys_field():
    """The recorded torque of a residual dipole m around Mercury is m x B
    with a field between 100 and 260 nT at 400 km (the dipole's 200 nT at
    the equator's surface, up to twice that over a pole)."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _around("mercury")
    sc = scenario.spacecraft[0]
    sc.model_analyses = ModelAnalysesConfig(disturbance_torques=True, residual_dipole_a_m2=[0.0, 0.0, 1.0])
    scenario.validate()
    result = SimulationService(scenario).run()
    field = np.linalg.norm(result.series[f"{sc.name}.disturbance.magnetic_field_body"].data[1:], axis=1)
    assert field.min() > 100e-9 and field.max() < 260e-9
    torque = np.linalg.norm(result.series[f"{sc.name}.disturbance.magnetic_torque"].data[1:], axis=1)
    assert 0.0 < torque.max() <= field.max()


def _rods_away(sc):
    sc.magnetic_momentum_management = None
    sc.actuators = [a for a in sc.actuators if a.kind != "magnetic_torque_rod"]


def _magnetometer(sc):
    _rods_away(sc)
    sc.sensors = [SensorConfig(kind="magnetometer", name="mag-1")]


def _residual_dipole(sc):
    _rods_away(sc)
    sc.model_analyses = ModelAnalysesConfig(disturbance_torques=True, residual_dipole_a_m2=[0.0, 0.0, 1.0])


def _rods_only(sc):
    """Template 13 as it is: magnetic momentum management."""


def _momentum_bias(sc):
    """One wheel with a bias momentum, and the rods."""
    sc.magnetic_momentum_management = None
    sc.fsw_mode, sc.fsw_params = "momentumBias", {"nadir_axis_b": [0.0, 0.0, 1.0]}
    wheel = ActuatorConfig("reaction_wheel", "bias", {"gsHat_B": [0.0, 1.0, 0.0], "rw_type": "custom",
                                                      "Omega_max": 6000.0, "u_max": 0.05, "Js": 9.56e-3,
                                                      "Omega": 3000.0})
    sc.actuators = [wheel] + [a for a in sc.actuators if a.kind == "magnetic_torque_rod"]


@pytest.mark.parametrize("body", ["moon", "venus", "mars barycenter", "sun"])
@pytest.mark.parametrize("change, message", [(_magnetometer, "'magnetometer' sensor"), (_rods_only, "magnetic_momentum"),
                                             (_residual_dipole, "residual_dipole_a_m2"),
                                             (_momentum_bias, "momentum-bias torque rods")])
def test_a_body_without_a_field_model_is_refused_with_the_bodies_that_have_one(body, change, message):
    """Around the Moon, Venus, Mars and the Sun each user of a magnetic
    field is refused at validation; the message says which bodies have a
    field model. Mercury and Jupiter pass."""
    scenario = _around(body)
    scenario.gravity.central_body_degree = 0
    scenario.gravity.third_body_perturbers = [] if body == "sun" else ["sun"]
    change(scenario.spacecraft[0])
    with pytest.raises(ScenarioValidationError, match=message) as refused:
        scenario.validate()
    assert "'earth' or 'mercury' or 'jupiter barycenter'" in str(refused.value)
    for allowed in _DIPOLES:
        passes = _around(allowed)
        change(passes.spacecraft[0])
        passes.validate()
