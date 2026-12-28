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

r"""Find an Earth orbit by what it has to do (GMAT review GM-01, decisions
OD-1 to OD-8; ``docs/models/orbit-design.md``): repeat its ground track,
keep its local time, keep its perigee and height profile (frozen), dwell
over one hemisphere (Molniya, Tundra) or stay over one longitude.

Two steps, both Basilisk-free:

1. **The mean orbit** (:func:`repeat_orbits`, :func:`sun_synchronous`,
   :func:`frozen`, :func:`dwell`, :func:`geostationary`), a
   :class:`Design`. The secular rates of the node, the perigee and the mean
   anomaly are those of the zonal terms J2 to J20, first order and averaged
   over one revolution by quadrature (Lagrange's planetary equations),
   with Brouwer's second-order J2 terms. A ground track repeats after ``R``
   revolutions in ``D`` nodal days when

   .. math:: \frac{\dot M + \dot\omega}{\omega_E - \dot\Omega} = \frac{R}{D}

   A frozen orbit has its perigee at 90 or 270 deg, with the eccentricity
   that makes the averaged :math:`\dot\omega` zero.

2. **The start state** (:func:`place`): the osculating orbit in J2000 for a
   run, at the ascending node. A mean element theory leaves about 50 m of
   semi-major axis, 4 km of track after ten days. So the state is flown
   for about a day in the zonal field, and its semi-major axis is corrected
   until the nodes have the spacing of the design.

Left out: the Sun, the Moon, drag, the tesseral terms. They move a real
orbit away from its design, which station keeping corrects.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC

import erfa
import numpy as np

from .. import constants
from ..schema.epochs import parse_epoch_utc
from ..schema.scenario import OrbitIC
from .orbit_design import SUN_MEAN_MOTION_DEG_PER_DAY

_MU = constants.EARTH_GM_M3_S2 / 1e9  # [km^3/s^2]
_RE = constants.EARTH_EQUATORIAL_RADIUS_M / 1e3  # [km]
_EARTH_RATE = constants.EARTH_ROTATION_RAD_S  # [rad/s]
_SUN_RATE = math.radians(SUN_MEAN_MOTION_DEG_PER_DAY) / 86400.0  # [rad/s]
#: J2 to J20 [-], unnormalised: GGM03S's, the gravity field a run around the Earth loads
#: (``tests/test_orbit_finder.py`` compares them with the file).
ZONALS = {2: 1.0826353865e-3, 3: -2.5325205372e-6, 4: -1.6199892318e-6, 5: -2.2773849743e-7, 6: 5.4068710090e-7,
          7: -3.5053362685e-7, 8: -2.0400035389e-7, 9: -1.2213645289e-7, 10: -2.4438449233e-7, 11: 2.4347636557e-7,
          12: -1.8218164961e-7, 13: -2.1683885442e-7, 14: 1.2207538131e-7, 15: -1.2202989733e-8, 16: 2.7062324733e-8,
          17: -1.1351368929e-7, 18: -3.7102850114e-8, 19: 2.0630809302e-8, 20: -1.3804480835e-7}
_DEGREE = max(ZONALS)
#: 1 - 5 cos^2 i = 0: J2 does not turn the perigee [deg].
CRITICAL_INCLINATION_DEG = math.degrees(math.acos(math.sqrt(0.2)))
MIN_ALTITUDE_KM = 160.0  # [km] an orbit lower than this does not stay up
MAX_REPEAT_DAYS = 60  # [-] longest cycle searched
MAX_ORBITS = 500  # [-] most orbits a search lists
_FROZEN_LIMIT = 0.05  # [-] a larger eccentricity is not near-circular
_NEAR_CIRCULAR_POINTS, _ECCENTRIC_POINTS = 64, 512  # [-] of the average over one revolution

REPEAT, SUN_SYNC, FROZEN, DWELL, GEOSTATIONARY = "repeat", "sun_synchronous", "frozen", "dwell", "geostationary"


class OrbitDesignError(ValueError):
    """No orbit does what was asked for; the message says why."""


@dataclass(frozen=True)
class Design:
    """A mean orbit about the Earth, on the equator of date."""

    kind: str
    semi_major_axis_km: float
    eccentricity: float
    inclination_deg: float
    arg_periapsis_deg: float
    node_rate_deg_day: float  # [deg/day] of the ascending node, eastward
    period_s: float  # [s] from one ascending node to the next
    revolutions: int = 0  # of one cycle; 0: the track is not made to repeat
    days: int = 0  # nodal days of one cycle
    sun_synchronous: bool = False
    frozen: bool = False

    @property
    def altitude_km(self) -> float:
        """[km] the mean semi-major axis less the equatorial radius."""
        return self.semi_major_axis_km - _RE

    @property
    def perigee_altitude_km(self) -> float:
        return self.semi_major_axis_km * (1.0 - self.eccentricity) - _RE

    @property
    def apogee_altitude_km(self) -> float:
        return self.semi_major_axis_km * (1.0 + self.eccentricity) - _RE

    @property
    def track_spacing_km(self) -> float:
        """[km] on the equator between two neighbouring ascending tracks of a full cycle; 0 without a cycle."""
        return 2.0 * math.pi * _RE / self.revolutions if self.revolutions else 0.0

    @property
    def revolutions_per_day(self) -> float:
        """[1/day] ascending nodes per solar day."""
        return 86400.0 / self.period_s


# -- the mean orbit -------------------------------------------------------------------------------


def _averaged(a: float, e: float, i: float, argp: float) -> float:
    """[km^2/s^2] the zonal disturbing function averaged over the mean anomaly."""
    points = _NEAR_CIRCULAR_POINTS if e < 0.05 else _ECCENTRIC_POINTS
    f = np.arange(points) * (2.0 * math.pi / points)
    eta = math.sqrt(1.0 - e * e)
    r = a * eta * eta / (1.0 + e * np.cos(f))
    s = math.sin(i) * np.sin(argp + f)  # [-] sine of the latitude
    ratio, scale = _RE / r, (_RE / r) ** 2
    before, now, total = s, 0.5 * (3.0 * s * s - 1.0), 0.0
    for n, j_n in ZONALS.items():
        total = total + j_n * scale * now
        before, now = now, ((2 * n + 1) * s * now - n * before) / (n + 1)
        scale = scale * ratio
    return float(np.mean(-_MU / r * total * (r / a) ** 2 / eta))  # dM = (r/a)^2 / eta df


def secular_rates(a: float, e: float, i: float, argp: float) -> tuple[float, float, float]:
    """[rad/s] the mean rates of the mean anomaly, the argument of perigee
    and the ascending node of the mean orbit ``a`` [km], ``e``, ``i``,
    ``argp`` [rad]."""
    e = max(e, 1e-5)  # the perigee's rate has e in its denominator; its sum with the anomaly's does not
    n = math.sqrt(_MU / a ** 3)  # [rad/s]
    eta, c, s = math.sqrt(1.0 - e * e), math.cos(i), math.sin(i)
    step_e, step_i, step_a = min(1e-4, e / 2.0), 1e-4, a * 1e-4
    by_e = (_averaged(a, e + step_e, i, argp) - _averaged(a, e - step_e, i, argp)) / (2.0 * step_e)
    by_i = (_averaged(a, e, i + step_i, argp) - _averaged(a, e, i - step_i, argp)) / (2.0 * step_i)
    by_a = (_averaged(a + step_a, e, i, argp) - _averaged(a - step_a, e, i, argp)) / (2.0 * step_a)
    node = by_i / (n * a * a * eta * s)
    perigee = eta / (n * a * a * e) * by_e - c * node
    anomaly = n - eta * eta / (n * a * a * e) * by_e - 2.0 / (n * a) * by_a
    # Second order in J2 (Brouwer 1959, in the form of Hoots and Roehrich 1980).
    k = (ZONALS[2] / 2.0 * (_RE / a) ** 2) ** 2 * n
    anomaly += 3.0 * k * (13.0 - 78.0 * c ** 2 + 137.0 * c ** 4) / (16.0 * eta ** 7)
    perigee += 3.0 * k * (7.0 - 114.0 * c ** 2 + 395.0 * c ** 4) / (16.0 * eta ** 8)
    node += 3.0 * k * (4.0 * c - 19.0 * c ** 3) / (2.0 * eta ** 8)
    return anomaly, perigee, node


def _root(value: Callable[[float], float], x: float, step: float, tolerance: float, what: str) -> float:
    """``value``'s root near ``x``, by the secant method."""
    before, at_before = x, value(x)
    x += step
    for _ in range(40):
        at = value(x)
        if at == at_before:
            break
        before, at_before, x = x, at, x - at * (x - before) / (at - at_before)
        if not math.isfinite(x):
            break
        if abs(x - before) < tolerance:
            return x
    raise OrbitDesignError(f"no {what} found")


