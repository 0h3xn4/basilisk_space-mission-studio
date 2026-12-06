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

"""Sensor faults reach the flight software (decision SF-1, the owner's
choice of 2026-11-30 on TPL-B5). Before, a sun sensor's or a
magnetometer's ``fault_mode`` changed its reading only: the Sun heading
estimated from sun sensors and the torque rods' momentum management used
their own copies of the sensors, without the faults. Now a copy takes the
sensor's fault and the sensor's seed."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine.seeds import link_seeds
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import SensorConfig

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def test_a_copy_takes_the_seed_of_its_sensor():
    """The copy gets the sensor's seed. A copy that is a task model (it has
    a seed in the run's list) gets the new seed in the list too; a copy
    outside the list is not added to it."""
    sensor = SimpleNamespace(ModelTag="sat-1_mag-1", RNGSeed=11)
    tam = SimpleNamespace(ModelTag="sat-1_desatTAM", RNGSeed=22)
    css_sensor = SimpleNamespace(ModelTag="sat-1_css-1", RNGSeed=33)
    css_copy = SimpleNamespace(ModelTag="sat-1_css-1_est", RNGSeed=0x1badcad1)
    seeds = {"sat-1_mag-1": 11, "sat-1_desatTAM": 22, "sat-1_css-1": 33}
    link_seeds([(tam, sensor), (css_copy, css_sensor)], seeds)
    assert tam.RNGSeed == 11 and css_copy.RNGSeed == 33
    assert seeds == {"sat-1_mag-1": 11, "sat-1_desatTAM": 11, "sat-1_css-1": 33}


def _css_run(fault: dict | None):
    """Template 14 (Sun-safe pointing from the sun sensors' estimate) for
    7.2 minutes, with ``fault`` added to css-1's parameters: the service
    and its result."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(_TEMPLATES.glob("14_*.json")))
    scenario.sim_settings.duration_days = 0.005  # [day]
    if fault:
        scenario.spacecraft[0].sensors[0].params.update(fault)
    service = SimulationService(scenario)
    return service, service.run()


@pytest.mark.requires_basilisk
def test_a_stuck_sun_sensor_changes_the_flight_softwares_sun_heading_estimate():
    """css-1 stuck at its largest output (1.0) pulls the estimated Sun
    heading towards css-1's direction. Before, the estimate was the same
    as without the fault."""
    _, nominal = _css_run(None)
    _, faulted = _css_run({"fault_mode": "stuck_max"})
    estimate = nominal.series["sat-1.sun_heading_body_estimated"].data
    estimate_faulted = faulted.series["sat-1.sun_heading_body_estimated"].data
    cos_angle = np.sum(estimate * estimate_faulted, axis=1) / (
        np.linalg.norm(estimate, axis=1) * np.linalg.norm(estimate_faulted, axis=1))
    angle_deg = np.degrees(np.arccos(np.clip(cos_angle, -1.0, 1.0)))  # [deg]
    assert angle_deg.max() > 5.0  # [deg]
    reading = faulted.series["sat-1.sensor.css-1"].data[:, 0]
    assert np.all(reading == 1.0)  # the reading had the fault before too


@pytest.mark.requires_basilisk
def test_the_estimates_copy_draws_the_same_random_fault_values_as_the_sensor():
    """``random`` replaces each sample with fresh noise. The flight
    software's copy of css-1 has the sensor's seed, so it reads the same
    values as the reading the user sees, sample by sample."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(_TEMPLATES.glob("14_*.json")))
    scenario.sim_settings.duration_days = 0.005  # [day]
    scenario.spacecraft[0].sensors[0].params.update({"fault_mode": "random", "fault_noise_std": 0.3})
    service = SimulationService(scenario)
    service.build(initialize=False)
    copy_of_css_1 = service._css_estimation_devices[0][0]
    recorder = copy_of_css_1.cssDataOutMsg.recorder()
    service.scSim.AddModelToTask(service.dyn_task_name, recorder)
    service.initialize()
    result = service.run()

    reading = result.series["sat-1.sensor.css-1"].data[:, 0]
    copy_reading = np.array(recorder.OutputData)
    assert copy_reading.shape == reading.shape
    assert np.count_nonzero(reading) > 50 and len(np.unique(reading)) > 50  # noise, not the cosine
    assert np.array_equal(copy_reading, reading)
    assert service._rng_seeds["sat-1_css-1"] == copy_of_css_1.RNGSeed


def _mtb_run(fault: dict | None):
    """Template 13 (torque-rod momentum management) for 14.4 minutes with
    a magnetometer mag-1, with ``fault`` in its parameters when given."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(_TEMPLATES.glob("13_*.json")))
    scenario.sim_settings.duration_days = 0.01  # [day]
    params = {"noise_std_tesla": [0.0, 0.0, 0.0]}  # [T]
    params.update(fault or {})
    scenario.spacecraft[0].sensors.append(SensorConfig(kind="magnetometer", name="mag-1", params=params))
    service = SimulationService(scenario)
    return service, service.run()


@pytest.mark.requires_basilisk
def test_a_magnetometer_fault_reaches_momentum_management():
    """mag-1's x axis stuck at 0 T changes the torque rods' commanded
    dipoles. A magnetometer without a fault leaves them as they were."""
    _, nominal = _mtb_run(None)
    _, faulted = _mtb_run({"fault_mode": "stuck_value", "fault_axis": 0, "stuck_value_tesla": 0.0})
    dipoles = nominal.series["sat-1.mtb_dipole_commanded"].data
    dipoles_faulted = faulted.series["sat-1.mtb_dipole_commanded"].data
    assert dipoles.shape == dipoles_faulted.shape
    assert np.max(np.abs(dipoles - dipoles_faulted)) > 1e-3 * np.max(np.abs(dipoles))  # [A*m^2]
    assert np.all(faulted.series["sat-1.sensor.mag-1"].data[:, 0] == 0.0)


@pytest.mark.requires_basilisk
def test_momentum_managements_magnetometer_spikes_with_the_sensors_seed():
    """A spiking magnetometer: the magnetometer of momentum management has
    the sensor's seed, in the run and in the provenance."""
    service, result = _mtb_run({"fault_mode": "spiking", "fault_axis": 2, "spike_probability": 0.05,
                                "spike_amount": 3.0})
    seeds = result.provenance.rng_seeds
    assert seeds["sat-1_desatTAM"] == seeds["sat-1_mag-1"]


@pytest.mark.requires_basilisk
def test_a_sensor_without_a_fault_leaves_the_flight_software_as_before():
    """"none" spelled out changes nothing: the estimate is the same as with
    no fault_mode at all. Each copy takes its sensor's seed, fault or not
    (decision SF-5)."""
    service, nominal = _css_run(None)
    sensors = service.scenario.spacecraft[0].sensors
    assert len(service._seed_links) == sum(s.kind == "coarse_sun_sensor" for s in sensors)
    _, explicit = _css_run({"fault_mode": "none"})
    assert np.array_equal(nominal.series["sat-1.sun_heading_body_estimated"].data,
                          explicit.series["sat-1.sun_heading_body_estimated"].data)


@pytest.mark.requires_basilisk
def test_noisy_copies_without_a_fault_each_draw_their_sensors_noise():
    """Two noisy sun sensors without a fault: each copy of the estimate has
    its own sensor's seed, so it reads the noise the user sees, and the two
    copies draw different noise. Before, each copy kept Basilisk's default
    seed (no task holds it), and every copy drew the same noise (audit E5,
    decision SF-5)."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(_TEMPLATES.glob("14_*.json")))
    scenario.sim_settings.duration_days = 0.005  # [day]
    for sensor in scenario.spacecraft[0].sensors[:2]:
        sensor.params["noise_std"] = 0.05  # [-] of the full output
    service = SimulationService(scenario)
    service.build(initialize=False)
    copies = service._css_estimation_devices[0][:2]
    recorders = [copy.cssDataOutMsg.recorder() for copy in copies]
    for recorder in recorders:
        service.scSim.AddModelToTask(service.dyn_task_name, recorder)
    service.initialize()
    result = service.run()

    seeds = [copy.RNGSeed for copy in copies]
    assert seeds == [service._rng_seeds["sat-1_css-1"], service._rng_seeds["sat-1_css-2"]]
    assert seeds[0] != seeds[1]
    for name, recorder in zip(("css-1", "css-2"), recorders, strict=True):
        assert np.array_equal(np.array(recorder.OutputData), result.series[f"sat-1.sensor.{name}"].data[:, 0])
