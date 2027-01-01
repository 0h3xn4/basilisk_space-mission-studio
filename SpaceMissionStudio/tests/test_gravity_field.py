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

"""engine.gravity_field: the central body's spherical-harmonics field
(Earth GGM03S, Mars GGM2B and the package's own files) keeps the reference radius of its file (SRelD
K-04). The attached model matches an independent numpy evaluation of the
file's field, Basilisk's own radius would differ from it by
``(R_body/R_file)^2 - 1`` on J2, and a Mars run turns the orbit's node
about Mars's pole at the J2 rate of the file."""

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.migrations import MIGRATIONS

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"

# Basilisk 2.12's body constants (gravBodyFactory): equatorial radius and GM.
_BODIES = {
    "earth": (6378136.6, 3.986004415e14),  # [m], [m^3/s^2]
    "mars barycenter": (3396190.0, 4.2828314e13),  # [m], [m^3/s^2]
    "moon": (1737400.0, 4.902799e12),  # [m], [m^3/s^2]
    "venus": (6051800.0, 3.24858599e14),  # [m], [m^3/s^2]
    "mercury": (2439700.0, 2.203208e13),  # [m], [m^3/s^2]
    "jupiter barycenter": (71492000.0, 1.26712767881e17),  # [m], [m^3/s^2]
}
_DEGREE = 4  # degree and order of the comparison: zonal, tesseral and sectorial terms


def _field_path(body: str) -> Path:
    from spacemissionstudio.engine import gravity_field

    return gravity_field.field_path(body)


def _normalised_legendre(degree: int, sin_lat: float) -> np.ndarray:
    """Fully normalised associated Legendre functions P[n][m](sin_lat),
    without the Condon-Shortley phase (the geodesy convention of GGM03S and
    GGM2B), from the unnormalised recursion."""
    cos_lat = math.sqrt(1.0 - sin_lat ** 2)
    p = np.zeros((degree + 1, degree + 1))
    for m in range(degree + 1):
        p[m][m] = math.prod(range(1, 2 * m, 2)) * cos_lat ** m
        if m < degree:
            p[m + 1][m] = (2 * m + 1) * sin_lat * p[m][m]
        for n in range(m + 2, degree + 1):
            p[n][m] = ((2 * n - 1) * sin_lat * p[n - 1][m] - (n + m - 1) * p[n - 2][m]) / (n - m)
    for n in range(degree + 1):
        for m in range(n + 1):
            p[n][m] *= math.sqrt((2.0 - (m == 0)) * (2 * n + 1) * math.factorial(n - m) / math.factorial(n + m))
    return p


def _perturbing_potential(r: np.ndarray, c_bar, s_bar, gm: float, radius: float, degree: int) -> float:
    """sum over n = 2..degree of gm/r (radius/r)^n P[n][m] (C cos m lon + S
    sin m lon), with ``r`` in the body-fixed frame."""
    distance = float(np.linalg.norm(r))
    p = _normalised_legendre(degree, r[2] / distance)
    lon = math.atan2(r[1], r[0])
    total = 0.0
    for n in range(2, degree + 1):
        for m in range(n + 1):
            total += (radius / distance) ** n * p[n][m] * (c_bar[n][m] * math.cos(m * lon)
                                                           + s_bar[n][m] * math.sin(m * lon))
    return gm / distance * total


def _independent_field(r: np.ndarray, c_bar, s_bar, gm: float, radius: float, degree: int) -> np.ndarray:
    """The gradient of :func:`_perturbing_potential` by central differences."""
    step = 10.0  # [m]
    gradient = np.zeros(3)
    for k in range(3):
        offset = np.zeros(3)
        offset[k] = step
        gradient[k] = (_perturbing_potential(r + offset, c_bar, s_bar, gm, radius, degree)
                       - _perturbing_potential(r - offset, c_bar, s_bar, gm, radius, degree)) / (2.0 * step)
    return gradient