def _sun_synchronous_inclination(a: float, e: float, argp: float) -> float:
    """[rad] where the node follows the mean Sun."""
    cosine = -_SUN_RATE / (1.5 * math.sqrt(_MU / a ** 3) * ZONALS[2] * (_RE / (a * (1.0 - e * e))) ** 2)
    if cosine < -0.999:
        raise OrbitDesignError(f"no Sun-synchronous orbit is this high ({a - _RE:,.0f} km)")
    return _root(lambda i: (secular_rates(a, e, i, argp)[2] - _SUN_RATE) / _SUN_RATE, math.acos(cosine), 1e-4, 1e-9,
                 "Sun-synchronous inclination")


def frozen_eccentricity(a: float, i: float) -> tuple[float, float]:
    """``(eccentricity, argument of perigee [rad])`` at which the zonal
    terms hold the perigee: at 90 deg over most inclinations, else at 270."""
    def turn(e: float) -> float:
        """[rad/s] e times the perigee's rate at 90 deg; below 0, the orbit of -e has its perigee at 270 deg."""
        size = max(abs(e), 1e-6)
        return size * secular_rates(a, size, i, math.copysign(math.pi / 2.0, e))[1] * math.copysign(1.0, e)

    # The even zonals give a rate per e, the odd ones a rate over e: nearly a line in e, so two points find its zero.
    at, step = 1e-3, 2e-3
    slope = (turn(at) - turn(at - step)) / step
    e = at - turn(at) / slope if slope else math.inf
    if abs(e) < _FROZEN_LIMIT:
        try:
            e = _root(turn, e, 1e-5, 1e-10, "frozen eccentricity")
        except (OrbitDesignError, ValueError):
            e = math.inf
    if not abs(e) < _FROZEN_LIMIT:
        raise OrbitDesignError(f"no near-circular frozen orbit at {math.degrees(i):.2f} deg: too close to the critical "
                               f"inclination ({CRITICAL_INCLINATION_DEG:.2f} or "
                               f"{180.0 - CRITICAL_INCLINATION_DEG:.2f} deg)")
    return abs(e), math.pi / 2.0 if e >= 0.0 else 3.0 * math.pi / 2.0


