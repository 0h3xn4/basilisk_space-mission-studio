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
"""Schema 32 (decisions ERP-1 to ERP-8): the push of the Earth's albedo and
infrared. The net flux factor against a patch sum of the Knocke model,
Basilisk's ``earthRadiationModel`` against the same sum and the analytic
infrared of a sphere, the size of the effect against published values for
a low orbit, the schema's refusals, round trip and migration, and runs that
are unchanged with it off."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import constants
from spacemissionstudio.engine import earth_radiation_pressure as erp
from spacemissionstudio.engine import facet_shadowing as fs
from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.scenario import FacetConfig, Scenario

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_OLR = 237.0  # [W/m^2] earthRadiationModel's irFluxMean default (Knocke 1988)
_ALBEDO = 0.3  # [-] its albedoAvg default
_S0 = 1361.0  # [W/m^2] the solar flux at 1 AU its documentation gives


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _patch_sum(r_sat, sun_dir, radius, n_lat=360, n_lon=720):
    """The Knocke patch model on an equal-angle grid, by hand: the summed
    albedo and infrared fluxes and their vector sums (direction from patch
    to spacecraft), for a spacecraft at ``r_sat`` and the Sun along
    ``sun_dir``, at 1 AU."""
    lat = (np.arange(n_lat) + 0.5) / n_lat * math.pi - math.pi / 2.0
    lon = (np.arange(n_lon) + 0.5) / n_lon * 2.0 * math.pi
    lat_g, lon_g = np.meshgrid(lat, lon, indexing="ij")
    normals = np.stack((np.cos(lat_g) * np.cos(lon_g), np.cos(lat_g) * np.sin(lon_g), np.sin(lat_g)), -1).reshape(-1, 3)
    areas = (radius ** 2 * (math.pi / n_lat) * (2.0 * math.pi / n_lon) * np.cos(lat_g)).reshape(-1)
    to_sat = np.asarray(r_sat, float) - radius * normals
    d = np.linalg.norm(to_sat, axis=1)
    hat = to_sat / d[:, None]
    cos_sat = np.einsum("ij,ij->i", normals, hat)
    cos_sun = normals @ np.asarray(sun_dir, float)
    seen = cos_sat > 0.0
    ir = np.where(seen, _OLR / math.pi * cos_sat * areas / d ** 2, 0.0)
    albedo = np.where(seen & (cos_sun > 0.0), _S0 / math.pi * _ALBEDO * cos_sun * cos_sat * areas / d ** 2, 0.0)
    return ((albedo.sum(), np.linalg.norm(albedo @ hat)), (ir.sum(), np.linalg.norm(ir @ hat)))


def _basilisk_fluxes(r_sat, sun_dir):
    """Basilisk's earthRadiationModel at its defaults, one step, the Earth at
    the origin with its axes those of the inertial frame."""
    from Basilisk.architecture import messaging
    from Basilisk.simulation import earthRadiationModel
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("p")
    process.addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    model = earthRadiationModel.EarthRadiationModel()
    earth = messaging.SpicePlanetStateMsgPayload()
    earth.PositionVector = [0.0, 0.0, 0.0]
    earth.PlanetName = "earth"
    earth.J20002Pfix = np.eye(3).tolist()
    sun = messaging.SpicePlanetStateMsgPayload()
    sun.PositionVector = list(constants.ASTRONOMICAL_UNIT_M * np.asarray(sun_dir, float))
    sun.PlanetName = "sun"
    state = messaging.SCStatesMsgPayload()
    state.r_BN_N = list(r_sat)
    messages = (messaging.SpicePlanetStateMsg().write(earth), messaging.SpicePlanetStateMsg().write(sun),
                messaging.SCStatesMsg().write(state))
    model.planetInMsg.subscribeTo(messages[0])
    model.sunPositionInMsg.subscribeTo(messages[1])
    model.spacecraftStateInMsg.subscribeTo(messages[2])
    sim.AddModelToTask("t", model)
    recorder = model.earthRadiationOutMsg.recorder()
    sim.AddModelToTask("t", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(0)
    sim.ExecuteSimulation()
    return (float(recorder.albedoFlux[-1]), float(recorder.irFlux[-1]), np.asarray(recorder.albedoDir_N[-1]),
            np.asarray(recorder.irDir_N[-1]))


@pytest.mark.parametrize("altitude_km", [400.0, 700.0, 1400.0, 20200.0])
def test_the_net_flux_factor_is_the_patch_sums_ratio_for_the_infrared(altitude_km):
    """For the infrared of a uniform sphere the factor is the ratio of the
    vector sum to the plain sum of the patch fluxes, and the net flux is
    the analytic F (R / r)^2."""
    radius = erp.authalic_radius_m()
    r = radius + altitude_km * 1e3
    _, (total, net) = _patch_sum([r, 0.0, 0.0], [0.0, 1.0, 0.0], radius)
    k = erp.net_flux_factor(r, radius)
    assert net / total == pytest.approx(k, rel=2e-3)
    assert net == pytest.approx(_OLR * (radius / r) ** 2, rel=2e-3)


@pytest.mark.parametrize("phase_deg", [0.0, 30.0, 60.0])
def test_the_net_flux_factor_holds_for_the_albedo_where_it_is_large(phase_deg):
    """For the albedo, with the Sun up to 60 deg from the zenith of the
    spacecraft at 400 km, the factor gives the net flux within 1 %."""
    radius = erp.authalic_radius_m()
    r = radius + 400e3
    phase = math.radians(phase_deg)
    (total, net), _ = _patch_sum([r, 0.0, 0.0], [math.cos(phase), math.sin(phase), 0.0], radius)
    assert net == pytest.approx(erp.net_flux_factor(r, radius) * total, rel=1e-2)


def test_the_factor_runs_from_one_half_at_the_surface_toward_one():
    """1/2 at the surface, 0.67 at 400 km, near 1 far away."""
    radius = 6.371e6
    assert erp.net_flux_factor(radius, radius) == pytest.approx(0.5)
    assert erp.net_flux_factor(radius + 400e3, radius) == pytest.approx(0.669, abs=1e-3)
    assert erp.net_flux_factor(1e3 * radius, radius) == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("altitude_km", [400.0, 700.0])
def test_basilisks_fluxes_are_the_plain_sums_and_point_away_from_the_earth(altitude_km):
    """Basilisk's model gives the plain patch sums (not the net flux) and,
    with the Sun at the zenith, directions straight up: so the force takes
    the factor times its flux (decision ERP-3)."""
    pytest.importorskip("Basilisk")
    radius = erp.authalic_radius_m()
    r = radius + altitude_km * 1e3
    albedo, ir, albedo_dir, ir_dir = _basilisk_fluxes([r, 0.0, 0.0], [1.0, 0.0, 0.0])
    (albedo_total, albedo_net), (ir_total, ir_net) = _patch_sum([r, 0.0, 0.0], [1.0, 0.0, 0.0], radius)
    assert albedo == pytest.approx(albedo_total, rel=1e-2)
    assert ir == pytest.approx(ir_total, rel=1e-2)
    assert erp.net_flux_factor(r, radius) * ir == pytest.approx(ir_net, rel=1e-2)
    assert erp.net_flux_factor(r, radius) * albedo == pytest.approx(albedo_net, rel=1e-2)
    assert ir / ir_net > 1.3  # the sum overstates the push by a third or more in a low orbit
    np.testing.assert_allclose(albedo_dir, [1.0, 0.0, 0.0], atol=1e-6)
    np.testing.assert_allclose(ir_dir, [1.0, 0.0, 0.0], atol=1e-6)


def test_the_sphere_like_force_is_cr_a_f_over_c():
    """The force on the SRP area is Cr A F / c along the flux."""
    force = erp.cannonball_force(300.0, [0.0, 0.0, 1.0], 2.0, 1.5)
    np.testing.assert_allclose(force, [0.0, 0.0, 1.5 * 2.0 * 300.0 / constants.SPEED_OF_LIGHT_M_S])


def test_a_black_plate_facing_the_earth_is_pushed_away_from_it():
    """A plate that absorbs all, facing the source, takes F A / c away from
    it; one facing away takes nothing; the solar pressure's own law is
    unchanged by the shared helper."""
    plate = fs.facet_arrays([FacetConfig(name="p", area_m2=2.0, normal_b=[0.0, 0.0, -1.0], location_b=[0.0, 0.0, 0.0],
                                         specular_coeff=0.0, diffuse_coeff=0.0)])
    pressure = 300.0 / constants.SPEED_OF_LIGHT_M_S
    force, torque = fs.radiation_force_torque(plate, np.ones(1), [0.0, 0.0, -1.0], pressure)
    np.testing.assert_allclose(force, [0.0, 0.0, 2.0 * pressure])
    np.testing.assert_allclose(torque, 0.0)
    force, _ = fs.radiation_force_torque(plate, np.ones(1), [0.0, 0.0, 1.0], pressure)
    np.testing.assert_allclose(force, 0.0)
    srp, _ = fs.srp_force_torque(plate, np.ones(1), [0.0, 0.0, -fs.AU_M])
    np.testing.assert_allclose(srp, [0.0, 0.0, 2.0 * fs.SOLAR_FLUX_EARTH / constants.SPEED_OF_LIGHT_M_S])


def test_the_force_reads_the_area_and_coefficient_of_the_srp_effector_when_the_run_starts():
    """Without facets the module takes its area and Cr from the solar
    pressure effector at Reset, so a Monte Carlo draw of the coefficient
    applies to the Earth's pressure too."""
    pytest.importorskip("Basilisk")
    from types import SimpleNamespace

    module = erp._make_module()("m", None, None, 0.0)
    module.srpEffector = SimpleNamespace(area=1.5, coefficientReflection=1.37)
    module.Reset(0)
    assert (module.area, module.coefficientReflection) == (1.5, 1.37)