def _points(radius: float):
    """Body-fixed points 300 km to 2000 km above the reference radius, at
    several latitudes and longitudes."""
    for altitude, lat_deg, lon_deg in ((300e3, 10.0, 20.0), (800e3, -55.0, 140.0), (2000e3, 75.0, -100.0)):
        lat, lon = math.radians(lat_deg), math.radians(lon_deg)  # [rad]
        yield (radius + altitude) * np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon),
                                              math.sin(lat)])


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", sorted(_BODIES))
def test_the_attached_model_is_the_field_of_the_file(body):
    """The model field_model builds (evaluated by Basilisk with the body's
    radius) gives the perturbing acceleration of the file's own field:
    its coefficients at its own reference radius, with the body's GM
    (deviation D-07). Checked against an independent numpy evaluation to
    degree and order 4, to 1e-7."""
    from Basilisk.simulation.gravityEffector import loadGravFromFileToList

    from spacemissionstudio.engine import gravity_field

    body_radius, body_gm = _BODIES[body]
    path = _field_path(body)
    c_bar, s_bar, _, file_radius = loadGravFromFileToList(str(path), _DEGREE)
    model, field = gravity_field.field_model(path, _DEGREE, body_radius, body_gm)
    model.initializeParameters()
    assert field.reference_radius_m == file_radius
    for r in _points(file_radius):
        expected = _independent_field(r, c_bar, s_bar, body_gm, file_radius, _DEGREE)
        got = np.asarray(model.computeField(r.tolist(), _DEGREE, False)).ravel()
        assert np.linalg.norm(got - expected) < 1e-7 * np.linalg.norm(expected)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", ["earth", "mars barycenter"])
def test_the_body_radius_alone_would_rescale_the_field(body):
    """Basilisk's own setup puts the body's radius in place of the file's
    (initializeParameters(body), reproduced here by setting radEquator):
    that scales the degree-2-dominated field by (R_body/R_file)^2, 4.8e-4
    too weak for Mars and 9e-8 too strong for Earth (within 10 % of that
    factor, the rest being degrees 3 and 4). The fix removes exactly that."""
    from Basilisk.simulation.gravityEffector import loadGravFromFileToList
    from Basilisk.simulation.sphericalHarmonicsGravityModel import SphericalHarmonicsGravityModel

    from spacemissionstudio.engine import gravity_field

    body_radius, body_gm = _BODIES[body]
    path = _field_path(body)
    c_bar, s_bar, _, file_radius = loadGravFromFileToList(str(path), _DEGREE)
    fixed, _ = gravity_field.field_model(path, _DEGREE, body_radius, body_gm)
    plain = SphericalHarmonicsGravityModel()
    plain.cBar, plain.sBar, plain.maxDeg = c_bar, s_bar, _DEGREE
    plain.radEquator, plain.muBody = body_radius, body_gm  # [m], [m^3/s^2]
    for model in (fixed, plain):
        model.initializeParameters()
    scale = (body_radius / file_radius) ** 2 - 1.0  # [-]
    assert abs(scale) > 5e-8
    for r in _points(file_radius):
        a_fixed = np.asarray(fixed.computeField(r.tolist(), _DEGREE, False)).ravel()
        a_plain = np.asarray(plain.computeField(r.tolist(), _DEGREE, False)).ravel()
        relative = np.linalg.norm(a_plain) / np.linalg.norm(a_fixed) - 1.0  # [-]
        assert relative == pytest.approx(scale, rel=0.1)