def _design(kind: str, a: float, e: float, i: float, argp: float, **extra) -> Design:
    anomaly, perigee, node = secular_rates(a, e, i, argp)
    return Design(kind, a, e, math.degrees(i), math.degrees(argp), math.degrees(node) * 86400.0,
                  2.0 * math.pi / (anomaly + perigee), **extra)


def _shape(a: float, inclination_deg: float | None, hold: bool) -> tuple[float, float, float]:
    """``(e, i, argp)`` [rad] of an orbit of semi-major axis ``a``: Sun-synchronous when no inclination is given,
    frozen with ``hold``, else circular."""
    e, argp = 0.0, 0.0
    i = _sun_synchronous_inclination(a, e, argp) if inclination_deg is None else math.radians(inclination_deg)
    if hold:
        for _ in range(3 if inclination_deg is None else 1):  # e moves the inclination by less than 1e-5 deg
            e, argp = frozen_eccentricity(a, i)
            if inclination_deg is None:
                i = _sun_synchronous_inclination(a, e, argp)
    return e, i, argp


def _check_altitude(altitude_km: float) -> None:
    if not altitude_km >= MIN_ALTITUDE_KM:
        raise OrbitDesignError(f"the altitude must be at least {MIN_ALTITUDE_KM:g} km")


def _check_inclination(inclination_deg: float | None) -> None:
    if inclination_deg is not None and not 1.0 <= inclination_deg <= 179.0:
        raise OrbitDesignError("the inclination must be from 1 to 179 deg")