def test_earth_radiation_pressure_needs_srp_and_the_earth():
    """The schema refuses it without enable_srp, and around another body."""
    scenario = _template("22")
    sc = scenario.spacecraft[0]
    sc.earth_radiation_pressure = True
    scenario.validate()
    sc.enable_srp = False
    with pytest.raises(ScenarioValidationError, match="set enable_srp too"):
        scenario.validate()
    moon = _template("22")
    moon.spacecraft[0].earth_radiation_pressure = True
    moon.gravity.central_body = "moon"
    moon.gravity.central_body_degree = 0
    with pytest.raises(ScenarioValidationError, match="earth_radiation_pressure is the Earth's"):
        moon.validate()


def test_earth_radiation_pressure_is_saved_only_when_set():
    """Off, the field is not written; on, it round-trips."""
    scenario = _template("22")
    assert "earth_radiation_pressure" not in json.dumps(scenario.to_dict()["spacecraft"][0])
    scenario.spacecraft[0].earth_radiation_pressure = True
    again = Scenario.from_dict(json.loads(json.dumps(scenario.to_dict())))
    assert again.spacecraft[0].earth_radiation_pressure is True


def test_the_step_to_32_only_sets_the_version():
    """The migration to schema 32 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 31
    assert migrations.MIGRATIONS[31](copy.deepcopy(data)) == {**data, "schema_version": 32}


def test_the_series_have_a_lineage_and_a_plot_title():
    """Both series name their module and have a title of their own."""
    from spacemissionstudio import plot_categories
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.results import TimeSeries

    scenario = _template("22")
    scenario.spacecraft[0].earth_radiation_pressure = True
    sc = scenario.spacecraft[0].name
    for name, columns in ((f"{sc}.earth_radiation.flux", erp.SOURCES),
                          (f"{sc}.earth_radiation.force_N", ("x", "y", "z"))):
        found = lineage_of(name, scenario)
        assert found is not None and found.producer == "sms_module", name
        series = TimeSeries(name, np.zeros(1), columns, np.zeros((1, len(columns))))
        assert plot_categories.categorize(name, series) is not None, name
        assert plot_categories.plot_group(name, series) == "Orbit"


def _run(scenario, on, days=0.25):
    from spacemissionstudio.engine.service import SimulationService

    scenario = copy.deepcopy(scenario)
    scenario.spacecraft[0].earth_radiation_pressure = on
    scenario.sim_settings.duration_days = days
    scenario.validate()
    return SimulationService(scenario).run()


def test_in_a_low_orbit_the_push_is_the_published_share_of_the_solar_pressure():
    """Template 22 (a 400-500 km orbit, a sphere-like area) over a few
    orbits: the mean Earth radiation acceleration against the mean solar
    one (with its shadow) is near the 38 % that Vielberg and Kusche (2020,
    J. Geodesy 94:43) found for GRACE (1.4e-8 against 3.7e-8 m/s^2), and of
    the same size in m/s^2 scaled to GRACE's area to mass ratio."""
    pytest.importorskip("Basilisk")
    scenario = _template("22")
    result = _run(scenario, True)
    sc = scenario.spacecraft[0]
    force = result.series[f"{sc.name}.earth_radiation.force_N"].data
    earth = np.linalg.norm(force, axis=1).mean() / sc.dry_mass_kg  # [m/s^2]
    lit = result.series[f"{sc.name}.eclipse.illumination_factor"].data.mean()
    solar = lit * sc.srp_coeff * sc.srp_area_m2 * _S0 / constants.SPEED_OF_LIGHT_M_S / sc.dry_mass_kg  # [m/s^2]
    assert 0.28 < earth / solar < 0.48
    position = result.series[f"{sc.name}.position_N"].data[:len(force)]
    outward = np.einsum("ij,ij->i", force, position) / np.linalg.norm(position, axis=1)
    assert np.all(outward > 0.95 * np.linalg.norm(force, axis=1))  # away from the Earth
    flux = result.series[f"{sc.name}.earth_radiation.flux"].data
    assert flux[:, 1].min() > 0.0 and flux[:, 0].min() == 0.0  # infrared always; no albedo in the shadow


def test_off_it_builds_nothing_and_on_it_moves_the_orbit():
    """Off (as every saved scenario is), the run builds no module of it and
    records none of its series (the golden outputs of the templates hold
    the results unchanged); on, the orbit moves by a small but nonzero
    amount."""
    pytest.importorskip("Basilisk")
    scenario = _template("22")
    name = scenario.spacecraft[0].name
    off = _run(scenario, False, days=0.05)
    assert not [series for series in off.series if ".earth_radiation." in series]
    on = _run(scenario, True, days=0.05)
    moved = np.linalg.norm(on.series[f"{name}.position_N"].data[-1] - off.series[f"{name}.position_N"].data[-1])
    assert 1e-3 < moved < 10.0  # [m]
