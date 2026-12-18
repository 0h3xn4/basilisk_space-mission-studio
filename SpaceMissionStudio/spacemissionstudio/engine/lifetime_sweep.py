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

"""Orbital lifetime against altitude: the End of Life estimate
(:func:`engine.lifetime.end_of_life`) repeated with one spacecraft moved to
each of several altitudes.

The spacecraft's semi-major axis becomes the equatorial radius plus the
altitude; the eccentricity and the other elements stay. With
``sun_synchronous`` the inclination is set again at each altitude so the
orbit stays Sun-synchronous (the default when it is Sun-synchronous now,
as in the propellant budget's altitude trade). Each altitude starts from
the scenario's start, with no deorbit burn: the natural lifetime, as
``examples/altitude_lifetime_sweep.py`` computes it.

An altitude whose estimate fails (no Sun-synchronous inclination there,
or under the re-entry altitude) keeps its error and the sweep goes on.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from .. import constants

EARTH_RADIUS_KM = constants.EARTH_EQUATORIAL_RADIUS_M / 1e3  # [km] altitude = semi-major axis - this
MAX_ALTITUDES = 50  # a sweep of more is refused: about 6 s each
SSO_TOLERANCE_DEG = 0.05  # [deg] an orbit this close to the Sun-synchronous inclination is one


class SweepError(Exception):
    """A sweep this module cannot run (no such spacecraft, no altitudes, ...)."""


@dataclass(frozen=True)
class SweepPoint:
    """One altitude of a sweep: the orbit flown and its estimate, or the
    reason there is none."""

    altitude_km: float  # [km] semi-major axis less the equatorial radius
    inclination_deg: float  # [deg] the inclination flown at that altitude
    end_of_life: object | None = None  # engine.lifetime.EndOfLife; None when ``error``
    error: str | None = None

    @property
    def lifetime(self):
        """The estimate's ``LifetimeResult``, None when it failed."""
        return self.end_of_life.lifetime if self.end_of_life is not None else None


@dataclass
class AltitudeSweep:
    """The lifetime at each altitude, lowest first."""

    spacecraft: str
    points: list = field(default_factory=list)  # SweepPoint
    sun_synchronous: bool = False
    # "max_years" [year], "forecast_percentile", "drag_coeff" (None: the spacecraft's own), as asked.
    options: dict = field(default_factory=dict)


def parse_altitudes(text: str) -> list[float]:
    """The altitudes [km] in ``text``, separated by commas or semicolons
    ("400, 450, 500"); [] for an empty text. :class:`SweepError` for a
    word that is not a positive number."""
    altitudes = []
    for word in text.replace(";", ",").split(","):
        word = word.strip()
        if not word:
            continue
        try:
            value = float(word)
        except ValueError:
            raise SweepError(f"{word!r} is not a number of km") from None
        if not (math.isfinite(value) and value > 0.0):
            raise SweepError(f"an altitude must be a positive number of km, got {word}")
        altitudes.append(value)
    return altitudes


def _spacecraft(scenario, name: str):
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == name), None)
    if spacecraft is None:
        raise SweepError(f"no spacecraft named {name!r}")
    if spacecraft.orbit.type != "classical_elements":
        raise SweepError(f"{name}: an altitude sweep needs the orbit as classical elements, "
                         f"not {spacecraft.orbit.type!r}")
    return spacecraft


def own_altitude_km(scenario, name: str) -> float:
    """The spacecraft's altitude now [km] (semi-major axis less the equatorial radius)."""
    return _spacecraft(scenario, name).orbit.semi_major_axis_km - EARTH_RADIUS_KM


def is_sun_synchronous(orbit) -> bool:
    """Whether ``orbit`` (classical elements) flies at its altitude's
    Sun-synchronous inclination, within :data:`SSO_TOLERANCE_DEG`."""
    from .orbit_design import sun_synchronous_inclination_deg

    try:
        wanted = sun_synchronous_inclination_deg(orbit.semi_major_axis_km, orbit.eccentricity)
    except ValueError:  # none at that altitude
        return False
    return abs(orbit.inclination_deg - wanted) < SSO_TOLERANCE_DEG