def sun_synchronous(altitude_km: float, hold: bool = False) -> Design:
    """The Sun-synchronous orbit at the mean ``altitude_km``, frozen with ``hold``, else circular."""
    _check_altitude(altitude_km)
    a = _RE + altitude_km
    return _design(SUN_SYNC, a, *_shape(a, None, hold), sun_synchronous=True, frozen=hold)


def frozen(altitude_km: float, inclination_deg: float) -> Design:
    """The frozen orbit at the mean ``altitude_km`` and ``inclination_deg``."""
    _check_altitude(altitude_km)
    _check_inclination(inclination_deg)
    a = _RE + altitude_km
    return _design(FROZEN, a, *_shape(a, inclination_deg, True), frozen=True)


def _repeat_axis(revolutions: int, days: int, shape: Callable[[float], tuple[float, float, float]]) -> float:
    """[km] the semi-major axis whose track repeats after ``revolutions`` in ``days`` nodal days."""
    def miss(a: float) -> float:
        anomaly, perigee, node = secular_rates(a, *shape(a))
        return (anomaly + perigee) / (_EARTH_RATE - node) * days / revolutions - 1.0

    start = (_MU / (_EARTH_RATE * revolutions / days) ** 2) ** (1.0 / 3.0)
    return _root(miss, start, -1.0, 1e-6, "semi-major axis")


def repeat_orbit(revolutions: int, days: int, inclination_deg: float | None = None, hold: bool = False) -> Design:
    """The orbit whose ground track repeats after ``revolutions`` in
    ``days`` nodal days: Sun-synchronous without an ``inclination_deg``,
    frozen with ``hold``, else circular."""
    if revolutions < 1 or not 1 <= days <= MAX_REPEAT_DAYS:
        raise OrbitDesignError(f"a cycle has at least 1 revolution, in 1 to {MAX_REPEAT_DAYS} days")
    if math.gcd(revolutions, days) != 1:
        raise OrbitDesignError(f"{revolutions} revolutions in {days} days repeat sooner: divide both by "
                               f"{math.gcd(revolutions, days)}")
    _check_inclination(inclination_deg)
    a = _repeat_axis(revolutions, days, lambda a: _shape(a, inclination_deg, False))
    _check_altitude(a - _RE)
    if hold:
        e, i, argp = _shape(a, inclination_deg, True)
        a = _repeat_axis(revolutions, days, lambda _a: (e, i, argp))  # their change with metres of a is below 1e-7
    return _design(REPEAT, a, *_shape(a, inclination_deg, hold), revolutions=revolutions, days=days,
                   sun_synchronous=inclination_deg is None, frozen=hold)


def repeat_orbits(min_days: int, max_days: int, min_altitude_km: float, max_altitude_km: float,
                  inclination_deg: float | None = None, hold: bool = False) -> list[Design]:
    """Every orbit between the two mean altitudes whose ground track
    repeats after ``min_days`` to ``max_days`` nodal days (and no sooner),
    the shortest cycle first. ``inclination_deg`` and ``hold`` as in
    :func:`repeat_orbit`."""
    if not 1 <= min_days <= max_days <= MAX_REPEAT_DAYS:
        raise OrbitDesignError(f"the cycle must be from 1 to {MAX_REPEAT_DAYS} days, the longest not below the shortest")
    _check_altitude(min_altitude_km)
    if not max_altitude_km >= min_altitude_km:
        raise OrbitDesignError("the highest altitude is below the lowest")
    _check_inclination(inclination_deg)

    def per_day(altitude_km: float) -> float:
        a = _RE + altitude_km
        anomaly, perigee, node = secular_rates(a, *_shape(a, inclination_deg, False))
        return (anomaly + perigee) / (_EARTH_RATE - node)

    most, least = per_day(min_altitude_km), per_day(max_altitude_km)  # [-] revolutions per nodal day
    pairs = [(revolutions, days) for days in range(min_days, max_days + 1)
             for revolutions in range(math.ceil(least * days - 1e-9), math.floor(most * days + 1e-9) + 1)
             if math.gcd(revolutions, days) == 1]
    if len(pairs) > MAX_ORBITS:
        raise OrbitDesignError(f"{len(pairs):,} orbits fit, more than the {MAX_ORBITS} a search lists: narrow the "
                               "altitudes or the cycle")
    return [repeat_orbit(revolutions, days, inclination_deg, hold) for revolutions, days in pairs]


