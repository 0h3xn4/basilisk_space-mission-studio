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
"""The Earth's magnetic field and McIlwain's L (engine.magnetic_shell),
idea I42-15: the harmonics against NOAA's published test values, the
field-line trace against a dipole, for which L is known exactly."""

import math

import numpy as np
import pytest

from spacemissionstudio.engine import geodesy
from spacemissionstudio.engine import magnetic_shell as shell

# NOAA NCEI, WMM2025_TestValues.txt (public domain), at 2025.0:
# height [km], geodetic latitude, longitude [deg], north, east, down [nT].
WMM2025_TEST_VALUES = (
    (28, 89, -121, -255.388723, -1482.460628, 56194.288771),
    (54, 82, 87, 1324.336929, 1883.428620, 56740.772059),
    (65, 43, 93, 24299.852822, 210.517066, 50037.923998),
    (51, -33, 109, 21737.778822, -2090.274098, -52710.003920),
    (39, -59, -8, 14358.095523, -4049.107540, -24389.086374),
    (94, -29, -110, 23275.471080, 6559.046509, -19063.605287),
    (18, 0, 21, 29274.811882, 659.800118, -14316.722540),
)


def _fixed(latitude_deg, longitude_deg, altitude_km) -> np.ndarray:
    """A geodetic point, Earth-fixed [Earth radii]."""
    r = geodesy.geodetic_to_pcpf(math.radians(latitude_deg), math.radians(longitude_deg), altitude_km * 1e3)
    return r / 1e3 / shell.REFERENCE_RADIUS_KM


def test_the_harmonics_give_noaas_test_values():
    """The spherical harmonics, with the coefficients of NOAA's World
    Magnetic Model 2025 (Basilisk's support data), give NOAA's own test
    values to 0.01 nT."""
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

    from spacemissionstudio.engine import kernels

    path = kernels.cached_path(DataFile.MagneticFieldData.WMM)
    g, h = np.zeros((13, 13)), np.zeros((13, 13))
    for line in path.read_text(encoding="ascii").splitlines()[1:]:
        words = line.split()
        if len(words) == 6:
            n, m = int(words[0]), int(words[1])
            g[n, m], h[n, m] = float(words[2]), float(words[3])
    field = shell.InternalField(g, h)
    for altitude, latitude, longitude, north, east, down in WMM2025_TEST_VALUES:
        b = field(_fixed(latitude, longitude, altitude)[None, :])[0] * shell.NANOTESLA_PER_GAUSS
        phi, lam = math.radians(latitude), math.radians(longitude)
        to_north = (-math.sin(phi) * math.cos(lam), -math.sin(phi) * math.sin(lam), math.cos(phi))
        to_east = (-math.sin(lam), math.cos(lam), 0.0)
        to_down = (-math.cos(phi) * math.cos(lam), -math.cos(phi) * math.sin(lam), -math.sin(phi))
        assert [b @ to_north, b @ to_east, b @ to_down] == pytest.approx([north, east, down], abs=0.01)


def test_the_coefficients_are_the_published_ones_and_linear_between_them():
    """IGRF-14 at a year of its table, between two, and after the last (its
    change per year); a year outside it is refused."""
    at_2020, at_2025 = shell.InternalField.igrf(2020.0), shell.InternalField.igrf(2025.0)
    assert (at_2020.g[1, 0], at_2020.g[1, 1], at_2020.h[1, 1]) == (-29403.41, -1451.37, 4653.35)
    assert (at_2025.g[1, 0], at_2025.h[1, 1]) == (-29350.0, 4545.5)
    assert shell.InternalField.igrf(2021.0).g[1, 0] == pytest.approx(-29403.41 + 53.41 / 5.0, abs=1e-9)
    assert shell.InternalField.igrf(2027.0).g[1, 0] == pytest.approx(-29350.0 + 2.0 * 12.6, abs=1e-9)
    for year in (1899.0, 2031.0):
        with pytest.raises(shell.MagneticFieldError, match="covers 1900 to 2030"):
            shell.InternalField.igrf(year)


def _dipole(moment_gauss: float) -> shell.InternalField:
    g = np.zeros((2, 2))
    g[1, 0] = -moment_gauss * shell.NANOTESLA_PER_GAUSS
    return shell.InternalField(g, np.zeros((2, 2)))


def test_l_of_a_dipole_is_the_line_s_equatorial_distance():
    """In a dipole field L = r / cos^2(magnetic latitude), exactly. Hilton's
    fit and the trace keep within 0.1 % of it, on both sides of the equator."""
    latitude = np.radians([0.0, 1.0, 10.0, -25.0, 45.0, -60.0, 65.0])
    r = np.array([1.1, 1.3, 2.0, 1.2, 1.1, 1.05, 1.1])
    points = np.column_stack([r * np.cos(latitude), np.zeros(len(r)), r * np.sin(latitude)])
    strength, l_shell = shell.magnetic_shell(_dipole(0.31), points, 0.31)
    assert l_shell == pytest.approx(r / np.cos(latitude) ** 2, rel=1e-3)
    assert strength == pytest.approx(0.31 / r ** 3 * np.sqrt(1.0 + 3.0 * np.sin(latitude) ** 2), rel=1e-12)


def test_l_of_the_real_field_does_not_depend_on_the_step():
    """Half the step changes L by less than 0.1 % below L = 7."""
    field = shell.InternalField.igrf(1970.0)
    points = np.array([_fixed(lat, lon, 500.0) for lat in (-55, -30, 0, 25, 50) for lon in range(-180, 180, 45)])
    _, coarse = shell.magnetic_shell(field, points, field.dipole_moment_gauss)
    _, fine = shell.magnetic_shell(field, points, field.dipole_moment_gauss, step=shell.STEP / 2.0)
    inside = fine < 7.0
    assert inside.sum() > 30
    assert coarse[inside] == pytest.approx(fine[inside], rel=1e-3)


def test_a_line_that_leaves_the_map_has_no_l():
    """Over the magnetic pole the line does not come back: L is infinite; no points give no values."""
    field = _dipole(0.31)
    strength, l_shell = shell.magnetic_shell(field, np.array([[0.05, 0.0, 1.1]]), 0.31)
    assert strength[0] == pytest.approx(0.31 / 1.1 ** 3 * 2.0, rel=0.01) and np.isinf(l_shell[0])
    assert [len(part) for part in shell.magnetic_shell(field, np.zeros((0, 3)), 0.31)] == [0, 0]


def test_the_field_is_weakest_over_the_south_atlantic():
    """At 500 km the field's minimum is over South America and the South
    Atlantic, and it moves west with the years."""
    longitudes = np.arange(-180.0, 180.0, 5.0)
    latitudes = np.arange(-60.0, 61.0, 5.0)
    points = np.array([_fixed(lat, lon, 500.0) for lat in latitudes for lon in longitudes])
    where = []
    for year in (1960.0, 2025.0):
        strength = np.linalg.norm(shell.InternalField.igrf(year)(points), axis=1)
        row, column = divmod(int(strength.argmin()), len(longitudes))
        where.append((latitudes[row], longitudes[column]))
    assert all(-35.0 <= latitude <= -15.0 and -70.0 <= longitude <= -30.0 for latitude, longitude in where)
    assert where[1][1] < where[0][1]


def test_decimal_year():
    """The year with its part gone, to the day."""
    assert shell.decimal_year("2024-07-02T12:00:00") == pytest.approx(2024.5, abs=1e-9)
    assert shell.decimal_year("2025-01-01") == 2025.0
