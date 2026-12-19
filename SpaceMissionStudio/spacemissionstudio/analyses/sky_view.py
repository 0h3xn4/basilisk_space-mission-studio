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
"""The body-frame sky of a run (Results › Sky View, idea I42-18): where
the Sun, the central body and the Moon are, seen from the spacecraft in
its own body frame, over the run, against the fields of view and the
exclusion cones of its mounted sensors, cameras and antennas.

Nothing here is stored with the run, and nothing in the run changes: the
view is made from series a run with attitude already has.

**Directions.** :func:`sky_view` takes the run's geometry
(:func:`.run_geometry.run_geometry`: the position, the attitude and the
recorded positions of the Sun, the Moon and the central body). A run
records those bodies only when a model analysis or the thermal analysis
asks. When the run has no Sun (or no Moon), the view computes it:

- the Sun from the central body: ERFA's ``epv00`` for the Earth (the
  Earth's heliocentric position, VSOP2000 fit, a few km), ``plan94`` for
  Mercury, Venus, Mars and Jupiter (Simon et al. 1994, arcseconds);
- the Moon, for a run about the Earth only: ERFA's ``moon98`` (Meeus,
  about 10 arcseconds).

Both are J2000 equatorial, as the run's inertial frame (to the frame
bias, 23 mas). The view says which bodies were computed (:attr:`SkyView.notes`).

**Blinding** is the model analysis's own rule (:func:`.blinding.blinding_series`):
a body blinds an item when the angle between the item's boresight and the
body's centre is less than the exclusion angle plus the body's angular
radius (the Earth's limb with the item's atmosphere margin; the Sun only
outside umbra). The shares are of the samples, as Results › Model
Analyses gives them. An item without exclusion angles but with a field of
view gives the share of samples with the lit Sun inside that field
(coarse sun sensors).

**Projection** (:func:`hammer`): Hammer's equal-area projection of the
body sphere seen from the inside, as a sky chart: the chosen body axis in
the middle, "up" at the top, and the axis ``centre x up`` to the right.
An area on the map is in proportion to the solid angle on the sky.

Numpy and ERFA only: no Basilisk, no Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import blinding
from .run_geometry import RunGeometry, run_geometry

#: The kinds of mounted item a sky view shows: those that look at the sky
#: (any other item with exclusion angles too). Actuators, solar cells,
#: radiators, thermal sensors and plain units are left out.
SKY_KINDS = ("star_tracker", "coarse_sun_sensor", "sun_sensor", "camera", "antenna")
#: The body axes the map can be centred on, with the axis drawn up for each.
CENTRES = {"+X": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), "-X": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
           "+Y": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), "-Y": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
           "+Z": ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0)), "-Z": ((0.0, 0.0, -1.0), (1.0, 0.0, 0.0))}
HAMMER_HALF_WIDTH = 2.0 * math.sqrt(2.0)  # [-] x of the map's edge on the equator
HAMMER_HALF_HEIGHT = math.sqrt(2.0)  # [-] y of the map's top
SUN_RADIUS_M = blinding.SUN_RADIUS_M  # [m]
MOON_RADIUS_M = blinding.MOON_RADIUS_M  # [m]
AU_M = 149597870700.0  # [m] the astronomical unit (IAU 2012)
_J2000_JD = 2451545.0  # [day] the J2000 epoch as a Julian date
_PLAN94 = {"mercury": 1, "venus": 2, "mars barycenter": 4, "jupiter barycenter": 5}


@dataclass
class SkyBody:
    """One body's path in the body frame."""

    key: str  # "sun", "central" or "moon"
    label: str  # shown on the map, e.g. "Sun", "Earth"
    direction_b: np.ndarray  # (n, 3) [-] unit, spacecraft to body, body frame
    angular_radius_rad: np.ndarray  # (n,) [rad]
    shown: np.ndarray  # (n,) bool: the Sun outside umbra; always True for the others
    computed: bool = False  # True when the view computed the body's position (not recorded by the run)


@dataclass
class SkyItem:
    """One mounted item on the map, with its blinding over the run."""

    name: str
    kind: str
    boresight_b: np.ndarray  # (3,) [-] unit
    field_of_view_deg: float | None  # [deg] full cone angle
    exclusions_deg: dict  # body key ("sun", "central", "moon") -> [deg] half-angle about the boresight
    earth_atmosphere_km: float | None  # [km] the limb margin of the central-body exclusion
    blinded_share: dict = field(default_factory=dict)  # "sun", "central", "moon", "any" -> [-] share of samples
    blinded: np.ndarray | None = None  # (n, 4) 0/1: by the Sun, the central body, the Moon, any (None: no exclusions)
    sun_in_view_share: float | None = None  # [-] share of samples with the lit Sun in the field of view
    sun_in_view: np.ndarray | None = None  # (n,) bool