def dwell(revolutions: int, perigee_altitude_km: float, south: bool = False) -> Design:
    """The orbit of ``revolutions`` per nodal day at the critical
    inclination that dwells over the northern (``south``: the southern)
    hemisphere: 2 is a Molniya orbit, 1 a Tundra orbit."""
    if revolutions not in (1, 2, 3):
        raise OrbitDesignError("a dwell orbit has 1 (Tundra), 2 (Molniya) or 3 revolutions a day")
    _check_altitude(perigee_altitude_km)
    i, argp = math.radians(CRITICAL_INCLINATION_DEG), math.radians(90.0 if south else 270.0)
    highest = (_MU / (_EARTH_RATE * revolutions) ** 2) ** (1.0 / 3.0) - _RE
    if perigee_altitude_km >= highest:
        raise OrbitDesignError(f"the perigee must be below {highest:,.0f} km with {revolutions} revolution(s) a day")
    a = _repeat_axis(revolutions, 1, lambda a: (max(1.0 - (_RE + perigee_altitude_km) / a, 0.0), i, argp))
    return _design(DWELL, a, 1.0 - (_RE + perigee_altitude_km) / a, i, argp, revolutions=revolutions, days=1)


def geostationary() -> Design:
    """The circular orbit in the equator that turns with the Earth."""
    def miss(r: float) -> float:
        return _radial_pull(r) / r / _EARTH_RATE ** 2 - 1.0

    r = _root(miss, 42164.0, 1.0, 1e-7, "geostationary radius")
    return Design(GEOSTATIONARY, r, 0.0, 0.0, 0.0, 0.0, 2.0 * math.pi / _EARTH_RATE, revolutions=1, days=1)


#: What the numbers leave out, shown with them (docs/models).
LIMITS = "The Sun, the Moon and drag move a real orbit away from its design: orbit control holds it."
#: The table of the page and of ``orbit-design``; the first two and the last column are of a repeating track.
HEADERS = ("Revolutions", "Days", "Mean altitude [km]", "Perigee altitude [km]", "Apogee altitude [km]",
           "Inclination [deg]", "Eccentricity", "Arg. of perigee [deg]", "Period [min]", "Track spacing [km]")
CYCLE_COLUMNS = (0, 1, 9)
SHAPE_COLUMNS = (3, 4, 6, 7)  # say nothing of a circular orbit


def table_row(design: Design) -> tuple[str, ...]:
    """``design`` under :data:`HEADERS`."""
    cycle = design.revolutions > 0
    return (str(design.revolutions) if cycle else "-", str(design.days) if cycle else "-",
            f"{design.altitude_km:.2f}", f"{design.perigee_altitude_km:.2f}", f"{design.apogee_altitude_km:.2f}",
            f"{design.inclination_deg:.4f}", f"{design.eccentricity:.6f}",
            f"{design.arg_periapsis_deg:.0f}" if design.eccentricity > 0.0 else "-", f"{design.period_s / 60.0:.3f}",
            f"{design.track_spacing_km:.1f}" if cycle else "-")


# -- the start of a run ---------------------------------------------------------------------------