def default_altitudes_km(scenario, name: str) -> list[float]:
    """Five altitudes around the spacecraft's own, as the propellant
    budget's altitude trade takes them (``propellant_budget.altitude_step_km``
    apart, from ``altitude_floor_km`` up)."""
    from .propellant_budget import default_altitudes_km as around

    return around(own_altitude_km(scenario, name), scenario)


def at_altitude(scenario, name: str, altitude_km: float, sun_synchronous: bool):
    """(a copy of ``scenario`` with the spacecraft at ``altitude_km`` [km],
    the inclination flown [deg]). ``ValueError`` when there is no
    Sun-synchronous inclination at that altitude."""
    from .orbit_design import sun_synchronous_inclination_deg

    moved = copy.deepcopy(scenario)
    orbit = _spacecraft(moved, name).orbit
    orbit.semi_major_axis_km = EARTH_RADIUS_KM + altitude_km  # [km]
    if sun_synchronous:
        orbit.inclination_deg = sun_synchronous_inclination_deg(orbit.semi_major_axis_km, orbit.eccentricity)
    return moved, orbit.inclination_deg


def altitude_sweep(scenario, name: str, altitudes_km=None, sun_synchronous: bool | None = None,
                   max_years: float | None = None, forecast_percentile: float | None = None,
                   drag_coeff: float | None = None, progress: Callable[[float, str], None] | None = None,
                   should_cancel: Callable[[], bool] | None = None) -> AltitudeSweep:
    """The natural lifetime of spacecraft ``name`` at each of
    ``altitudes_km`` [km] (default: :func:`default_altitudes_km`), lowest
    first. ``sun_synchronous`` None keeps the orbit Sun-synchronous when
    it is now. ``max_years``, ``forecast_percentile`` and ``drag_coeff``
    go to :func:`engine.lifetime.end_of_life` as they are. ``progress(fraction,
    text)`` after each altitude; ``should_cancel()`` true stops the sweep
    with :class:`SweepError` ("cancelled")."""
    from . import lifetime  # imports Basilisk

    spacecraft = _spacecraft(scenario, name)
    altitudes = sorted(set(float(a) for a in (altitudes_km or default_altitudes_km(scenario, name))))
    if not altitudes:
        raise SweepError("give at least one altitude")
    if len(altitudes) > MAX_ALTITUDES:
        raise SweepError(f"at most {MAX_ALTITUDES} altitudes in one sweep, got {len(altitudes)}")
    if sun_synchronous is None:
        sun_synchronous = is_sun_synchronous(spacecraft.orbit)
    sweep = AltitudeSweep(name, sun_synchronous=sun_synchronous,
                          options={"max_years": max_years, "forecast_percentile": forecast_percentile,
                                   "drag_coeff": drag_coeff})

    def cancelled() -> bool:
        return should_cancel is not None and should_cancel()

    for done, altitude_km in enumerate(altitudes):
        if cancelled():
            raise SweepError("cancelled")
        if progress is not None:
            progress(done / len(altitudes), f"{done + 1} of {len(altitudes)}: {altitude_km:g} km")
        try:
            moved, inclination_deg = at_altitude(scenario, name, altitude_km, sun_synchronous)
        except ValueError as exc:
            sweep.points.append(SweepPoint(altitude_km, spacecraft.orbit.inclination_deg, error=str(exc)))
            continue
        try:
            estimate = lifetime.end_of_life(moved, name, max_years=max_years, should_cancel=should_cancel,
                                            forecast_percentile=forecast_percentile, drag_coeff=drag_coeff)
        except lifetime.LifetimeError as exc:
            if cancelled():
                raise SweepError("cancelled") from None
            sweep.points.append(SweepPoint(altitude_km, inclination_deg, error=str(exc)))
            continue
        sweep.points.append(SweepPoint(altitude_km, inclination_deg, estimate))
    if progress is not None:
        progress(1.0, f"{len(altitudes)} of {len(altitudes)} done")
    return sweep
