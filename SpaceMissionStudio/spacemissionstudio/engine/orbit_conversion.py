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

"""Converts a spacecraft's initial orbit from one form to another
(docs/ux-audit.md U-14), so switching the orbit type in the editor can keep
the same orbit:

- classical elements -> Cartesian state, and back;
- a TLE -> Cartesian state or classical elements at the scenario epoch
  (SGP4, TEME -> EME2000, as the run does: :mod:`engine.tle`).

Nothing converts to a TLE here: a TLE holds SGP4 mean elements fitted to
a stretch of an orbit, which one osculating state does not give
(:mod:`engine.tle_fit` fits one to a run).

The conversion uses Basilisk's own ``orbitalMotion`` (``elem2rv``,
``rv2elem``, ``M2E``/``E2f``/``f2E``/``E2M``) and the central body's
``mu`` from ``simIncludeGravBody``, the functions and constants the run uses
(see ``engine.service._orbit_ic_to_rv``), so a converted orbit starts the
run where the original would have. Without Basilisk it raises
:class:`OrbitConversionError`.
"""

from __future__ import annotations

import math

import numpy as np

from ..schema.scenario import OrbitIC
from .. import constants
from . import tle


class OrbitConversionError(ValueError):
    """The orbit cannot be converted; the message says why."""


def _basilisk():
    try:
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import orbitalMotion, simIncludeGravBody
    except ImportError as exc:  # pragma: no cover - depends on the install
        raise OrbitConversionError(f"converting an orbit needs Basilisk, which is not available: {exc}") from exc
    return orbitalMotion, simIncludeGravBody


def central_body_mu(central_body: str) -> float:
    """The central body's gravitational parameter [m^3/s^2], as a run takes it."""
    _orbital_motion, sim_include_grav_body = _basilisk()
    try:
        found = sim_include_grav_body.gravBodyFactory().createBodies([central_body])[central_body].mu
    except (KeyError, RuntimeError) as exc:
        raise OrbitConversionError(f"no gravitational parameter for central body {central_body!r}: {exc}") from exc
    return constants.central_gm(central_body, found)


def _degrees(angle_rad: float) -> float:
    """An angle in [0, 360) deg."""
    value = math.degrees(angle_rad) % 360.0
    return 0.0 if math.isclose(value, 360.0) else value


def state_km(orbit: OrbitIC, central_body: str = "earth", epoch_utc: str | None = None):
    """``(position_km, velocity_km_s)`` lists for ``orbit``, in the frame the
    run starts it in (EME2000 for Earth). A TLE needs ``epoch_utc``."""
    if orbit.type == "cartesian":
        return list(orbit.position_km), list(orbit.velocity_km_s)
    if orbit.type == "libration_point":
        # Its state comes from a three-body solution and the ephemeris, which take up to seconds: not
        # computed for a switch in the editor (it would freeze it). A run's position_N at t = 0 is that state.
        raise OrbitConversionError("a libration-point orbit is not converted here: its start state comes from the "
                                   "three-body solution at the epoch; run the scenario and read the position and "
                                   "velocity at t = 0 in the results")
    if orbit.type == "tle":
        if not epoch_utc:
            raise OrbitConversionError("a TLE is converted at the scenario epoch, and there is none")
        if central_body != "earth":
            raise OrbitConversionError(f"a TLE describes an Earth orbit, not one about {central_body!r}")
        try:
            state = tle.state_at(orbit.tle_line1, orbit.tle_line2, epoch_utc)
        except (tle.TLEError, ValueError) as exc:
            raise OrbitConversionError(f"the TLE cannot be propagated to the epoch: {exc}") from exc
        return [float(v) / 1e3 for v in state.r_m], [float(v) / 1e3 for v in state.v_m_s]
    orbital_motion, _ = _basilisk()
    e = orbit.eccentricity
    if not 0.0 <= e < 1.0 or not orbit.semi_major_axis_km or orbit.semi_major_axis_km <= 0.0:
        raise OrbitConversionError("only an elliptical orbit (0 <= e < 1, a > 0) is converted")
    oe = orbital_motion.ClassicElements()
    oe.a = orbit.semi_major_axis_km * 1e3  # [m]
    oe.e = e
    oe.i = math.radians(orbit.inclination_deg)
    oe.Omega = math.radians(orbit.raan_deg)
    oe.omega = math.radians(orbit.arg_periapsis_deg)
    if orbit.anomaly_type == "mean":
        oe.f = orbital_motion.E2f(orbital_motion.M2E(math.radians(orbit.mean_anomaly_deg), e), e)
    else:
        oe.f = math.radians(orbit.true_anomaly_deg)
    r_m, v_m_s = orbital_motion.elem2rv(central_body_mu(central_body), oe)
    dcm = _element_dcm(getattr(orbit, "element_frame", "eme2000"), central_body, epoch_utc)
    if dcm is not None:  # elements on the body's equator (audit 2026-12 SIM-07): the state is in N
        r_m, v_m_s = dcm @ np.asarray(r_m, dtype=float), dcm @ np.asarray(v_m_s, dtype=float)
    return [float(v) / 1e3 for v in r_m], [float(v) / 1e3 for v in v_m_s]