def _acceleration(r: tuple[float, float, float]) -> tuple[float, float, float]:
    """[km/s^2] of the Earth's zonal field, on the equator of date."""
    x, y, z = r
    r2 = x * x + y * y + z * z
    radius = math.sqrt(r2)
    s, ratio = z / radius, _RE / radius
    before, now, slope_before, slope = 1.0, s, 0.0, 1.0  # P_0, P_1 and their derivatives
    along, pole, scale = 0.0, 0.0, ratio
    for n in range(2, _DEGREE + 1):
        before, now = now, ((2 * n - 1) * s * now - (n - 1) * before) / n
        slope_before, slope = slope, slope_before + (2 * n - 1) * before
        scale *= ratio
        along += ZONALS[n] * scale * ((n + 1) * now + s * slope)
        pole += ZONALS[n] * scale * slope
    g = _MU / r2
    radial = g * (along - 1.0) / radius
    return x * radial, y * radial, z * radial - g * pole


def _radial_pull(radius_km: float) -> float:
    """[km/s^2] towards the Earth's centre in the equator."""
    return -_acceleration((radius_km, 0.0, 0.0))[0]


_STEPS_PER_RADIAN = 32.0  # [-] of the fourth-order Runge-Kutta: 1e-9 of a period per revolution


def _step(state: tuple, h: float) -> tuple:
    def rate(s):
        return s[3:] + _acceleration(s[:3])

    def moved(k, by):
        return tuple(a + by * b for a, b in zip(state, k))

    k1 = rate(state)
    k2 = rate(moved(k1, h / 2.0))
    k3 = rate(moved(k2, h / 2.0))
    k4 = rate(moved(k3, h))
    return tuple(a + h / 6.0 * (p + 2.0 * q + 2.0 * u + v) for a, p, q, u, v in zip(state, k1, k2, k3, k4))


def node_crossings(state: tuple, count: int) -> list[tuple[float, float]]:
    """``(time [s], right ascension [rad])`` of the next ``count``
    ascending nodes of ``state`` (km, km/s, on the equator of date) in the
    Earth's zonal field."""
    found: list[tuple[float, float]] = []
    t = 0.0
    limit = 20.0 * 2.0 * math.pi * _STEPS_PER_RADIAN * count
    steps = 0
    while len(found) < count:
        radius = math.sqrt(sum(x * x for x in state[:3]))
        h = math.sqrt(radius ** 3 / _MU) / _STEPS_PER_RADIAN
        after = _step(state, h)
        if state[2] < 0.0 <= after[2]:
            part = h * state[2] / (state[2] - after[2])  # [s] then Newton on z, from the step's own start
            for _ in range(4):
                at = _step(state, part)
                part -= at[2] / at[5]
            at = _step(state, part)
            found.append((t + part, math.atan2(at[1], at[0])))
        state, t, steps = after, t + h, steps + 1
        if steps > limit:
            raise OrbitDesignError("the orbit does not come back to its node")
    return found


def _state(a: float, e: float, i: float, raan: float, argp: float, true_anomaly: float) -> tuple:
    """(km, km/s) of classical elements [km, rad]."""
    p = a * (1.0 - e * e)
    r, h = p / (1.0 + e * math.cos(true_anomaly)), math.sqrt(_MU / p)
    u = argp + true_anomaly
    co, so, ci, si, cu, su = math.cos(raan), math.sin(raan), math.cos(i), math.sin(i), math.cos(u), math.sin(u)
    toward = (co * cu - so * su * ci, so * cu + co * su * ci, su * si)
    across = (-co * su - so * cu * ci, -so * su + co * cu * ci, cu * si)
    v_r, v_t = h * e * math.sin(true_anomaly), h * (1.0 + e * math.cos(true_anomaly))
    return tuple(r * x for x in toward) + tuple(v_r * x + v_t * y for x, y in zip(toward, across))


def _short_period(design: Design, raan: float) -> tuple:
    """The osculating state at the ascending node of the mean orbit
    ``design``: its J2 short-period terms from ``engine.mean_elements``
    when Basilisk is there, else none (:func:`place` corrects the size)."""
    e, i, argp = design.eccentricity, math.radians(design.inclination_deg), math.radians(design.arg_periapsis_deg)
    anomaly = -argp
    a = design.semi_major_axis_km
    try:
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import orbitalMotion

        from .mean_elements import osculating_from_mean
    except ImportError:
        return _state(a, e, i, raan, argp, anomaly)
    mean = orbitalMotion.ClassicElements()
    mean.a, mean.e, mean.i, mean.Omega, mean.omega, mean.f = a * 1e3, e, i, raan, argp, anomaly
    found = osculating_from_mean(_RE * 1e3, ZONALS[2], mean)
    return _state(found.a / 1e3, found.e, found.i, found.Omega, found.omega, found.f)


