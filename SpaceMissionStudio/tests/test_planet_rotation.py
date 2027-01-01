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
"""The turning planet under the gravity model (ECSS-Q-ST-80C 7.1.7a; Phase
3 finding F-01). Basilisk 2.13 turns it right inside a step. These tests
fail with a Basilisk that does not."""

import math
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.requirement("Q-ST-80C 7.1.7a")

_SCENARIO = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "two_body_validation.json"
_R0_KM = [6778.137, 0.0, 0.0]  # [km]
_V0_KM_S = [0.0, 4.6, 6.0]  # [km/s]


def _kepler(r0, v0, mu, times):
    """Universal-variable two-body solution at ``times`` [s] (km, km^3/s^2)."""
    r0, v0 = np.asarray(r0, float), np.asarray(v0, float)
    rn = np.linalg.norm(r0)
    vr = r0 @ v0 / rn
    alpha = 2.0 / rn - v0 @ v0 / mu
    out = []
    for t in times:
        chi = math.sqrt(mu) * alpha * t
        for _ in range(50):
            z = alpha * chi * chi
            c = (1.0 - math.cos(math.sqrt(z))) / z if z > 1e-12 else 0.5
            s = (math.sqrt(z) - math.sin(math.sqrt(z))) / z ** 1.5 if z > 1e-12 else 1.0 / 6.0
            f = rn * vr / math.sqrt(mu) * chi ** 2 * c + (1.0 - alpha * rn) * chi ** 3 * s + rn * chi - math.sqrt(mu) * t
            df = rn * vr / math.sqrt(mu) * chi * (1.0 - z * s) + (1.0 - alpha * rn) * chi ** 2 * c + rn
            chi -= f / df
        z = alpha * chi * chi
        c = (1.0 - math.cos(math.sqrt(z))) / z if z > 1e-12 else 0.5
        s = (math.sqrt(z) - math.sin(math.sqrt(z))) / z ** 1.5 if z > 1e-12 else 1.0 / 6.0
        out.append((1.0 - chi ** 2 / rn * c) * r0 + (t - chi ** 3 / math.sqrt(mu) * s) * v0)
    return np.array(out)


def _run(rate_s, degree=0, days=0.5):
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_SCENARIO)
    scenario.epoch_utc = "2024-06-01T00:00:00"
    orbit = scenario.spacecraft[0].orbit
    orbit.type, orbit.position_km, orbit.velocity_km_s = "cartesian", _R0_KM, _V0_KM_S
    scenario.sim_settings.duration_days = days  # [day]
    scenario.sim_settings.dynamics_task_rate_s = rate_s  # [s]
    scenario.gravity.central_body_degree = degree
    service = SimulationService(scenario)
    result = service.run()
    series = result.series["sat-1.position_N"]
    return service, np.asarray(series.time_s), np.asarray(series.data) / 1e3


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("rate_s", [10.0, 60.0])  # [s]
def test_a_two_body_orbit_matches_kepler(rate_s):
    """A 400 km orbit stays within 1 cm of Kepler's solution for half a day,
    at the 10 s default step and at 60 s. Up to Basilisk 2.12 it was 148 m
    off after a day at 10 s."""
    service, t, r_km = _run(rate_s)
    mu_km3_s2 = service.grav_factory.gravBodies["earth"].mu / 1e9  # [km^3/s^2]
    error_m = np.linalg.norm(r_km[1:] - _kepler(_R0_KM, _V0_KM_S, mu_km3_s2, t[1:]), axis=1) * 1e3
    assert error_m.max() < 0.01


@pytest.mark.requires_basilisk
def test_spherical_harmonics_converge_with_the_step():
    """Degree 10 at 60 s agrees with 2 s to 1 cm over half a day: the field
    turns with the planet inside the step. With the app's own orientation
    of the middle of each step it was 0.5 m off after 6 h, and Basilisk 2.12
    alone 66 m at 10 s."""
    _service, t_coarse, r_coarse = _run(60.0, degree=10)
    _service, t_fine, r_fine = _run(2.0, degree=10)
    index = np.searchsorted(t_fine, t_coarse)
    assert np.linalg.norm(r_coarse - r_fine[index], axis=1).max() * 1e3 < 0.01


@pytest.mark.requires_basilisk
def test_the_gravity_reads_the_spice_message_that_the_other_models_read():
    """The Earth's gravity, the ground stations and guidance have one
    orientation: SPICE's output, which equals pxform(J2000, IAU_EARTH) at
    the end time. There is no copy between SPICE and the gravity body."""
    from Basilisk.topLevelModules import pyswice

    from spacemissionstudio.engine.time_system import utc_iso_to_spice_string

    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile, get_path

    service, t, _r = _run(10.0, days=0.01)
    for kernel in (DataFile.EphemerisData.naif0012, DataFile.EphemerisData.pck00010):
        pyswice.furnsh_c(str(get_path(kernel)))  # a finished run unloads its kernels
    et = pyswice.new_doubleArray(1)
    pyswice.str2et_c(utc_iso_to_spice_string("2024-06-01T00:00:00"), et)
    out = pyswice.new_doubleArray(9)
    pyswice.pxform_c("J2000", service.earth_frame, pyswice.doubleArray_getitem(et, 0) + t[-1], out)
    expected = np.array([pyswice.doubleArray_getitem(out, i) for i in range(9)]).reshape(3, 3)
    np.testing.assert_allclose(service.spice_object.planetStateOutMsgs[0].read().J20002Pfix, expected, atol=1e-12)
    assert service._field_axes_modules == []
    assert service.grav_factory.gravBodies["earth"].planetBodyInMsg.isSubscribedTo(
        service.spice_object.planetStateOutMsgs[0])
