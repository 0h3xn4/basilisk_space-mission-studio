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
"""Tests for spacemissionstudio.engine.spacecraft_templates. All but the
last run without Basilisk.
"""

import pytest

from spacemissionstudio.engine.spacecraft_templates import SPACECRAFT_TEMPLATES


def test_every_template_builds_a_valid_spacecraft_config():
    """Every spacecraft preset builds a spacecraft that validates."""
    for template in SPACECRAFT_TEMPLATES:
        config = template.build()
        config.validate()  # raises ScenarioValidationError with a specific message on anything bad


def test_every_template_has_a_name_and_description():
    """Every preset has a name and a description."""
    for template in SPACECRAFT_TEMPLATES:
        assert template.name.strip()
        assert template.description.strip()


def test_template_names_are_unique():
    """No two presets share a name."""
    names = [t.name for t in SPACECRAFT_TEMPLATES]
    assert len(names) == len(set(names))


def test_build_returns_a_fresh_instance_each_call():
    """Regression-guard: two calls to the same template's build() must not
    share mutable state (e.g. the same sensors/actuators list object) --
    mutating one build()'s result must not affect the next one's.
    """
    for template in SPACECRAFT_TEMPLATES:
        first = template.build()
        second = template.build()
        assert first is not second
        first.name = "mutated"
        assert second.name != "mutated"
        if first.sensors:
            first.sensors.append("not a real sensor")
            assert len(second.sensors) != len(first.sensors)


def test_presets_cover_the_100_to_500_kg_class_with_fitting_inertias():
    """The class this app is for: no CubeSats."""
    masses = sorted(t.build().dry_mass_kg for t in SPACECRAFT_TEMPLATES)
    assert masses == [100.0, 150.0, 300.0, 500.0]  # [kg]
    for template in SPACECRAFT_TEMPLATES:
        config = template.build()
        mean_inertia = sum(config.inertia_kg_m2[i] for i in (0, 4, 8)) / 3.0  # [kg*m^2]
        assert config.dry_mass_kg * 0.5 ** 2 / 6.0 <= mean_inertia <= config.dry_mass_kg * 2.5 ** 2 / 6.0


def test_sun_safe_presets_put_array_sensor_and_sun_axis_on_the_same_face():
    """Every Sun-safe preset, as the templates of later waves were made from
    it (``detailed=False``), has its array, a sun sensor and the Sun axis on
    one face, three wheels and three torque rods with zero bias, and drag and
    SRP on."""
    for template in SPACECRAFT_TEMPLATES:
        config = template.build(detailed=False)
        if config.fsw_mode != "sunSafePoint":
            continue
        sun_axis = config.fsw_params["sHatBdyCmd"]
        assert config.power.panel_normal_b == sun_axis
        assert any(s.kind == "coarse_sun_sensor" and s.params["nHat_B"] == sun_axis for s in config.sensors)
        assert [a.kind for a in config.actuators] == ["reaction_wheel"] * 3 + ["magnetic_torque_rod"] * 3
        assert config.magnetic_momentum_management.wheel_speed_biases_rad_s == [0.0, 0.0, 0.0]
        assert config.enable_drag and config.enable_srp


