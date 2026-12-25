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
"""The Earth's magnetic field and McIlwain's magnetic coordinates (B, L)
of a point (idea I42-15): what a trapped-radiation map is read with.

**The field** (:class:`InternalField`) is the International Geomagnetic
Reference Field, 14th generation (IAGA, 2024; the coefficients are in
``data/radiation/igrf14coeffs.txt``), at a year between 1900 and 2030,
to degree 10: a sum of Schmidt semi-normalised spherical harmonics,

    V = a sum_n sum_m (a/r)^(n+1) (g cos m lon + h sin m lon) P_n^m(cos colat),  B = -grad V,

with a = 6371.2 km. The coefficients are linear between the file's years.

**L** (:func:`magnetic_shell`): the field line through the point is
followed (Runge-Kutta 4) towards the weaker field, over the line's
minimum, to its conjugate point, where the field is as strong as at the
point. On the way it gives the integral invariant of a particle that
mirrors at the point,

    I = integral sqrt(1 - B(s) / B_m) ds   (McIlwain 1961),

and Hilton's fit (1971, J. Geophys. Res. 76, 6952) gives L from it:

    L^3 B / M = 1 + 1.35047 X^(1/3) + 0.465380 X^(2/3) + 0.0475455 X,   X = I^3 B / M,

with the dipole moment M [gauss] in units of the Earth's radius cubed.
For a dipole field L is exact in the equator plane, and within 0.01 %
elsewhere. A line that goes beyond :data:`FAR_RE` has no L (infinite):
no belt map reaches there.

Numpy only: no Basilisk, no Qt.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from pathlib import Path

import numpy as np

COEFFICIENTS_PATH = Path(__file__).resolve().parents[1] / "data" / "radiation" / "igrf14coeffs.txt"
REFERENCE_RADIUS_KM = 6371.2  # [km] a, IGRF's reference sphere, and the unit of L
FIRST_YEAR, LAST_YEAR = 1900.0, 2030.0  # [year] what IGRF-14 covers (from 2025: its secular variation)
DEGREE = 10  # [-] IGRF has degrees 11 to 13 only from 2000; they add under 0.1 % at 400 km
NANOTESLA_PER_GAUSS = 1e5  # [nT/G]
FAR_RE = 16.0  # [Earth radii] a field line that goes beyond has no L here
STEP = 0.04  # [-] step along the line over the distance from the Earth's centre: L within 0.1 % (tests)
_MAX_STEPS = 2000  # [-] a line of L = 16 takes about 150
_PROBE_RE = 1e-3  # [Earth radii] how far along the line the direction of the weaker field is looked for
_HILTON = (1.35047, 0.465380, 0.0475455)  # [-] Hilton 1971


class MagneticFieldError(Exception):
    """The year is outside the coefficient file, or the file cannot be read."""


@functools.lru_cache(maxsize=2)
def _coefficient_table(path: str) -> tuple[np.ndarray, dict]:
    """``(years (k,), {("g" or "h", n, m): (k + 1,) [nT], the last the change per year})``."""
    years = None
    rows = {}
    for line in Path(path).read_text(encoding="ascii").splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == "g/h":
            years = np.array([float(word) for word in words[3:-1]])
        elif words[0] in ("g", "h"):
            rows[words[0], int(words[1]), int(words[2])] = np.array([float(word) for word in words[3:]])
    if years is None or not rows or any(len(row) != len(years) + 1 for row in rows.values()):
        raise MagneticFieldError(f"{Path(path).name} is not an IGRF coefficient table")
    return years, rows


class InternalField:
    """The field of the coefficients ``g``, ``h`` (degree + 1, degree + 1)
    [nT]. Points are Earth-fixed, in Earth radii (:data:`REFERENCE_RADIUS_KM`);
    the field is Earth-fixed too, in gauss."""

    def __init__(self, g: np.ndarray, h: np.ndarray, name: str = "") -> None:
        self.g, self.h, self.name = np.asarray(g, dtype=float), np.asarray(h, dtype=float), name
        self.degree = len(self.g) - 1

    @classmethod
    def igrf(cls, year: float, degree: int = DEGREE, path: Path | None = None) -> InternalField:
        """IGRF-14 at ``year`` (a decimal year)."""
        if not FIRST_YEAR <= year <= LAST_YEAR:
            raise MagneticFieldError(f"IGRF-14 covers {FIRST_YEAR:g} to {LAST_YEAR:g}, not {year:.1f}")
        years, rows = _coefficient_table(str(path or COEFFICIENTS_PATH))
        g, h = np.zeros((degree + 1, degree + 1)), np.zeros((degree + 1, degree + 1))
        for (kind, n, m), values in rows.items():
            if n > degree:
                continue
            value = (np.interp(year, years, values[:-1]) if year <= years[-1]
                     else values[-2] + values[-1] * (year - years[-1]))
            (g if kind == "g" else h)[n, m] = value
        return cls(g, h, f"IGRF-14 at {year:.1f}")

    @property
    def dipole_moment_gauss(self) -> float:
        """[G] M: the field of the degree-1 terms at the magnetic equator of the reference sphere."""
        return math.sqrt(self.g[1, 0] ** 2 + self.g[1, 1] ** 2 + self.h[1, 1] ** 2) / NANOTESLA_PER_GAUSS

    def __call__(self, points: np.ndarray) -> np.ndarray:
        """B (n, 3) [G] at ``points`` (n, 3) [Earth radii]."""
        x, y, z = np.asarray(points, dtype=float).T
        r = np.sqrt(x * x + y * y + z * z)
        cos_t = z / r  # colatitude
        sin_t = np.maximum(np.hypot(x, y) / r, 1e-9)  # kept off the axis, where longitude has no meaning
        cos_l, sin_l = x / (r * sin_t), y / (r * sin_t)
        cos_m, sin_m = [np.ones_like(r)], [np.zeros_like(r)]
        for _ in range(self.degree):
            cos_m.append(cos_m[-1] * cos_l - sin_m[-1] * sin_l)
            sin_m.append(sin_m[-1] * cos_l + cos_m[-2] * sin_l)
        b_r, b_t, b_l = np.zeros_like(r), np.zeros_like(r), np.zeros_like(r)
        legendre = {(0, 0): (np.ones_like(r), np.zeros_like(r))}  # P_n^m and its derivative by colatitude
        for n in range(1, self.degree + 1):
            power = r ** -(n + 2.0)
            for m in range(n + 1):
                p, dp = legendre[n, m] = _next_legendre(legendre, n, m, cos_t, sin_t)
                g, h = self.g[n, m], self.h[n, m]
                along = power * (g * cos_m[m] + h * sin_m[m])
                b_r += (n + 1) * along * p
                b_t -= along * dp
                if m:
                    b_l += power * m * (g * sin_m[m] - h * cos_m[m]) * p / sin_t
        horizontal = b_r * sin_t + b_t * cos_t
        return np.column_stack([horizontal * cos_l - b_l * sin_l, horizontal * sin_l + b_l * cos_l,
                                b_r * cos_t - b_t * sin_t]) / NANOTESLA_PER_GAUSS


def _next_legendre(known: dict, n: int, m: int, cos_t: np.ndarray, sin_t: np.ndarray) -> tuple:
    """Schmidt semi-normalised P_n^m and its derivative by colatitude, from the lower degrees in ``known``."""
    if m == n:
        p, dp = known[n - 1, n - 1]
        factor = 1.0 if n == 1 else math.sqrt(1.0 - 1.0 / (2.0 * n))
        return factor * sin_t * p, factor * (sin_t * dp + cos_t * p)
    root = math.sqrt(n * n - m * m)
    p, dp = known[n - 1, m]
    a = (2 * n - 1) / root
    result, derivative = a * cos_t * p, a * (cos_t * dp - sin_t * p)
    if n - 2 >= m:
        p, dp = known[n - 2, m]
        b = math.sqrt((n - 1) ** 2 - m * m) / root
        result, derivative = result - b * p, derivative - b * dp
    return result, derivative


def magnetic_shell(field: Callable[[np.ndarray], np.ndarray], points: np.ndarray, moment_gauss: float,
                   step: float = STEP) -> tuple[np.ndarray, np.ndarray]:
    """``(B [G], L [-])``, each (n,), at Earth-fixed ``points`` (n, 3)
    [Earth radii] in ``field``; L is infinite where the line goes beyond
    :data:`FAR_RE`. ``moment_gauss``: M of L's definition."""
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    strength = np.empty(len(points))
    invariant = np.zeros(len(points))
    if not len(points):
        return strength, invariant
    vector = field(points)
    strength = np.linalg.norm(vector, axis=1)
    ahead = np.linalg.norm(field(points + _PROBE_RE * vector / strength[:, None]), axis=1)
    sense = np.where(ahead > strength, -1.0, 1.0)  # towards the weaker field

    def direction(x: np.ndarray, active: np.ndarray) -> np.ndarray:
        b = field(x)
        return b * (sense[active] / np.linalg.norm(b, axis=1))[:, None]

    at = points.copy()
    depth = np.zeros(len(points))  # 1 - B / B_m at the last point of each line
    active = np.arange(len(points))
    for _ in range(_MAX_STEPS):
        if not len(active):
            break
        x = at[active]
        ds = step * np.linalg.norm(x, axis=1)
        half = 0.5 * ds[:, None]
        k1 = direction(x, active)
        k2 = direction(x + half * k1, active)
        k3 = direction(x + half * k2, active)
        k4 = direction(x + ds[:, None] * k3, active)
        x = x + ds[:, None] / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        before = depth[active]
        after = 1.0 - np.linalg.norm(field(x), axis=1) / strength[active]
        ended = after <= 0.0
        # The last step ends where B is back at B_m; the depth is taken as linear in each step.
        part = np.where(ended, before / np.where(ended, before - after, 1.0), 1.0) if ended.any() else 1.0
        after = np.maximum(after, 0.0)
        invariant[active] += ds * part * _mean_root(before, after)
        at[active], depth[active] = x, after
        far = np.linalg.norm(x, axis=1) > FAR_RE
        invariant[active[far]] = np.inf
        active = active[~(ended | far)]
    invariant[active] = np.inf  # not closed within the steps
    root = invariant * np.cbrt(strength / moment_gauss)  # X^(1/3)
    cubed = 1.0 + _HILTON[0] * root + _HILTON[1] * root ** 2 + _HILTON[2] * root ** 3
    return strength, np.cbrt(cubed * moment_gauss / strength)


def _mean_root(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The mean of sqrt(u) for u linear from ``a`` to ``b`` (both at least 0)."""
    ra, rb = np.sqrt(a), np.sqrt(b)
    total = ra + rb
    return np.divide(2.0 * (a + ra * rb + b), 3.0 * total, out=np.zeros_like(total), where=total > 0.0)


def decimal_year(epoch_utc: str) -> float:
    """The decimal year of an ISO 8601 UTC time, to the day."""
    from datetime import date

    day = date.fromisoformat(epoch_utc[:10])
    start = date(day.year, 1, 1)
    return day.year + (day - start).days / (date(day.year + 1, 1, 1) - start).days
