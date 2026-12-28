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

r"""A spacecraft's initial state from its orbit in the scenario: the one
set-up a run uses (``engine.service`` imports it as ``_orbit_ic_to_rv``)
and the analyses that start from the same state (lifetime, propellant
budget). It is here so those analyses do not import the service (audit
CQ-04)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from . import tle
from .service_errors import SimulationServiceError

if TYPE_CHECKING:
    from ..schema.scenario import OrbitIC


def orbit_ic_to_rv(mu: float, orbit: OrbitIC, epoch_utc: str | None = None, central_body: str | None = None):
    """(r_N, v_N) [m], [m/s] from a schema.OrbitIC, for any of its four
    forms. ``orbit.validate()`` is assumed to have already been called
    (Scenario.validate() does this) -- this function trusts the fields for
    ``orbit.type`` are populated.

    A TLE is propagated by SGP4 to ``epoch_utc`` (the scenario epoch) and
    rotated from TEME to EME2000 (:mod:`engine.tle`); without ``epoch_utc``
    its state at the TLE's own epoch is returned (only for callers that use
    the orbit's shape, not its timing). A libration-point orbit
    (:mod:`engine.libration`) needs ``epoch_utc``: its state is placed on the
    Sun's and the Moon's positions then, read from the ephemeris; ``mu`` is
    not used for it.

    Elements with ``orbit.element_frame`` "body_equator" (audit 2026-12
    SIM-07, decision EF-1) are referred to ``central_body``'s equator at
    ``epoch_utc`` (:mod:`engine.body_frames`); both are needed then, and the
    state is rotated into N.
    """
    if orbit.type == "classical_elements":
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities import orbitalMotion  # here: importing this module needs no Basilisk


        oe = orbitalMotion.ClassicElements()
        oe.a = orbit.semi_major_axis_km * 1000.0
        oe.e = orbit.eccentricity
        oe.i = np.radians(orbit.inclination_deg)
        oe.Omega = np.radians(orbit.raan_deg)
        oe.omega = np.radians(orbit.arg_periapsis_deg)
        if orbit.anomaly_type == "mean":
            # elem2rv only accepts true anomaly -- solve Kepler's equation
            # (mean -> eccentric, via orbitalMotion's own Newton iteration)
            # then map eccentric -> true, both directly from orbitalMotion
            # rather than reimplementing either conversion here.
            eccentric_anomaly = orbitalMotion.M2E(np.radians(orbit.mean_anomaly_deg), orbit.eccentricity)
            oe.f = orbitalMotion.E2f(eccentric_anomaly, orbit.eccentricity)
        else:
            oe.f = np.radians(orbit.true_anomaly_deg)
        r, v = orbitalMotion.elem2rv(mu, oe)
        if getattr(orbit, "element_frame", "eme2000") == "body_equator":
            from . import body_frames

            if central_body is None:
                raise SimulationServiceError("body-equator elements need the central body: they are referred to "
                                             "its equator")
            try:
                dcm = body_frames.element_dcm(orbit, central_body, epoch_utc)
            except body_frames.BodyFrameError as exc:
                raise SimulationServiceError(f"orbit.element_frame: {exc}") from exc
            r, v = dcm @ np.asarray(r, dtype=float), dcm @ np.asarray(v, dtype=float)
        return r, v

    if orbit.type == "cartesian":
        r_N = np.array(orbit.position_km, dtype=float) * 1000.0
        v_N = np.array(orbit.velocity_km_s, dtype=float) * 1000.0
        return r_N, v_N

    if orbit.type == "tle":
        try:
            if epoch_utc is None:
                epoch_utc = tle.tle_epoch_utc(tle.parse(orbit.tle_line1, orbit.tle_line2)).isoformat()
            state = tle.state_at(orbit.tle_line1, orbit.tle_line2, epoch_utc)
        except tle.TLEError as exc:
            raise SimulationServiceError(str(exc)) from exc
        return state.r_m, state.v_m_s

    if orbit.type == "libration_point":
        from . import libration

        if epoch_utc is None:
            raise SimulationServiceError("a libration-point orbit needs the scenario epoch: its start state "
                                         "depends on where the Sun and the Moon are")
        try:
            return libration.initial_state(str(orbit.libration_system), str(orbit.libration_point),
                                           str(orbit.libration_family), float(orbit.libration_amplitude_km or 0.0),
                                           orbit.libration_branch, orbit.libration_phase_deg, epoch_utc,
                                           y_amplitude_km=orbit.libration_y_amplitude_km,
                                           z_phase_deg=orbit.libration_z_phase_deg)
        except libration.LibrationError as exc:
            raise SimulationServiceError(f"libration-point orbit: {exc}") from exc

    raise SimulationServiceError(f"unknown orbit IC type {orbit.type!r}")  # unreachable if orbit.validate() passed
