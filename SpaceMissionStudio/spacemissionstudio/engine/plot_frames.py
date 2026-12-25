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

"""Plot views in other frames (slices TR-R4-17 to TR-R4-19). Basilisk-free.

Display post-processing only: a run records its state vectors in N
(``engine.frames``), and exports, reports and golden files keep them so.
A plot can show a vector series in the central body's fixed frame P
(Earth-fixed, "ECEF") or in the spacecraft's orbit frame H (RTN), computed
from the recorded series when the plot is drawn. A module of its own, not
part of ``engine.frames``: the Earth's orientation comes from
``operations.geometry``, which imports the engine (decision PF-1).
"""

from __future__ import annotations

import numpy as np

PLOT_FRAMES = ("recorded", "ecef", "rtn")  # the frame choices of a plot, in menu order
_PLOT_FRAME_SUFFIX = {"ecef": "_ECEF", "rtn": "_RTN"}
# Leaf -> the position series at the same samples that a velocity needs (P's rotation moves it) or
# that, with the velocity of the next table, sets the orbit frame.
_POSITION_OF = {"position_N": "position_N", "velocity_N": "position_N", "delta_v_N": "position_at_burn_N",
                "position_at_burn_N": "position_at_burn_N", "velocity_before_burn_N": "position_at_burn_N"}
_VELOCITY_OF = {"position_N": "velocity_N", "velocity_N": "velocity_N", "delta_v_N": "velocity_before_burn_N",
                "position_at_burn_N": "velocity_before_burn_N", "velocity_before_burn_N": "velocity_before_burn_N"}
_TRANSPORTED = ("velocity_N", "velocity_before_burn_N")  # velocities relative to the frame: they take the omega x r term
_C2I_GRID_S = 3600.0  # [s] spacing of the precession-nutation matrix, interpolated between (it changes slowly)
_DCM_RATE_STEP_S = 30.0  # [s] half step of the central difference for the fixed frame's rate: truncation and
# the float time's round-off (about 2e-7 s at 8e8 s past J2000) each under 1e-5 m/s at the geostationary radius
RTN_COLUMNS = ("r", "t", "n")


def recorded_name(shown_name: str) -> str:
    """The recorded series a framed one is computed from
    (``"sat.position_RTN"`` -> ``"sat.position_N"``); any other name as it is."""
    prefix, _dot, leaf = shown_name.rpartition(".")
    for suffix in _PLOT_FRAME_SUFFIX.values():
        if prefix and leaf.endswith(suffix) and f"{leaf[:-len(suffix)]}_N" in _POSITION_OF:
            return f"{prefix}.{leaf[:-len(suffix)]}_N"
    return shown_name


def plot_frame_name(name: str, frame: str) -> str | None:
    """The name of series ``name`` shown in plot frame ``frame``
    (``"sat.position_N"`` -> ``"sat.position_ECEF"``), or None when the
    frame does not apply to it by its name (a series not in N, or
    ``"recorded"``)."""
    suffix = _PLOT_FRAME_SUFFIX.get(frame)
    prefix, _dot, leaf = name.rpartition(".")
    if suffix is None or leaf not in _POSITION_OF or not prefix:
        return None
    return f"{prefix}.{leaf[:-2]}{suffix}"


def _same_samples(a, b) -> bool:
    return len(a.time_s) == len(b.time_s) and np.array_equal(np.asarray(a.time_s), np.asarray(b.time_s))