@dataclass
class SkyView:
    """A spacecraft's body-frame sky over a run."""

    spacecraft: str
    central_body: str
    time_s: np.ndarray  # (n,) [s] elapsed TDB since the epoch
    bodies: list  # SkyBody: the Sun (when known), the central body, the Moon (when known)
    items: list  # SkyItem
    notes: list = field(default_factory=list)

    def body(self, key: str) -> SkyBody | None:
        return next((b for b in self.bodies if b.key == key), None)

    def index_at(self, time_s: float | None) -> int:
        """The sample nearest ``time_s``; the last sample for None (the end of the run)."""
        if time_s is None or not len(self.time_s):
            return len(self.time_s) - 1
        return _nearest(self.time_s, float(time_s))

    def blinded_at(self, item: SkyItem, index: int) -> list[str]:
        """The keys of the bodies blinding ``item`` at sample ``index``."""
        if item.blinded is None or not 0 <= index < len(item.blinded):
            return []
        return [key for column, key in enumerate(("sun", "central", "moon")) if item.blinded[index, column] > 0.5]


def _nearest(t: np.ndarray, value: float) -> int:
    right = int(np.clip(np.searchsorted(t, value), 0, len(t) - 1))
    left = max(right - 1, 0)
    return left if abs(t[left] - value) <= abs(t[right] - value) else right


def sky_items(sc) -> list:
    """The mounted items of ``sc`` that look at the sky
    (:data:`SKY_KINDS`, with a boresight), as ``model3d.equipment.MountedItem``."""
    from ..model3d.equipment import mounted_items

    try:
        items = mounted_items(sc)
    except Exception:  # noqa: BLE001 -- a half-edited model has no items to show
        return []
    return [item for item in items if item.boresight_b is not None and item.source != "actuators"
            and (item.kind in SKY_KINDS or item.has_exclusions)]


def has_sky(scenario, result) -> bool:
    """A sky view has something to show: a spacecraft of ``scenario`` with
    an item that looks at the sky, whose attitude ``result`` recorded."""
    if scenario is None or result is None:
        return False
    return bool(spacecraft_names(scenario, result))


def spacecraft_names(scenario, result) -> list[str]:
    """The spacecraft a sky view can show, in the scenario's order."""
    series = getattr(result, "series", {}) or {}
    return [sc.name for sc in scenario.spacecraft
            if f"{sc.name}.attitude_sigma_BN" in series and f"{sc.name}.position_N" in series and sky_items(sc)]