def _sized(design: Design, state: tuple) -> tuple:
    """``state`` with its speed corrected until the time between its nodes,
    in the zonal field and over about a day, is the design's."""
    count = max(1, round(design.revolutions_per_day))

    def miss(scale: float) -> float:
        nodes = node_crossings(state[:3] + tuple(v * (1.0 + scale) for v in state[3:]), count + 1)
        (t0, _), (t1, _) = nodes[0], nodes[-1]
        return (t1 - t0) / count / design.period_s - 1.0

    scale = _root(miss, 0.0, 1e-5, 1e-10, "start state")
    return state[:3] + tuple(v * (1.0 + scale) for v in state[3:])


@dataclass(frozen=True)
class Placement:
    """Where a design starts at the scenario's epoch: its ascending node,
    by the local mean solar time ``ltan_hour`` [h] or by the east longitude
    ``longitude_deg`` [deg]; of a dwell orbit the longitude of its (first)
    apogee, of a geostationary one the longitude it stays over."""

    ltan_hour: float | None = None
    longitude_deg: float | None = None


def _epoch_parts(epoch_utc: str) -> tuple[float, float]:
    """The two-part Julian date (UTC)."""
    epoch = parse_epoch_utc(epoch_utc)
    if epoch.tzinfo is not None:
        epoch = epoch.astimezone(UTC).replace(tzinfo=None)
    day = erfa.cal2jd(epoch.year, epoch.month, epoch.day)
    seconds = epoch.hour * 3600.0 + epoch.minute * 60.0 + epoch.second + epoch.microsecond * 1e-6
    return float(sum(day)), seconds / 86400.0


def node_right_ascension_rad(design: Design, epoch_utc: str, placement: Placement) -> float:
    """[rad] the ascending node of ``design`` on the equator of date."""
    midnight, day = _epoch_parts(epoch_utc)
    sidereal = float(erfa.gmst06(midnight, day, midnight, day))  # [rad] UT1 and TT taken as UTC: below 0.01 deg
    if placement.ltan_hour is not None:  # the mean Sun is at 15 deg/h (12 h - UT) from Greenwich
        return sidereal + math.radians(15.0 * (placement.ltan_hour - 24.0 * day))
    if placement.longitude_deg is None:
        raise OrbitDesignError("give the local time of the ascending node, or a longitude")
    node = sidereal + math.radians(placement.longitude_deg)
    if design.kind == DWELL:  # the longitude of the first apogee, 90 deg of right ascension from the node
        node += math.radians(-90.0 if design.arg_periapsis_deg > 180.0 else 90.0)
        node += (_EARTH_RATE - math.radians(design.node_rate_deg_day) / 86400.0) * _node_to_apogee_s(design)
    return node


def _mean_anomaly_at_node(design: Design) -> float:
    """[rad] at the ascending node."""
    e, f = design.eccentricity, -math.radians(design.arg_periapsis_deg)
    eccentric = 2.0 * math.atan2(math.sqrt(1.0 - e) * math.sin(f / 2.0), math.sqrt(1.0 + e) * math.cos(f / 2.0))
    return eccentric - e * math.sin(eccentric)


def _node_to_apogee_s(design: Design) -> float:
    """[s] from the ascending node to the next apogee."""
    return ((math.pi - _mean_anomaly_at_node(design)) % (2.0 * math.pi)) / (2.0 * math.pi) * design.period_s