def _scenario(body: str, degree: int, semi_major_axis_km: float, inclination_deg: float, raan_deg: float):
    """Template 01 moved to a circular orbit around ``body``, for one day,
    recorded once a minute."""
    scenario = load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json")
    scenario.gravity.central_body = body
    scenario.gravity.central_body_degree = degree
    orbit = scenario.spacecraft[0].orbit
    orbit.semi_major_axis_km = semi_major_axis_km  # [km]
    orbit.inclination_deg = inclination_deg  # [deg]
    orbit.raan_deg = raan_deg  # [deg]
    scenario.sim_settings.duration_days = 1.0  # [day]
    scenario.sim_settings.record_interval_s = 60.0  # [s]
    scenario.validate()
    return scenario


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body, orbit, file_name, file_radius_m, tolerance", [
    ("mars barycenter", (3900.0, 82.1, 47.6), "GGM2BData.txt", 3397e3, 0.01),
    ("jupiter barycenter", (100000.0, 70.5, 358.1), "jup365.txt", 71492e3, 0.03),
])
def test_a_run_turns_the_node_about_the_bodys_pole_at_the_fields_j2_rate(body, orbit, file_name, file_radius_m,
                                                                         tolerance):
    """A day around Mars with GGM2B and around Jupiter with JUP365, to degree
    2, in an orbit inclined about 45 deg to the body's equator (Mars's pole
    is at 37.1 deg inclination and 47.6 deg node in N, Jupiter's at 25.5 and
    358.1): the orbit's node on that equator (pole from the recorded planet
    orientation) turns at -1.5 n J2 (R/a)^2 cos i, with the file's J2 and
    reference radius and a the mean of the osculating semi-major axis,
    within 1 % at Mars (first-order theory fitted to osculating states; it
    agrees to 0.7 %) and 3 % at Jupiter, whose J2 is 7 times larger. The run
    records the field file as an input, and the field keeps its own radius."""
    from Basilisk.simulation.gravityEffector import loadGravFromFileToList

    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(_scenario(body, 2, *orbit))
    service.build(initialize=False)
    recorder = service._planet_state_out_msgs[body].recorder()
    service.scSim.AddModelToTask(service.dyn_task_name, recorder)
    service.initialize()
    result = service.run()

    assert service.gravity_field.path.name == file_name
    assert service.gravity_field.reference_radius_m == file_radius_m  # [m]
    assert Path(service._data_files["gravity_field"]["path"]).name == file_name

    t = result.series["sat-1.position_N"].time_s  # [s]
    r = result.series["sat-1.position_N"].data  # [m]
    v = result.series["sat-1.velocity_N"].data  # [m/s]
    pole = np.asarray(recorder.J20002Pfix).reshape(-1, 3, 3)[0][2]
    h_hat = np.cross(r, v)
    h_hat /= np.linalg.norm(h_hat, axis=1)[:, None]
    cos_i = float(np.mean(h_hat @ pole))
    assert 0.6 < cos_i < 0.8  # about 45 deg to the body's equator
    x_axis = np.cross(pole, [1.0, 0.0, 0.0])
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(pole, x_axis)
    node = np.cross(pole[None, :], h_hat)
    node_rate = np.polyfit(t, np.unwrap(np.arctan2(node @ y_axis, node @ x_axis)), 1)[0]  # [rad/s]

    c_bar, _, _, radius = loadGravFromFileToList(str(service.gravity_field.path), 2)
    j2 = -math.sqrt(5.0) * c_bar[2][0]  # [-]
    a = float(np.mean(result.series["sat-1.orbit_elements.semi_major_axis"].data))  # [m]
    expected = -1.5 * math.sqrt(service.mu / a ** 3) * j2 * (radius / a) ** 2 * cos_i  # [rad/s]
    assert node_rate == pytest.approx(expected, rel=tolerance)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body, radius_km", [("moon", 1737.4), ("mercury", 2439.7)])