def earth_fixed_dcm(epoch_utc: str, times_s, end_s: float | None = None) -> np.ndarray:
    """``[PN]`` (n, 3, 3) at ``times_s`` [s] past ``epoch_utc``: the
    Earth-fixed frame a run flies in, as ``operations.geometry.earth_dcm``
    chooses it (ITRF93 when the IERS files cover the run, else
    IAU_EARTH), ``end_s`` [s] the end of the run for that choice. The
    ITRS is built as ERFA's ``c2t06a`` builds it, ``R3(ERA) [C2I]`` with
    no polar motion and UT1 as UTC, but with the precession-nutation
    matrix ``[C2I]`` taken hourly and interpolated: within 1e-10 of
    ``c2t06a`` (under 5 mm at the geostationary radius) and about 50 times
    faster (0.12 s against 7 s for the 259 200 samples of a 30-day run at
    10 s)."""
    from datetime import timedelta

    import erfa

    from ..operations import geometry
    from ..operations.timebase import _naive
    from . import earth_orientation, time_system

    times_s = np.asarray(times_s, dtype=float)
    if not len(times_s):
        return np.zeros((0, 3, 3))
    start = _naive(epoch_utc)
    end = start + timedelta(seconds=float(end_s if end_s is not None else times_s.max()))
    if not earth_orientation.covering(earth_orientation.installed(), start, end):
        return geometry.iau_earth_dcm(epoch_utc, times_s)
    tt_s = time_system.tdb_seconds_past_j2000(epoch_utc) + times_s  # [s] TDB ~ TT past J2000
    leap = time_system.tai_minus_utc_s(epoch_utc)  # [s]
    ut1_s = tt_s - time_system.TT_MINUS_TAI_S - leap  # [s] UT1 taken as UTC, as itrs_dcm does
    first, last = float(tt_s.min()), float(tt_s.max())
    grid = np.arange(first, last + _C2I_GRID_S, _C2I_GRID_S)  # [s]
    if grid[-1] < last:
        grid = np.append(grid, last)
    c2i_grid = np.asarray(erfa.c2i06a(np.full(len(grid), 2451545.0), grid / 86400.0), dtype=float).reshape(-1, 9)
    c2i = np.column_stack([np.interp(tt_s, grid, c2i_grid[:, k]) for k in range(9)]).reshape(-1, 3, 3)
    era = np.asarray(erfa.era00(np.full(len(ut1_s), 2451545.0), ut1_s / 86400.0), dtype=float)  # [rad]
    cos, sin = np.cos(era), np.sin(era)
    r3 = np.zeros((len(era), 3, 3))
    r3[:, 0, 0], r3[:, 0, 1], r3[:, 1, 0], r3[:, 1, 1], r3[:, 2, 2] = cos, sin, -sin, cos, 1.0
    return r3 @ c2i


def to_fixed_frame(vectors_n: np.ndarray, dcm_pn: np.ndarray, positions_n: np.ndarray | None = None,
                   dcm_pn_dot: np.ndarray | None = None) -> np.ndarray:
    """Vectors (n, 3) given in N, in the rotating frame P: ``[PN] v``,
    plus ``[PN]' r`` for a velocity relative to P (``positions_n`` and the
    rate ``dcm_pn_dot`` given), which is ``-omega x r`` in P components."""
    fixed = np.einsum("nij,nj->ni", dcm_pn, np.asarray(vectors_n, dtype=float))
    if positions_n is not None and dcm_pn_dot is not None:
        fixed += np.einsum("nij,nj->ni", dcm_pn_dot, np.asarray(positions_n, dtype=float))
    return fixed


def rtn_axes(positions_n: np.ndarray, velocities_n: np.ndarray) -> np.ndarray:
    """``[HN]`` (n, 3, 3): rows R (radial out), T (along-track, N x R) and
    N (orbit normal, r x v) of the orbit frame H in N; a row is zero where
    r or r x v is zero."""
    r = np.asarray(positions_n, dtype=float)
    h = np.cross(r, np.asarray(velocities_n, dtype=float))
    radial = np.divide(r, np.linalg.norm(r, axis=1, keepdims=True), out=np.zeros_like(r),
                       where=np.linalg.norm(r, axis=1, keepdims=True) > 0.0)
    normal = np.divide(h, np.linalg.norm(h, axis=1, keepdims=True), out=np.zeros_like(h),
                       where=np.linalg.norm(h, axis=1, keepdims=True) > 0.0)
    return np.stack([radial, np.cross(normal, radial), normal], axis=1)