def test_detailed_presets_carry_the_flight_detail():
    """Built as offered (template detail review, decision TD-W1-1), every
    preset carries the catalog's datasheet sensors (a star tracker, a gyro, a
    sun sensor on each of the six faces, a magnetometer), four wheels in a
    pyramid that reach every axis alike, and navigation errors; a Sun-safe
    preset still has its sun sensor and array on the Sun axis, and its torque
    rods steer all four wheels."""
    import numpy as np

    from spacemissionstudio.engine.device_catalog import CATALOG

    datasheet = {entry.product_name: entry.params for entry in CATALOG}
    for template in SPACECRAFT_TEMPLATES:
        config = template.build()
        sensors = {s.name: s for s in config.sensors}
        assert sensors["st-1"].params == datasheet["ASTRO APS"]
        assert sensors["imu-1"].params == datasheet["ARIETIS-NS"]
        assert sensors["mag-1"].params == datasheet["MM200"]
        normals = sorted(tuple(s.params["nHat_B"]) for s in config.sensors if s.kind == "coarse_sun_sensor")
        assert normals == sorted([(0.0, 0.0, 1.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0),
                                  (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)])
        axes = np.array([a.params["gsHat_B"] for a in config.actuators if a.kind == "reaction_wheel"])
        assert axes.shape == (4, 3)
        np.testing.assert_allclose(np.abs(axes), 1.0 / np.sqrt(3.0), atol=1e-6)  # [-] every axis alike
        assert np.linalg.matrix_rank(axes[:3]) == 3  # any three wheels still control all axes
        nav = config.navigation_error
        assert nav.any_error and nav.attitude_bound_deg == pytest.approx(3 * 8.0 / 3600.0, abs=1e-5)  # [deg]
        if config.magnetic_momentum_management is not None:
            assert config.magnetic_momentum_management.wheel_speed_biases_rad_s == [0.0] * 4  # [rad/s]
        if config.fsw_mode == "sunSafePoint":
            assert config.power.panel_normal_b == config.fsw_params["sHatBdyCmd"] == sensors["css-1"].params["nHat_B"]


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("template", [t for t in SPACECRAFT_TEMPLATES if t.build().fsw_mode == "sunSafePoint"],
                         ids=lambda t: t.name)
def test_sun_safe_preset_points_at_the_sun_at_the_default_step(template):
    """Flown as built, at SimSettings' default 10 s step: +Z settles on the
    Sun (70 s in a real run) and stays there."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.scenario import GravityConfig, Scenario, SimSettings

    spacecraft = template.build()
    spacecraft.name = "sat-1"
    scenario = Scenario(name=template.name, epoch_utc="2030-01-01T00:00:00", simulation_mode="full_attitude",
                        gravity=GravityConfig(central_body="earth", central_body_degree=2,
                                              third_body_perturbers=["sun"]),
                        sim_settings=SimSettings(duration_days=20.0 / 1440.0), spacecraft=[spacecraft])  # [day]
    sun = SimulationService(scenario).run().series["sat-1.sun_heading_body"]
    assert sun.data[sun.time_s >= 300.0, 2].min() > 0.99  # [-] +Z on the Sun from 5 minutes on


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("template", [t for t in SPACECRAFT_TEMPLATES if t.build().magnetic_momentum_management],
                         ids=lambda t: t.name)
def test_torque_rods_unload_spun_up_wheels_within_an_orbit(template):
    """Wheels spun to 1500/-1000/800 RPM are back under 10 RPM after one
    ~95 min orbit (under 2 RPM in a real run), while +Z stays on the Sun."""
    import numpy as np

    from spacemissionstudio.engine.orbit_design import raan_for_ltan_deg
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.scenario import GravityConfig, Scenario, SimSettings

    spacecraft = template.build()
    spacecraft.name = "sat-1"
    spacecraft.orbit.raan_deg = raan_for_ltan_deg("2030-01-01T00:00:00")  # [deg] 10:30 LTAN
    wheels = [a for a in spacecraft.actuators if a.kind == "reaction_wheel"]
    for wheel, rpm in zip(wheels, (1500.0, -1000.0, 800.0)):  # [RPM]
        wheel.params["Omega"] = rpm
    scenario = Scenario(name=template.name, epoch_utc="2030-01-01T00:00:00", simulation_mode="full_attitude",
                        gravity=GravityConfig(central_body="earth", central_body_degree=2,
                                              third_body_perturbers=["sun"]),
                        sim_settings=SimSettings(duration_days=100.0 / 1440.0), spacecraft=[spacecraft])  # [day]
    result = SimulationService(scenario).run()
    final_rpm = result.series["sat-1.rw_speeds"].data[-1] * 30.0 / np.pi  # [RPM]
    assert np.abs(final_rpm).max() < 10.0  # [RPM]
    sun = result.series["sat-1.sun_heading_body"]
    assert sun.data[sun.time_s >= 600.0, 2].min() > 0.99  # [-]