def ground_track(design: Design, epoch_utc: str, placement: Placement, duration_s: float,
                 step_s: float = 60.0) -> np.ndarray:
    """(n, 2) latitude and longitude [deg] of the mean orbit over
    ``duration_s`` from ``epoch_utc``: for a map, some km from the run's."""
    midnight, day = _epoch_parts(epoch_utc)
    start = node_right_ascension_rad(design, epoch_utc, placement) - float(erfa.gmst06(midnight, day, midnight, day))
    t = np.arange(0.0, duration_s + step_s / 2.0, step_s)
    if design.kind == GEOSTATIONARY:
        return np.tile([0.0, (math.degrees(start) + 180.0) % 360.0 - 180.0], (len(t), 1))
    e, i, argp = design.eccentricity, math.radians(design.inclination_deg), math.radians(design.arg_periapsis_deg)
    mean = 2.0 * math.pi * t / design.period_s + _mean_anomaly_at_node(design)
    eccentric = mean + e * np.sin(mean)
    for _ in range(12):  # Newton, to 1e-9 rad below e = 0.8
        eccentric = eccentric - (eccentric - e * np.sin(eccentric) - mean) / (1.0 - e * np.cos(eccentric))
    u = argp + 2.0 * np.arctan2(math.sqrt(1.0 + e) * np.sin(eccentric / 2.0),
                                math.sqrt(1.0 - e) * np.cos(eccentric / 2.0))
    turn = _EARTH_RATE - math.radians(design.node_rate_deg_day) / 86400.0  # [rad/s] of the Earth under the orbit
    longitude = np.degrees(start - turn * t + np.arctan2(math.cos(i) * np.sin(u), np.cos(u)))
    return np.column_stack([np.degrees(np.arcsin(math.sin(i) * np.sin(u))), (longitude + 180.0) % 360.0 - 180.0])


def start_state(design: Design, epoch_utc: str, placement: Placement) -> tuple[np.ndarray, np.ndarray]:
    """``(position [km], velocity [km/s])`` in J2000 at ``epoch_utc``."""
    node = node_right_ascension_rad(design, epoch_utc, placement)
    if design.kind == GEOSTATIONARY:
        r = design.semi_major_axis_km
        state = (r * math.cos(node), r * math.sin(node), 0.0, -_EARTH_RATE * r * math.sin(node),
                 _EARTH_RATE * r * math.cos(node), 0.0)
    else:
        state = _sized(design, _short_period(design, node))
    to_j2000 = erfa.pmat06(*_epoch_parts(epoch_utc)).T  # the mean equator of date
    return to_j2000 @ np.array(state[:3]), to_j2000 @ np.array(state[3:])


def place(design: Design, epoch_utc: str, placement: Placement) -> OrbitIC:
    """The orbit's initial condition for a scenario: osculating classical
    elements in J2000 at ``epoch_utc``, the spacecraft at its ascending
    node (a geostationary one over its longitude)."""
    r, v = start_state(design, epoch_utc, placement)
    a, e, i, raan, argp, true_anomaly = _classical(r, v)
    return OrbitIC(type="classical_elements", semi_major_axis_km=round(a, 6), eccentricity=round(e, 9),
                   inclination_deg=round(i, 6), raan_deg=round(raan, 6) % 360.0, arg_periapsis_deg=round(argp, 6) % 360.0,
                   anomaly_type="true", true_anomaly_deg=round(true_anomaly, 6) % 360.0)


def _classical(r: np.ndarray, v: np.ndarray) -> tuple[float, float, float, float, float, float]:
    """``(a [km], e, i, RAAN, argument of perigee, true anomaly [deg])``."""
    radius, h = float(np.linalg.norm(r)), np.cross(r, v)
    a = 1.0 / (2.0 / radius - float(v @ v) / _MU)
    e_vector = np.cross(v, h) / _MU - r / radius
    e = float(np.linalg.norm(e_vector))
    raan = math.atan2(h[0], -h[1])
    node = np.array([math.cos(raan), math.sin(raan), 0.0])
    beside = np.cross(h / np.linalg.norm(h), node)
    argp = math.atan2(float(e_vector @ beside), float(e_vector @ node)) if e > 1e-9 else 0.0
    latitude = math.atan2(float(r @ beside), float(r @ node))
    return (a, e, math.degrees(math.acos(max(-1.0, min(1.0, float(h[2] / np.linalg.norm(h)))))),
            math.degrees(raan) % 360.0, math.degrees(argp) % 360.0, math.degrees(latitude - argp) % 360.0)