def in_plot_frame(series: dict, name: str, frame: str, *, epoch_utc: str | None = None,
                  central_body: str = "earth"):
    """Series ``name`` of ``series`` (``{name: TimeSeries}``, a result's)
    in plot frame ``frame``, as a new :class:`engine.results.TimeSeries`
    named by :func:`plot_frame_name`, or None when the frame does not apply:

    * ``"ecef"``: the Earth-fixed frame P of the run (Earth-centred runs
      with an epoch only). A position is turned, ``[PN] r``; a velocity is
      the velocity relative to P, ``[PN] v + [PN]' r``, which needs the
      position at the same samples; a delta-V is turned only.
    * ``"rtn"``: the components on the orbit frame H (radial, along-track,
      orbit normal) of the spacecraft whose position and velocity are
      recorded at the same samples (its state, or its state at its burns).
      A velocity is the inertial velocity in RTN components, not the
      velocity seen from the turning frame.

    Display only: what a run records and exports stays in N."""
    from .results import TimeSeries

    shown_name = plot_frame_name(name, frame)
    vector = series.get(name)
    if shown_name is None or vector is None or vector.data.ndim != 2 or vector.data.shape[1] != 3:
        return None
    prefix, _dot, leaf = name.rpartition(".")
    position = series.get(f"{prefix}.{_POSITION_OF[leaf]}")
    data = np.asarray(vector.data, dtype=float)
    if frame == "ecef":
        if central_body != "earth" or not epoch_utc:
            return None
        times = np.asarray(vector.time_s, dtype=float)
        end_s = float(times.max()) + _DCM_RATE_STEP_S if len(times) else None  # one model choice for all
        dcm = earth_fixed_dcm(epoch_utc, times, end_s)
        if leaf in _TRANSPORTED:
            if position is None or not _same_samples(position, vector):
                return None
            rate = (earth_fixed_dcm(epoch_utc, times + _DCM_RATE_STEP_S, end_s)
                    - earth_fixed_dcm(epoch_utc, times - _DCM_RATE_STEP_S, end_s)) / (2.0 * _DCM_RATE_STEP_S)
            fixed = to_fixed_frame(data, dcm, np.asarray(position.data, dtype=float), rate)
        else:
            fixed = to_fixed_frame(data, dcm)
        return TimeSeries(shown_name, vector.time_s, ("x", "y", "z"), fixed, units=vector.units)
    velocity = series.get(f"{prefix}.{_VELOCITY_OF[leaf]}")
    if (position is None or velocity is None or not _same_samples(position, vector)
            or not _same_samples(velocity, vector)):
        return None
    axes = rtn_axes(np.asarray(position.data, dtype=float), np.asarray(velocity.data, dtype=float))
    return TimeSeries(shown_name, vector.time_s, RTN_COLUMNS, np.einsum("nij,nj->ni", axes, data),
                      units=vector.units)


_PLOT_FRAME_TEXT = {
    "ecef": "P (Earth-fixed: ITRF93, or IAU_EARTH without the IERS files; a velocity is relative to P)",
    "rtn": "H (orbit frame RTN: radial, along-track, orbit normal; components of the vector in N)",
}


def plot_frame_comments(comments: list[str], name: str, shown_name: str, frame: str) -> list[str]:
    """The ``# `` lines of the CSV of a series shown in another frame:
    those of the recorded series ``name`` (``ResultSet.csv_comments``)
    named ``shown_name``, with the frame line saying the plot frame and
    that it was computed from the series in N for the plot."""
    lines = [line.replace(f"result series {name}", f"plot series {shown_name}", 1) for line in comments
             if not line.startswith("frame: ")]
    lines.append(f"frame: {_PLOT_FRAME_TEXT[frame]}, computed for the plot from {name}")
    return lines