def test_a_low_orbit_without_an_atmosphere_does_not_re_enter(body, radius_km):
    """The Moon and Mercury have no atmosphere (decision GF-7). An orbit 50 km
    above the surface has no finding. One whose lowest point is under the
    surface has hit it, and its results are affected."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema.findings import RESULTS_AFFECTED_RULES

    def warnings(eccentricity: float) -> list:
        scenario = _scenario(body, 0, radius_km + 50.0, 90.0, 0.0)  # [km]
        scenario.spacecraft[0].orbit.eccentricity = eccentricity
        scenario.sim_settings.duration_days = 0.1  # [day]
        service = SimulationService(scenario)
        service.build()
        return service.run().warnings

    assert warnings(0.0) == []
    (impact,) = warnings(0.05)
    assert impact.startswith("sat-1 hit the surface: below 0 km from")
    assert impact.rule_id == "run.surface_impact"
    assert impact.rule_id in RESULTS_AFFECTED_RULES


# -- the axes of the Moon's and Mercury's fields (decision GF-2) -----------


@pytest.mark.requires_basilisk
def test_the_moons_turn_is_spices_rotation_to_the_principal_axes():
    """The constant rotation equals SPICE's from MOON_ME_DE421 to
    MOON_PA_DE421 with NAIF's kernel moon_080317.tf (pxform, 2026-12-26), to
    1e-9."""
    from spacemissionstudio.engine import gravity_field

    np.testing.assert_allclose(gravity_field.field_axes("moon"), [
        [0.999999873255, 0.000329286000, -0.000380869119],
        [-0.000329285422, 0.999999945784, 0.000001579856],
        [0.000380869619, -0.000001454441, 0.999999927468]], rtol=0.0, atol=1e-9)
    assert gravity_field.frame_turns("moon", 0) == gravity_field.frame_turns("earth", 20) == {}


def _dcm(right_ascension_deg: float, declination_deg: float, meridian_deg: float) -> np.ndarray:
    """J2000 to the body-fixed axes with this pole and prime meridian."""
    def turn(axis: int, angle_deg: float) -> np.ndarray:
        c, s = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
        rows = {1: [[1.0, 0.0, 0.0], [0.0, c, s], [0.0, -s, c]], 3: [[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]]}
        return np.array(rows[axis])

    return turn(3, meridian_deg) @ turn(1, 90.0 - declination_deg) @ turn(3, 90.0 + right_ascension_deg)


@pytest.mark.requires_basilisk
def test_mercurys_turn_is_the_difference_of_the_two_prime_meridians():
    """HgM008's label gives the orientation of its axes, pck00010 that of
    IAU_MERCURY. On 2013-04-09 the rotation between them is the constant one
    to 5e-5 (its poles are 4e-5 rad apart), and in 2050 to 8e-4: the spin
    rates differ."""
    from spacemissionstudio.engine import gravity_field

    for day, tolerance in ((4846.0, 5e-5), (18262.0, 8e-4)):  # [day] from J2000
        century = day / 36525.0
        field = _dcm(281.0082 - 0.0328 * century, 61.4164 - 0.0049 * century, 329.75 + 6.138505441 * day)
        spice = _dcm(281.0097 - 0.0328 * century, 61.4143 - 0.0049 * century, 329.5469 + 6.1385025 * day)
        np.testing.assert_allclose(gravity_field.field_axes("mercury"), field @ spice.T, rtol=0.0, atol=tolerance)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body, orbit_km", [("moon", 1837.4), ("mercury", 2639.7)])
def test_only_the_gravity_reads_the_axes_of_the_field(body, orbit_km):
    """A run around the Moon or Mercury with a gravity field: the
    orientation the gravity body reads is SPICE's turned by the constant
    rotation, while SPICE's own message, which the stations and the sensors
    read, keeps the IAU frame. A point mass has no turn."""
    from spacemissionstudio.engine import gravity_field
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(body, 4, orbit_km, 90.0, 0.0)
    service = SimulationService(scenario)
    service.build()
    turned, = [m for m in service._field_axes_modules if m.ModelTag == f"fieldAxes_{body}"]
    spice, gravity = service._planet_state_out_msgs[body].read(), turned.planetOutMsg.read()
    axes = gravity_field.field_axes(body)
    np.testing.assert_allclose(gravity.J20002Pfix, axes @ np.array(spice.J20002Pfix), rtol=0.0, atol=1e-15)
    rate = np.array(spice.J20002Pfix_dot)  # [1/s] Basilisk turns the body with it inside a step
    assert rate.any()
    np.testing.assert_allclose(gravity.J20002Pfix_dot, axes @ rate, rtol=0.0, atol=1e-20)
    assert gravity_field.frame_turns(body, 0) == gravity_field.frame_turns("mars barycenter", 4) == {}


# -- the package's own files (decision GF-1) ------------------------------


def test_the_field_files_are_the_ones_the_records_name():
    """Each file of data/gravity has the SHA-256 that the Reference data
    window checks, and there is no file it does not list."""
    from spacemissionstudio.engine import reference_data

    assert {file.status for file in reference_data.gravity_files()} == {"ok"}
    assert {path.name for path in reference_data.GRAVITY_DIR.glob("*.txt")} == set(reference_data.GRAVITY_FILES)


def _build_script():
    """scripts/build_gravity_data.py as a module."""
    path = Path(__file__).resolve().parents[1] / "scripts" / "build_gravity_data.py"
    spec = importlib.util.spec_from_file_location("build_gravity_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_cof_file_is_copied_without_changing_a_number():
    """The build script reads GMAT's fixed columns, also where an S follows
    its C without a space or a zonal term has no S, and stops at the degree
    asked for."""
    build_gravity_data = _build_script()
    text = ("C a comment\n"
            "POTFIELD  3  3  0 3.24858592079000e+14 6.05100000000000e+06 1.00000000000000e+00\n"
            "RECOEF    2  0   -1.96972335776000e-06\n"
            "RECOEF    2  1    2.68026897805000e-08 1.32478025634000e-08\n"
            "RECOEF    2  2    8.57779845809000e-07-9.55361638001000e-08\n"
            "RECOEF    3  0    7.96824637191000e-07\n")
    assert build_gravity_data.from_cof(text, 2) == (
        "6.05100000000000e+06, 3.24858592079000e+14, 0.0, 2, 2, 1, 0.0, 0.0\n"
        "2, 0, -1.96972335776000e-06, 0.0\n"
        "2, 1, 2.68026897805000e-08, 1.32478025634000e-08\n"
        "2, 2, 8.57779845809000e-07, -9.55361638001000e-08\n")
    with pytest.raises(ValueError, match="a term is missing"):
        build_gravity_data.from_cof(text, 3)


def test_a_table_of_the_planetary_data_system_is_copied_without_changing_a_term():
    """The build script reads a SHADR table: the radius and the GM go to m
    and m^3/s^2, the coefficients are copied as text, the uncertainties and
    degree 1 are left out, and a table with a missing term is refused."""
    lines = [" 2.4400000000000000e+03, 2.2031863566000000E+04, 0.0000000000000000e+00,    2,    2,    1, 0.0, 0.0   ",
             "    1,    0, 0.0000000000000000e+00, 0.0000000000000000e+00, 0.0000000000000000e+00, 0.0   ",
             "    1,    1, 0.0000000000000000e+00, 0.0000000000000000e+00, 0.0000000000000000e+00, 0.0   ",
             "    2,    0,-2.2491009859417000E-05, 0.0000000000000000E+00, 3.7200000000000000E-10, 0.0   ",
             "    2,    1,-2.7282758752507000E-08,-1.9888560668829000E-08, 2.1600000000000000E-10, 2.2E-10",
             "    2,    2, 1.2457857052116000E-05,-4.2084297779026000E-09, 2.1000000000000000E-10, 2.1E-10"]
    build_gravity_data = _build_script()
    assert build_gravity_data.from_pds_table("\r\n".join(lines)) == (
        "2440000.0, 2.2031863566000e+13, 0.0, 2, 2, 1, 0.0, 0.0\n"
        "2, 0, -2.2491009859417000E-05, 0.0000000000000000E+00\n"
        "2, 1, -2.7282758752507000E-08, -1.9888560668829000E-08\n"
        "2, 2, 1.2457857052116000E-05, -4.2084297779026000E-09\n")
    with pytest.raises(ValueError, match="a term is missing"):
        build_gravity_data.from_pds_table("\n".join(lines[:-1]))


@pytest.mark.requires_basilisk
def test_jupiters_terms_are_the_kernels_normalised():
    """J2 = 0.0146965063 of the kernel's comments becomes C20 =
    -J2 / sqrt(5)."""
    from Basilisk.simulation.gravityEffector import loadGravFromFileToList

    c_bar, s_bar, gm, radius = loadGravFromFileToList(str(_field_path("jupiter barycenter")), 10)
    assert -math.sqrt(5.0) * c_bar[2][0] == pytest.approx(1.469650630e-2, rel=1e-12)
    assert -math.sqrt(9.0) * c_bar[4][0] == pytest.approx(-5.866085e-4, rel=1e-12)
    assert (gm, radius) == (1.266865319003704e17, 71492e3)
    assert not any(value for row in s_bar for value in row) and not any(row[m] for row in c_bar for m in range(1, len(row)))


def test_the_step_to_35_only_sets_the_version():
    """The migration to schema 35 (decision GF-6) changes only the version
    number."""
    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 34
    assert MIGRATIONS[34](json.loads(json.dumps(data))) == {**data, "schema_version": 35}