def _tdb_jd(epoch_utc: str, time_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from ..engine import time_system

    seconds = time_system.tdb_seconds_past_j2000(epoch_utc) + np.asarray(time_s, dtype=float)  # [s]
    return np.full(len(seconds), _J2000_JD), seconds / 86400.0


def computed_sun_m(central_body: str, epoch_utc: str, time_s: np.ndarray) -> np.ndarray | None:
    """The Sun's position from the central body [m], J2000 equatorial, at
    ``time_s`` (n,), or None for a central body ERFA has no ephemeris of."""
    import erfa

    jd1, jd2 = _tdb_jd(epoch_utc, time_s)
    if central_body == "earth":
        heliocentric, _barycentric = erfa.epv00(jd1, jd2)
        planet = np.asarray(heliocentric["p"], dtype=float)  # [au]
    elif central_body in _PLAN94:
        planet = np.asarray(erfa.plan94(jd1, jd2, _PLAN94[central_body])["p"], dtype=float)  # [au]
    elif central_body == "sun":
        return np.zeros((len(jd1), 3))
    else:
        return None
    return -planet * AU_M


def computed_moon_m(epoch_utc: str, time_s: np.ndarray) -> np.ndarray:
    """The Moon's position from the Earth [m], J2000 equatorial (GCRS), at ``time_s`` (n,)."""
    import erfa

    jd1, jd2 = _tdb_jd(epoch_utc, time_s)
    return np.asarray(erfa.moon98(jd1, jd2)["p"], dtype=float) * AU_M


def _complete(geometry: RunGeometry, central_body: str, epoch_utc: str, notes: list) -> tuple[bool, bool]:
    """Fill in the Sun and the Moon the run did not record; returns
    ``(sun computed, moon computed)``."""
    sun_computed = moon_computed = False
    if geometry.sun_n is None:
        sun = computed_sun_m(central_body, epoch_utc, geometry.time_s)
        if sun is not None:
            geometry.sun_n = geometry.central_n + sun
            sun_computed = True
            notes.append("The run did not record the Sun: its direction is computed (ERFA, arcseconds).")
        else:
            notes.append(f"The run did not record the Sun, and it cannot be computed for {central_body}: "
                         "no Sun on the map.")
    if geometry.moon_n is None and central_body == "earth":
        geometry.moon_n = geometry.central_n + computed_moon_m(epoch_utc, geometry.time_s)
        moon_computed = True
        notes.append("The run did not record the Moon: its direction is computed (ERFA moon98, about 10 arcseconds).")
    return sun_computed, moon_computed


def sky_view(result, scenario, sc_name: str) -> SkyView | None:
    """The :class:`SkyView` of ``sc_name`` in ``result``, or None when the
    run recorded no attitude for it."""
    sc = next((s for s in scenario.spacecraft if s.name == sc_name), None)
    if sc is None:
        return None
    central = scenario.gravity.central_body
    geometry = run_geometry(result, sc_name, central)
    if geometry is None:
        return None
    notes: list[str] = []
    sun_computed, moon_computed = _complete(geometry, central, scenario.epoch_utc, notes)
    n = len(geometry.time_s)
    bodies = []
    if geometry.sun_n is not None:
        direction, distance = geometry.unit_body(geometry.sun_n)
        bodies.append(SkyBody("sun", "Sun", direction, np.arcsin(np.clip(SUN_RADIUS_M / distance, 0.0, 1.0)),
                              geometry.sunlight > blinding.UMBRA, sun_computed))
    direction, distance = geometry.unit_body(geometry.central_n)
    radius = geometry.central_radius_m  # [m]
    bodies.append(SkyBody("central", body_label(central), direction,
                          np.arcsin(np.clip(radius / distance, 0.0, 1.0)), np.ones(n, dtype=bool)))
    if geometry.moon_n is not None and central != "moon":
        direction, distance = geometry.unit_body(geometry.moon_n)
        bodies.append(SkyBody("moon", "Moon", direction, np.arcsin(np.clip(MOON_RADIUS_M / distance, 0.0, 1.0)),
                              np.ones(n, dtype=bool), moon_computed))
    mounted = sky_items(sc)
    series = {one.name.rsplit(".", 1)[-1]: one for one in blinding.blinding_series(geometry, mounted)[0]}
    sun = next((b for b in bodies if b.key == "sun"), None)
    items = []
    for item in mounted:
        exclusions = {key: value for key, value in (("sun", item.exclusion_sun_deg),
                                                     ("central", item.exclusion_earth_deg),
                                                     ("moon", item.exclusion_moon_deg)) if value is not None}
        sky = SkyItem(item.name, item.kind, np.asarray(item.boresight_b, dtype=float), item.field_of_view_deg,
                      exclusions, item.earth_atmosphere_km)
        found = series.get(item.name)
        if found is not None and exclusions:
            columns = np.asarray(found.data, dtype=float)
            sky.blinded = columns
            sky.blinded_share = {key: float(columns[:, k].mean()) if n else 0.0
                                 for k, key in enumerate(("sun", "central", "moon", "any"))}
            if "moon" in exclusions and geometry.moon_n is None:
                sky.blinded_share.pop("moon")
        if item.field_of_view_deg is not None and sun is not None:
            half = math.radians(min(item.field_of_view_deg, 360.0) / 2.0)  # [rad]
            inside = (sun.direction_b @ sky.boresight_b > math.cos(half)) & sun.shown
            sky.sun_in_view = inside
            sky.sun_in_view_share = float(inside.mean()) if n else 0.0
        items.append(sky)
    if not any(item.exclusions_deg for item in items):
        notes.append("No item has exclusion angles, so nothing is checked for blinding: set them on the item's "
                     "mount (3D model editor, Equipment).")
    return SkyView(sc_name, central, geometry.time_s, bodies, items, notes)


def body_label(central_body: str) -> str:
    """``"mars barycenter"`` -> ``"Mars"``."""
    return central_body.replace(" barycenter", "").title()


# -- the map -------------------------------------------------------------------


def frame(centre: str) -> np.ndarray:
    """The rows (forward, right, up) of the map's frame for ``centre`` (a
    key of :data:`CENTRES`): seen from inside the sphere, so ``right`` is
    ``forward x up``."""
    forward, up = (np.asarray(v, dtype=float) for v in CENTRES[centre])
    return np.vstack([forward, np.cross(forward, up), up])


def hammer(direction_b: np.ndarray, centre: str = "+X") -> tuple[np.ndarray, np.ndarray]:
    """``(x, y)`` on Hammer's equal-area map of body directions (n, 3):
    x in [-2 sqrt 2, 2 sqrt 2] to the right, y in [-sqrt 2, sqrt 2] up."""
    v = np.atleast_2d(np.asarray(direction_b, dtype=float)) @ frame(centre).T
    v = v / np.linalg.norm(v, axis=1)[:, None]
    longitude = np.arctan2(v[:, 1], v[:, 0])  # [rad] to the right of the centre
    latitude = np.arcsin(np.clip(v[:, 2], -1.0, 1.0))  # [rad]
    scale = np.sqrt(1.0 + np.cos(latitude) * np.cos(longitude / 2.0))
    return (2.0 * math.sqrt(2.0) * np.cos(latitude) * np.sin(longitude / 2.0) / scale,
            math.sqrt(2.0) * np.sin(latitude) / scale)


def inverse_hammer(x: np.ndarray, y: np.ndarray, centre: str = "+X") -> tuple[np.ndarray, np.ndarray]:
    """``(directions (..., 3) in the body frame, inside the map (...) bool)``
    of map points ``x``, ``y`` (any shape); outside the map the direction is
    the centre's."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    inside = (x / HAMMER_HALF_WIDTH) ** 2 + (y / HAMMER_HALF_HEIGHT) ** 2 <= 1.0
    z = np.sqrt(np.clip(1.0 - (x / 4.0) ** 2 - (y / 2.0) ** 2, 0.0, 1.0))
    longitude = 2.0 * np.arctan2(z * x, 2.0 * (2.0 * z * z - 1.0))  # [rad]
    latitude = np.arcsin(np.clip(z * y, -1.0, 1.0))  # [rad]
    local = np.stack([np.cos(latitude) * np.cos(longitude), np.cos(latitude) * np.sin(longitude),
                      np.sin(latitude)], axis=-1)
    local[~inside] = (1.0, 0.0, 0.0)
    return local @ frame(centre), inside


def cone(axis_b: np.ndarray, half_angle_rad: float, points: int = 241) -> np.ndarray:
    """``points`` directions (points, 3) on the circle ``half_angle_rad``
    about ``axis_b``, closed (the last is the first)."""
    axis = np.asarray(axis_b, dtype=float)
    axis = axis / np.linalg.norm(axis)
    helper = np.array([1.0, 0.0, 0.0]) if abs(axis[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(axis, helper)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    psi = np.linspace(0.0, 2.0 * math.pi, points)  # [rad]
    return (np.cos(half_angle_rad) * axis[None, :]
            + np.sin(half_angle_rad) * (np.cos(psi)[:, None] * e1 + np.sin(psi)[:, None] * e2))


def pieces(x: np.ndarray, y: np.ndarray, keep: np.ndarray | None = None) -> list[tuple[np.ndarray, np.ndarray]]:
    """A line on the map cut where it crosses the map's back edge and
    where ``keep`` is False: the pieces ``(x, y)``, each of two points or
    more. A step crosses the back edge when x changes sign and both ends
    are in the outer half of the map's width at their height (a step
    across the middle stays near x = 0)."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    if n < 2:
        return []
    half_row = HAMMER_HALF_WIDTH * np.sqrt(np.clip(1.0 - (y / HAMMER_HALF_HEIGHT) ** 2, 0.0, 1.0))
    outer = np.abs(x) > 0.5 * half_row
    wraps = (np.sign(x[1:]) * np.sign(x[:-1]) < 0) & outer[1:] & outer[:-1]
    keep = np.ones(n, dtype=bool) if keep is None else np.asarray(keep, dtype=bool)
    joined = keep[1:] & keep[:-1] & ~wraps  # step k joins point k to point k + 1
    breaks = np.flatnonzero(~joined) + 1
    out = []
    for lo, hi in zip(np.concatenate([[0], breaks]), np.concatenate([breaks, [n]])):
        if hi - lo >= 2 and keep[lo]:
            out.append((x[lo:hi], y[lo:hi]))
    return out


def display_indices(n: int, most: int = 3000) -> np.ndarray:
    """At most ``most`` evenly spread sample indices of ``n``, the first and the last included."""
    if n <= most:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, most).round().astype(int))


def default_centre(view: SkyView) -> str:
    """The body axis nearest the first item with exclusion angles (else
    the first item), so the map's back edge does not cut it; ``"+X"`` without items."""
    chosen = next((item for item in view.items if item.exclusions_deg), view.items[0] if view.items else None)
    if chosen is None:
        return "+X"
    return max(CENTRES, key=lambda key: float(np.dot(CENTRES[key][0], chosen.boresight_b)))