def _element_dcm(element_frame: str, central_body: str, epoch_utc: str | None):
    """``dcm_NE`` for elements in ``element_frame`` (None for EME2000 ones), as
    :class:`OrbitConversionError` when it cannot be had."""
    if element_frame != "body_equator":
        return None
    from . import body_frames

    if not epoch_utc:
        raise OrbitConversionError("body-equator elements are converted at the scenario epoch, and there is none")
    try:
        return body_frames.dcm_NE(central_body, epoch_utc)
    except body_frames.BodyFrameError as exc:
        raise OrbitConversionError(str(exc)) from exc


def to_cartesian(orbit: OrbitIC, central_body: str = "earth", epoch_utc: str | None = None) -> OrbitIC:
    """``orbit`` as a Cartesian state."""
    position_km, velocity_km_s = state_km(orbit, central_body, epoch_utc)
    return OrbitIC(type="cartesian", position_km=position_km, velocity_km_s=velocity_km_s)


def to_classical(orbit: OrbitIC, central_body: str = "earth", epoch_utc: str | None = None,
                 anomaly_type: str = "true", element_frame: str = "eme2000") -> OrbitIC:
    """``orbit`` as osculating classical elements, its anomaly as
    ``anomaly_type`` ("true" or "mean"), referred to ``element_frame``
    ("eme2000", or "body_equator": the central body's equator at
    ``epoch_utc``, audit 2026-12 SIM-07). For a circular orbit Basilisk puts
    the argument of latitude in the anomaly and the argument of periapsis at
    0, and for an equatorial one the RAAN at 0."""
    orbital_motion, _ = _basilisk()
    position_km, velocity_km_s = state_km(orbit, central_body, epoch_utc)
    r_m = np.array(position_km, dtype=float) * 1e3
    v_m_s = np.array(velocity_km_s, dtype=float) * 1e3
    if not np.linalg.norm(r_m) > 0.0:
        raise OrbitConversionError("the position is zero")
    dcm = _element_dcm(element_frame, central_body, epoch_utc)
    if dcm is not None:
        r_m, v_m_s = dcm.T @ r_m, dcm.T @ v_m_s
    oe = orbital_motion.rv2elem(central_body_mu(central_body), r_m, v_m_s)
    if not 0.0 <= oe.e < 1.0 or oe.a <= 0.0:
        raise OrbitConversionError(f"this state is not an elliptical orbit (e = {oe.e:.4g}): it has no classical "
                                   "elements of the kind the editor takes")
    mean = anomaly_type == "mean"
    anomaly_deg = _degrees(orbital_motion.E2M(orbital_motion.f2E(oe.f, oe.e), oe.e) if mean else oe.f)
    return OrbitIC(type="classical_elements", semi_major_axis_km=float(oe.a) / 1e3, eccentricity=float(oe.e),
                   inclination_deg=math.degrees(float(oe.i)), raan_deg=_degrees(oe.Omega),
                   arg_periapsis_deg=_degrees(oe.omega), anomaly_type=anomaly_type,
                   true_anomaly_deg=None if mean else anomaly_deg, mean_anomaly_deg=anomaly_deg if mean else None,
                   element_frame=element_frame)


def reframe(orbit: OrbitIC, element_frame: str, central_body: str, epoch_utc: str | None) -> OrbitIC:
    """The same orbit as classical elements referred to ``element_frame``
    (audit 2026-12 SIM-07): what the Orbit page shows when the frame is
    switched, so the orbit itself does not move. The anomaly keeps its kind."""
    return to_classical(orbit, central_body, epoch_utc, orbit.anomaly_type, element_frame)


def convert(orbit: OrbitIC, to_type: str, central_body: str = "earth", epoch_utc: str | None = None,
            anomaly_type: str = "true", element_frame: str = "eme2000") -> OrbitIC:
    """``orbit`` as ``to_type``; :class:`OrbitConversionError` when it cannot
    be (to a TLE, always). Elements come out in ``element_frame``."""
    if to_type == "cartesian":
        return to_cartesian(orbit, central_body, epoch_utc)
    if to_type == "classical_elements":
        return to_classical(orbit, central_body, epoch_utc, anomaly_type, element_frame)
    if to_type == "libration_point":
        raise OrbitConversionError("nothing converts to a libration-point orbit: give its system, point, family "
                                   "and amplitude instead")
    raise OrbitConversionError("nothing converts to a TLE: a TLE holds SGP4 mean elements fitted to tracking "
                               "data; paste the satellite's two lines instead")
