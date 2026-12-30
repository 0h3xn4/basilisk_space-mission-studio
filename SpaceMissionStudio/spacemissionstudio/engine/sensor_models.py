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
SMS's own sensor models (schema 18; 42 review I42-07, decisions SEN-1 to
SEN-8): a GNSS receiver and a fine sun sensor. Basilisk 2.13.0 has
neither (``src/simulation/sensors``). The third new kind, the
accelerometer, is Basilisk's ``imuSensor`` with only its accelerometer
read (``engine.fsw.attach_sensors``).

**GNSS receiver** (``gnss_receiver``). A fix is the true position and
velocity of the spacecraft in the run's inertial frame (centred on the
central body, which must be the Earth), each axis with a normal error of
``position_noise_m`` and ``velocity_noise_m_s`` (1-sigma), new at every
``update_interval_s`` and held in between (a receiver gives a fix at its
own rate, 1 Hz by default). There is no fix (the outputs are NaN and
``valid`` is 0):

- above ``max_altitude_km``, when set (a receiver made for low orbits
  loses the GNSS satellites, which orbit at about 20,000 km);
- when the antenna, given by ``nHat_B``, points more than
  ``max_zenith_angle_deg`` (90 deg by default) away from the local zenith:
  the Earth is then between it and the GNSS satellites.

**Fine sun sensor** (``fine_sun_sensor``). Two angles of the Sun in the
sensor's frame (boresight ``nHat_B``, first axis ``x_axis_B`` made
perpendicular to it, second axis the boresight crossed with the first)::

    alpha = atan2(s . x, s . n)        beta = atan2(s . y, s . n)

each with a normal error of ``noise_arcsec`` (1-sigma), then rounded to a
step of ``lsb_arcsec`` when set. The reading is valid (``valid`` 1) only
while the Sun is within half of ``fov_deg`` of the boresight and the
spacecraft is not in umbra (the eclipse message's illumination factor
above :data:`UMBRA`). The sensor ignores the light the planet reflects,
as a fine sun sensor's narrow aperture does (decision SEN-4).

Each model logs its outputs at the record interval (``engine.
orbit_maintenance.LogThinner``), as the other SMS modules do.
Everything above :func:`_make_modules` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

import numpy as np

from ..constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM

#: The sensor kinds this module builds (the others are Basilisk modules).
SMS_SENSOR_KINDS = ("gnss_receiver", "fine_sun_sensor")
UMBRA = 1e-6  # [-] below this sunlight fraction the Sun is hidden (as analyses.blinding)
EARTH_RADIUS_M = CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] * 1000.0  # [m]
DEFAULT_UPDATE_INTERVAL_S = 1.0  # [s] a receiver's fix rate, 1 Hz
DEFAULT_MAX_ZENITH_ANGLE_DEG = 90.0  # [deg]
DEFAULT_FSS_FOV_DEG = 120.0  # [deg] full cone


def unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def sensor_axes(boresight, x_axis=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(x, y, n)``: the fine sun sensor's frame in the body frame, unit
    and right-handed. ``x_axis`` (optional) is made perpendicular to the
    boresight ``n``; without one, or when it is along ``n``, ``x`` is the
    body axis least along ``n`` made perpendicular to it."""
    n = unit(boresight)
    x = None
    if x_axis is not None:
        x = np.asarray(x_axis, dtype=float) - n * float(np.dot(x_axis, n))
        if np.linalg.norm(x) < 1e-9:
            x = None
    if x is None:
        axis = np.eye(3)[int(np.argmin(np.abs(n)))]
        x = axis - n * float(axis @ n)
    x = x / np.linalg.norm(x)
    return x, np.cross(n, x), n


def sun_angles(sun_b, axes) -> tuple[float, float, float]:
    """``(alpha, beta, off_boresight)`` [rad] of the body-frame Sun
    direction ``sun_b`` in the sensor frame ``axes`` (:func:`sensor_axes`)."""
    x, y, n = axes
    s = unit(sun_b)
    along = float(s @ n)
    return (math.atan2(float(s @ x), along), math.atan2(float(s @ y), along),
            math.acos(min(1.0, max(-1.0, along))))


def quantize(value: float, step: float) -> float:
    """``value`` rounded to a multiple of ``step`` (unchanged when 0)."""
    return value if step <= 0.0 else step * round(value / step)


def gnss_fix_valid(r_n, sigma_bn_dcm, antenna_b, max_altitude_m: float | None,
                   max_zenith_angle_rad: float) -> bool:
    """True when the receiver has a fix (module docstring): ``r_n`` [m] the
    position from the Earth's centre, ``sigma_bn_dcm`` the body-from-
    inertial DCM, ``antenna_b`` the antenna's direction or None."""
    r = np.asarray(r_n, dtype=float)
    radius = float(np.linalg.norm(r))
    if max_altitude_m is not None and radius - EARTH_RADIUS_M > max_altitude_m:
        return False
    if antenna_b is not None:
        zenith_b = np.asarray(sigma_bn_dcm, dtype=float) @ (r / radius)
        if float(unit(antenna_b) @ zenith_b) < math.cos(max_zenith_angle_rad):
            return False
    return True


def gnss_settings(params: dict) -> dict:
    """The receiver's settings in SI units from its ``params``."""
    altitude = params.get("max_altitude_km")
    return {
        "position_noise_m": float(params.get("position_noise_m", 0.0)),
        "velocity_noise_m_s": float(params.get("velocity_noise_m_s", 0.0)),
        "update_interval_s": float(params.get("update_interval_s", DEFAULT_UPDATE_INTERVAL_S)),
        "max_altitude_m": None if altitude is None else float(altitude) * 1000.0,
        "antenna_b": None if params.get("nHat_B") is None else unit(params["nHat_B"]),
        "max_zenith_angle_rad": math.radians(float(params.get("max_zenith_angle_deg",
                                                              DEFAULT_MAX_ZENITH_ANGLE_DEG))),
    }


def fss_settings(params: dict) -> dict:
    """The fine sun sensor's settings in SI units from its ``params``."""
    return {
        "axes": sensor_axes(params["nHat_B"], params.get("x_axis_B")),
        "half_fov_rad": math.radians(float(params.get("fov_deg", DEFAULT_FSS_FOV_DEG)) / 2.0),
        "noise_rad": math.radians(float(params.get("noise_arcsec", 0.0)) / 3600.0),
        "lsb_rad": math.radians(float(params.get("lsb_arcsec", 0.0)) / 3600.0),
    }


def series(kind: str, base: str, module) -> list:
    """The :class:`engine.results.TimeSeries` of one SMS sensor module
    ``module`` named from ``base`` (``<sc>.sensor.<name>``)."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)
    valid = np.asarray(module.validLog, dtype=float).reshape(-1, 1)
    if kind == "gnss_receiver":
        out = [TimeSeries(f"{base}.position", t, ("x", "y", "z"), np.asarray(module.positionLog, float).reshape(-1, 3),
                          units="m"),
               TimeSeries(f"{base}.velocity", t, ("x", "y", "z"),
                          np.asarray(module.velocityLog, float).reshape(-1, 3), units="m/s")]
    else:
        out = [TimeSeries(base, t, ("alpha", "beta"), np.degrees(np.asarray(module.angleLog, float).reshape(-1, 2)),
                          units="deg")]
    out.append(TimeSeries(f"{base}.valid", t, ("valid",), valid, units="-"))
    return out


def _make_modules():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner, _eclipse_illumination_fraction

    class _SensorModule(sysModel.SysModel):
        """The parts both models share: the spacecraft state, a random
        generator from the module's RNGSeed (engine.seeds), the logs."""

        def __init__(self, name: str, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.logThinner = LogThinner(record_interval_s)
            self.rng = np.random.default_rng(0)
            self.tLog: list = []
            self.validLog: list = []

        def Reset(self, CurrentSimNanos):
            self.rng = np.random.default_rng(int(self.RNGSeed))
            self.logThinner = LogThinner(self.logThinner.intervalS)
            self.tLog.clear()
            self.validLog.clear()

    class GnssReceiverModule(_SensorModule):
        """A GNSS receiver (module docstring)."""

        earthRadius, unit = EARTH_RADIUS_M, staticmethod(unit)  # for the module in C++

        def __init__(self, name: str, params: dict, record_interval_s: float):
            super().__init__(name, record_interval_s)
            self.settings = gnss_settings(params)
            self.nextFixT: float | None = None
            self.fix = (np.full(3, math.nan), np.full(3, math.nan), 0.0)
            self.positionLog: list = []
            self.velocityLog: list = []

        def Reset(self, CurrentSimNanos):
            super().Reset(CurrentSimNanos)
            self.nextFixT = None
            self.fix = (np.full(3, math.nan), np.full(3, math.nan), 0.0)
            self.positionLog.clear()
            self.velocityLog.clear()

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            s = self.settings
            if self.nextFixT is None or t >= self.nextFixT - 1e-9:
                self.nextFixT = t + s["update_interval_s"]
                state = self.scStateInMsg()
                r = np.asarray(state.r_BN_N, dtype=float)
                v = np.asarray(state.v_BN_N, dtype=float)
                dcm = rbk.MRP2C(np.asarray(state.sigma_BN, dtype=float))
                if gnss_fix_valid(r, dcm, s["antenna_b"], s["max_altitude_m"], s["max_zenith_angle_rad"]):
                    self.fix = (r + self.rng.normal(0.0, 1.0, 3) * s["position_noise_m"],
                                v + self.rng.normal(0.0, 1.0, 3) * s["velocity_noise_m_s"], 1.0)
                else:
                    self.fix = (np.full(3, math.nan), np.full(3, math.nan), 0.0)
            if self.logThinner.due(t):
                self.tLog.append(t)
                self.positionLog.append(self.fix[0].copy())
                self.velocityLog.append(self.fix[1].copy())
                self.validLog.append(self.fix[2])

    class FineSunSensorModule(_SensorModule):
        """A fine sun sensor (module docstring)."""

        umbra = UMBRA  # for the module in C++

        def __init__(self, name: str, params: dict, record_interval_s: float):
            super().__init__(name, record_interval_s)
            self.settings = fss_settings(params)
            self.sunInMsg = messaging.SpicePlanetStateMsgReader()
            self.sunEclipseInMsg = messaging.EclipseMsgReader()
            self.angleLog: list = []

        def Reset(self, CurrentSimNanos):
            super().Reset(CurrentSimNanos)
            self.angleLog.clear()

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            if not self.logThinner.due(t):
                return
            s = self.settings
            state = self.scStateInMsg()
            sun_n = np.asarray(self.sunInMsg().PositionVector, dtype=float) - np.asarray(state.r_BN_N, dtype=float)
            sun_b = rbk.MRP2C(np.asarray(state.sigma_BN, dtype=float)) @ sun_n
            alpha, beta, off = sun_angles(sun_b, s["axes"])
            lit = (float(_eclipse_illumination_fraction(self.sunEclipseInMsg())) > UMBRA
                   if self.sunEclipseInMsg.isLinked() else True)
            noise = self.rng.normal(0.0, 1.0, 2) * s["noise_rad"]  # drawn every sample: a steady sequence
            if lit and off <= s["half_fov_rad"]:
                reading = [quantize(alpha + noise[0], s["lsb_rad"]), quantize(beta + noise[1], s["lsb_rad"])]
                valid = 1.0
            else:
                reading, valid = [math.nan, math.nan], 0.0
            self.tLog.append(t)
            self.angleLog.append(reading)
            self.validLog.append(valid)

    return GnssReceiverModule, FineSunSensorModule


_MODULES = None


def build(kind: str, name: str, params: dict, record_interval_s: float = 0.0):
    """A GNSS receiver or fine sun sensor module (built on first use:
    Basilisk)."""
    global _MODULES
    if _MODULES is None:
        from . import native_modules

        _MODULES = tuple(native_modules.of(each) for each in _make_modules())
    gnss, fss = _MODULES
    return (gnss if kind == "gnss_receiver" else fss)(name, params, record_interval_s)
