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
r"""
Star tracker blinding inside the loop (``navigation_error.
blinded_drift_deg_h``, schema 18; 42 review I42-08, decisions SEN-5 to
SEN-8).

SMS has no attitude filter, on purpose. The flight software reads the
attitude from ``simpleNav`` (with its own error model when
``navigation_error`` has one). With ``blinded_drift_deg_h`` set,
:class:`BlindedNavigation` sits between ``simpleNav`` and the flight
software: while **every** star tracker with exclusion angles is blinded,
the attitude the flight software reads turns away from the truth at the
gyros' drift rate, as an attitude propagated on gyros alone does::

    theta(t) = blinded_drift_deg_h * (t - t_blinded)

about a fixed axis, drawn at random (from the module's seed) at the start
of each blinded period. When one tracker sees stars again, the attitude
is corrected at once and the added error is 0 (reacquisition). The Sun
heading the flight software reads turns with the attitude; the rate does
not change (the gyros measure it).

**Blinded** is the condition of ``analyses.blinding`` (the same angles):
a tracker is blinded by the Sun (not in umbra), the central body (its
radius plus ``earth_atmosphere_km``) or the Moon (when the run tracks it)
when its boresight is closer to the body's centre than the exclusion
angle plus the body's angular radius.

The module logs, at the record interval, whether every tracker is blinded
and the added error angle: ``<sc>.navigation_error.all_trackers_blinded``
[-] and ``<sc>.navigation_error.blinding_drift`` [deg].

Everything above :func:`_make_module` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM

SUN_RADIUS_M = CENTRAL_BODY_EQUATORIAL_RADIUS_KM["sun"] * 1000.0  # [m]
MOON_RADIUS_M = CENTRAL_BODY_EQUATORIAL_RADIUS_KM["moon"] * 1000.0  # [m]
UMBRA = 1e-6  # [-] below this sunlight fraction the Sun is hidden (analyses.blinding)


@dataclass(frozen=True)
class Tracker:
    """One star tracker's boresight (body frame, unit) and exclusion
    half-angles [rad] (None: not checked)."""

    name: str
    boresight_b: tuple
    sun_rad: float | None = None
    earth_rad: float | None = None
    moon_rad: float | None = None
    atmosphere_m: float = 0.0  # [m] added to the central body's radius for its limb


def trackers_of(sc) -> list[Tracker]:
    """The star trackers of spacecraft ``sc`` that have a boresight and at
    least one exclusion angle (``model3d.equipment.mounted_items``)."""
    from ..model3d.equipment import mounted_items

    out = []
    for item in mounted_items(sc):
        if item.kind != "star_tracker" or item.source != "sensors" or not item.has_exclusions \
                or item.boresight_b is None:
            continue
        rad = (lambda deg: None if deg is None else math.radians(deg))  # noqa: E731
        out.append(Tracker(item.name, tuple(float(v) for v in item.boresight_b), rad(item.exclusion_sun_deg),
                           rad(item.exclusion_earth_deg), rad(item.exclusion_moon_deg),
                           1000.0 * float(item.earth_atmosphere_km or 0.0)))
    return out


def _within(boresight: np.ndarray, offset_b: np.ndarray, exclusion_rad: float, radius_m: float) -> bool:
    distance = float(np.linalg.norm(offset_b))
    if distance <= radius_m:
        return True
    angle = math.acos(min(1.0, max(-1.0, float(boresight @ offset_b) / distance)))
    return angle < exclusion_rad + math.asin(radius_m / distance)


def blinded(tracker: Tracker, sun_b, lit: bool, central_b, central_radius_m: float, moon_b=None) -> bool:
    """True when ``tracker`` is blinded: ``sun_b``, ``central_b`` and
    ``moon_b`` are the bodies' centres from the spacecraft in the body
    frame [m] (``sun_b``/``moon_b`` None when the run does not track
    them), ``lit`` False in umbra."""
    boresight = np.asarray(tracker.boresight_b, dtype=float)
    if tracker.sun_rad is not None and sun_b is not None and lit \
            and _within(boresight, np.asarray(sun_b, float), tracker.sun_rad, SUN_RADIUS_M):
        return True
    if tracker.earth_rad is not None and _within(boresight, np.asarray(central_b, float), tracker.earth_rad,
                                                 central_radius_m + tracker.atmosphere_m):
        return True
    return bool(tracker.moon_rad is not None and moon_b is not None
                and _within(boresight, np.asarray(moon_b, float), tracker.moon_rad, MOON_RADIUS_M))


def drift_mrp(axis, angle_rad: float) -> np.ndarray:
    """The MRP of a turn of ``angle_rad`` about the unit ``axis``."""
    return math.tan(angle_rad / 4.0) * np.asarray(axis, dtype=float)


def random_axis(rng) -> np.ndarray:
    """A unit vector in a random direction (uniform on the sphere)."""
    v = rng.normal(0.0, 1.0, 3)
    norm = float(np.linalg.norm(v))
    return v / norm if norm > 0.0 else np.array([1.0, 0.0, 0.0])


class DriftState:
    """The added error: grows at ``rate_rad_s`` from the start of each
    period in which every tracker is blinded, about an axis drawn then;
    0 otherwise."""

    def __init__(self, rate_rad_s: float, rng):
        self.rateRadS = rate_rad_s  # [rad/s]
        self.rng = rng
        self.startT: float | None = None  # [s]
        self.axis = np.array([1.0, 0.0, 0.0])

    def step(self, t: float, all_blinded: bool) -> float:
        """[rad] The added error angle at ``t`` [s]."""
        if not all_blinded:
            self.startT = None
            return 0.0
        if self.startT is None:
            self.startT = t
            self.axis = random_axis(self.rng)
        return self.rateRadS * (t - self.startT)


def _make_module():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner, _eclipse_illumination_fraction

    class BlindedNavigationModule(sysModel.SysModel):
        """The navigation attitude with the drift added while every star
        tracker is blinded (module docstring). ``attOutMsg`` replaces
        ``simpleNav``'s for the flight software; ``transOutMsg`` is
        ``simpleNav``'s own."""

        limits = (SUN_RADIUS_M, MOON_RADIUS_M, UMBRA)  # for the module in C++

        def __init__(self, name: str, nav, trackers: list, drift_deg_h: float, central_radius_m: float,
                     record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.navAttInMsg = messaging.NavAttMsgReader()
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.sunInMsg = messaging.SpicePlanetStateMsgReader()
            self.moonInMsg = messaging.SpicePlanetStateMsgReader()
            self.sunEclipseInMsg = messaging.EclipseMsgReader()
            self.attOutMsg = messaging.NavAttMsg()
            self.transOutMsg = nav.transOutMsg
            self.trackers = list(trackers)
            self.driftRadS = math.radians(drift_deg_h) / 3600.0  # [rad/s]
            self.centralRadiusM = central_radius_m  # [m]
            self.logThinner = LogThinner(record_interval_s)
            self.drift = DriftState(self.driftRadS, np.random.default_rng(0))
            self.tLog: list = []
            self.blindedLog: list = []
            self.driftLog: list = []  # [rad]

        def Reset(self, CurrentSimNanos):
            self.drift = DriftState(self.driftRadS, np.random.default_rng(int(self.RNGSeed)))
            self.logThinner = LogThinner(self.logThinner.intervalS)
            self.tLog.clear()
            self.blindedLog.clear()
            self.driftLog.clear()
            self.attOutMsg.write(messaging.NavAttMsgPayload(), CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            nav = self.navAttInMsg()
            state = self.scStateInMsg()
            r_n = np.asarray(state.r_BN_N, dtype=float)
            dcm_bn = rbk.MRP2C(np.asarray(state.sigma_BN, dtype=float))
            sun_b = moon_b = None
            if self.sunInMsg.isLinked():
                sun_b = dcm_bn @ (np.asarray(self.sunInMsg().PositionVector, dtype=float) - r_n)
            if self.moonInMsg.isLinked():
                moon_b = dcm_bn @ (np.asarray(self.moonInMsg().PositionVector, dtype=float) - r_n)
            lit = (float(_eclipse_illumination_fraction(self.sunEclipseInMsg())) > UMBRA
                   if self.sunEclipseInMsg.isLinked() else True)
            central_b = dcm_bn @ (-r_n)  # the run's frame is centred on the central body (zeroBase)
            all_blinded = bool(self.trackers) and all(
                blinded(tracker, sun_b, lit, central_b, self.centralRadiusM, moon_b) for tracker in self.trackers)
            angle = self.drift.step(t, all_blinded)
            out = messaging.NavAttMsgPayload()
            out.timeTag = nav.timeTag
            out.omega_BN_B = list(nav.omega_BN_B)
            if angle > 0.0:
                error = drift_mrp(self.drift.axis, angle)  # the estimated body frame from the navigated one
                out.sigma_BN = list(rbk.addMRP(np.asarray(nav.sigma_BN, dtype=float), error))
                out.vehSunPntBdy = list(rbk.MRP2C(error) @ np.asarray(nav.vehSunPntBdy, dtype=float))
            else:
                out.sigma_BN = list(nav.sigma_BN)
                out.vehSunPntBdy = list(nav.vehSunPntBdy)
            self.attOutMsg.write(out, CurrentSimNanos, self.moduleID)
            if self.logThinner.due(t):
                self.tLog.append(t)
                self.blindedLog.append(1.0 if all_blinded else 0.0)
                self.driftLog.append(angle)

    return BlindedNavigationModule


_MODULE = None


def BlindedNavigation(name: str, nav, trackers: list, drift_deg_h: float, central_radius_m: float,  # noqa: N802
                      record_interval_s: float = 0.0):
    """A :class:`BlindedNavigationModule` (built on first use: Basilisk)."""
    global _MODULE
    if _MODULE is None:
        from . import native_modules

        _MODULE = native_modules.of(_make_module())
    return _MODULE(name, nav, trackers, drift_deg_h, central_radius_m, record_interval_s)


def series(name: str, module) -> list:
    """``<name>.navigation_error.all_trackers_blinded`` [-] and
    ``.blinding_drift`` [deg] from the module's logs."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)
    prefix = f"{name}.navigation_error"
    return [TimeSeries(f"{prefix}.all_trackers_blinded", t, ("all_blinded",),
                       np.asarray(module.blindedLog, dtype=float).reshape(-1, 1), units="-"),
            TimeSeries(f"{prefix}.blinding_drift", t, ("drift",),
                       np.degrees(np.asarray(module.driftLog, dtype=float)).reshape(-1, 1), units="deg")]
