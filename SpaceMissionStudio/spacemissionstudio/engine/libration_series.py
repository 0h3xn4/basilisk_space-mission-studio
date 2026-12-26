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

"""The rotating-frame results of a spacecraft on a libration-point orbit
(:mod:`engine.libration`, idea I42-12).

For each such spacecraft a run gets two series, computed after the run
from its EME2000 position and the Sun's and the Moon's states (DE430, the
run's own ephemeris):

* ``<name>.libration.position_R`` [m]: the position relative to the
  libration point along the instantaneous rotating axes R (x from the
  larger primary to the smaller one, z along their orbit's angular
  momentum, y completes);
* ``<name>.libration.distance`` [m]: the distance from the libration point.

The run also gets a note with the periodic orbit's period
(``libration.orbit``) and, when the spacecraft goes farther from the point
than 1.5 times the orbit's largest distance, a warning with the time it
left (``libration.departed``).

A run streamed in chunks (``run_live``) asks for the series after every
chunk; :class:`EphemerisCache` reads the ephemeris only for the samples
not read before.
"""

from __future__ import annotations

import numpy as np

from . import libration
from .findings import Finding
from .results import ResultSet, TimeSeries

SERIES_LEAVES = ("libration.position_R", "libration.distance")


def spacecraft_series_names(sc) -> list[str]:
    """The series :func:`add_series` makes for the spacecraft ``sc`` ([] unless its orbit is a libration-point
    orbit)."""
    if getattr(sc.orbit, "type", None) != "libration_point":
        return []
    return [f"{sc.name}.{leaf}" for leaf in SERIES_LEAVES]


def series_names(scenario) -> list[str]:
    """The series :func:`add_series` makes for ``scenario`` (engine.series_names)."""
    return [name for sc in scenario.spacecraft for name in spacecraft_series_names(sc)]


class EphemerisCache:
    """The Sun's and the Moon's states at a run's sample times, read once each."""

    def __init__(self, epoch_utc: str):
        self.epoch_utc = epoch_utc
        self.time_s = np.empty(0)
        self.states = {"sun": np.empty((0, 6)), "moon": np.empty((0, 6))}

    def at(self, time_s) -> dict:
        time_s = np.asarray(time_s, dtype=float)
        known = len(self.time_s)
        if known and len(time_s) >= known and np.array_equal(time_s[:known], self.time_s):
            new = time_s[known:]
            if len(new):
                read = libration.spice_states(self.epoch_utc, new)
                self.states = {body: np.concatenate([self.states[body], read[body]]) for body in self.states}
                self.time_s = time_s.copy()
            return self.states
        if np.array_equal(time_s, self.time_s):
            return self.states
        read = libration.spice_states(self.epoch_utc, time_s) if len(time_s) else \
            {body: np.empty((0, 6)) for body in self.states}
        self.time_s, self.states = time_s.copy(), read
        return dict(read)


def add_series(result: ResultSet, scenario, caches: dict | None = None) -> None:
    """Add (or replace) the rotating-frame series of every libration-point spacecraft of ``scenario``.

    ``caches``: ``{spacecraft name: EphemerisCache}``, kept by the caller between chunks of one run.
    """
    for sc in scenario.spacecraft:
        orbit = sc.orbit
        if getattr(orbit, "type", None) != "libration_point":
            continue
        position = result.series.get(f"{sc.name}.position_N")
        if position is None:
            continue
        cache = None if caches is None else caches.setdefault(sc.name, EphemerisCache(scenario.epoch_utc))
        cache = cache or EphemerisCache(scenario.epoch_utc)
        states = cache.at(position.time_s)
        larger, smaller = libration.system_primaries(orbit.libration_system, states["sun"], states["moon"])
        mu = libration.mass_ratio(orbit.libration_system)
        if len(position.time_s):
            offset = libration.rotating_offset_m(position.data, mu, orbit.libration_point, larger, smaller)
        else:
            offset = np.empty((0, 3))
        result.series[f"{sc.name}.libration.position_R"] = TimeSeries(
            f"{sc.name}.libration.position_R", position.time_s, ("x", "y", "z"), offset, units="m")
        distance = np.linalg.norm(offset, axis=1)
        result.series[f"{sc.name}.libration.distance"] = TimeSeries(
            f"{sc.name}.libration.distance", position.time_s, ("distance",), distance.reshape(-1, 1), units="m")
        for finding in _findings(sc.name, orbit, position.time_s, distance, sc.libration_station_keeping):
            if finding not in result.warnings:
                result.warnings.append(finding)


DEPARTURE_FACTOR = 1.5  # [-] times the orbit's largest distance from the point


def describe(orbit_ic) -> str:
    """"Sun-Earth L2 northern halo orbit" for an OrbitIC of type libration_point."""
    family = libration.FAMILY_LABELS.get(orbit_ic.libration_family, str(orbit_ic.libration_family))
    family = family if family == "Lissajous" else family[0].lower() + family[1:]  # Lissajous, Lyapunov: names
    branch = f"{orbit_ic.libration_branch}ern " if orbit_ic.libration_family == "halo" else ""
    return f"{libration.SYSTEM_LABELS[orbit_ic.libration_system]} {orbit_ic.libration_point} {branch}{family} orbit"


def _findings(name: str, orbit_ic, time_s, distance, station_keeping=None) -> list:
    periodic = libration.orbit_of(orbit_ic)
    period_days = periodic.period * periodic.time_unit_s() / 86400.0  # [day]
    which = "in-plane period" if orbit_ic.libration_family == "lissajous" else "period"
    out = [Finding(f"{name}: {describe(orbit_ic)}, {which} {period_days:.1f} days in the three-body problem; the "
                   "run uses the real Sun, Earth and Moon", "libration.orbit", actual=f"{period_days:.1f} days")]
    extent_m = max(periodic.x_amplitude, periodic.y_amplitude, periodic.z_amplitude) * periodic.length_unit_m()
    limit_m = DEPARTURE_FACTOR * extent_m  # [m]
    beyond = np.nonzero(np.asarray(distance) > limit_m)[0]
    if beyond.size:
        when_days = float(np.asarray(time_s)[beyond[0]]) / 86400.0  # [day]
        why = "there is no station keeping" if station_keeping is None else \
            "its station keeping did not hold it (see the libration station-keeping series and the run's warnings)"
        out.append(Finding(f"{name}: left its libration-point orbit at t = {when_days:.1f} days (farther than "
                           f"{limit_m / 1e3:,.0f} km from {orbit_ic.libration_point}); {why}",
                           "libration.departed", actual=f"{when_days:.1f} days", limit=f"{limit_m / 1e3:.0f} km"))
    return out
