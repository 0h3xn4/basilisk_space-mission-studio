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

r"""Proximity operations: one spacecraft's motion seen from another (I42-13).

Basilisk-free; works on a finished run's ``position_N`` and
``velocity_N`` series, so it needs no scenario setting and changes no
result of a run (decision PX-1). The run keeps what it always kept; the
relative states are worked out when Results › Relative Motion asks.

**The frame** is the chief's Hill frame H of ``engine.frames``
(Basilisk's ``hillFrame`` convention, Schaub and Junkins, *Analytical
Mechanics of Space Systems*, section 14.3):

* :math:`\hat o_r = r_c / |r_c|`, radial, out from the central body (R-bar);
* :math:`\hat o_h = h_c / |h_c|`, orbit normal, :math:`h_c = r_c \times v_c` (H-bar);
* :math:`\hat o_\theta = \hat o_h \times \hat o_r`, along-track (V-bar).

The deputy's position relative to the chief is
:math:`\rho_H = [HN](r_d - r_c)`, and its velocity as seen by an observer
turning with the frame is

.. math::

    \dot\rho_H = [HN](v_d - v_c) - \omega_{H/N} \times \rho_H,
    \qquad \omega_{H/N} = [0, 0, |h_c| / |r_c|^2]

(the frame's rate about the orbit normal; the small rotation about the
radial axis that a perturbed orbit adds is left out, as Basilisk's
``rv2hill`` does). For a near-circular chief and a close deputy these are
the Clohessy-Wiltshire (Hill) coordinates (Clohessy and Wiltshire 1960,
*J. Aerospace Sci.* 27(9)); the tests check both against that solution.
This module is written from those published equations, not from any
other simulator's code (42 licence rule, I42-13).

**Approach zones** (decision PX-9), view settings like the keep-out
sphere: an *approach ellipsoid* with its own semi-axis on each Hill axis
(the International Space Station's is 2 x 1 x 1 km along-track, radial
and cross-track, NASA SSP 50808), and an *approach corridor*, a cone
about one axis that a deputy inside the keep-out sphere should stay in.

**The rendezvous planner** (decision PX-10) is the textbook two-impulse
transfer of the Clohessy-Wiltshire equations (Curtis, *Orbital Mechanics
for Engineering Students*, section 7.5; Vallado, *Fundamentals of
Astrodynamics and Applications*, section 6.8): from the deputy's state at
a time, the first burn puts it on the arc that reaches a target point in
the chief's frame after the transfer time, and the second burn stops it
there. With the state transition matrix of the solution split into
:math:`\Phi_{rr}, \Phi_{rv}, \Phi_{vr}, \Phi_{vv}`:

.. math::

    \dot\rho_0^+ = \Phi_{rv}^{-1}(\rho_T - \Phi_{rr}\rho_0), \qquad
    \Delta v_1 = \dot\rho_0^+ - \dot\rho_0, \qquad
    \Delta v_2 = -(\Phi_{vr}\rho_0 + \Phi_{vv}\dot\rho_0^+)

It assumes a circular chief and a close deputy, as the equations do; the
mean motion is the chief's frame rate at the start, :math:`|h_c|/|r_c|^2`.
It plans, it doesn't fly: nothing goes into the scenario or the run.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from dataclasses import field

import numpy as np

from .results import ResultSet
from .results import TimeSeries

#: Column names of the relative position and velocity, in Hill-frame order.
AXES = ("radial", "along_track", "cross_track")
#: How the axes are labelled in the views (proximity-operations names).
AXIS_LABELS = {"radial": "R-bar (radial)", "along_track": "V-bar (along-track)",
               "cross_track": "H-bar (cross-track)"}
#: The keep-out sphere a new view starts with [m].
DEFAULT_KEEP_OUT_M = 200.0  # [m]
#: The approach ellipsoid a new view starts with: radial, along-track,
#: cross-track semi-axes [m] (the space station's, NASA SSP 50808).
DEFAULT_ELLIPSOID_M = (1000.0, 2000.0, 1000.0)  # [m]
#: The approach corridor's axes: key -> (unit vector in the Hill frame, label).
CORRIDOR_AXES: dict[str, tuple[tuple[float, float, float], str]] = {
    "-vbar": ((0.0, -1.0, 0.0), "Along-track, from behind (-V-bar)"),
    "+vbar": ((0.0, 1.0, 0.0), "Along-track, from ahead (+V-bar)"),
    "-rbar": ((-1.0, 0.0, 0.0), "Radial, from below (-R-bar)"),
    "+rbar": ((1.0, 0.0, 0.0), "Radial, from above (+R-bar)"),
}
#: The corridor's half-angle a new view starts with [deg].
DEFAULT_CORRIDOR_HALF_ANGLE_DEG = 10.0  # [deg]
_PLAN_SAMPLES = 200  # [-] points on a planned transfer's arc


class RelativeMotionError(ValueError):
    """The two spacecraft's states can't be compared (missing, no common time)."""


def hill_dcm(r_c: np.ndarray, v_c: np.ndarray) -> np.ndarray:
    """``[HN]`` at each sample, shape ``(n, 3, 3)``: rows are the Hill
    axes (radial, along-track, orbit normal) in N components. ``r_c`` and
    ``v_c`` are ``(n, 3)``."""
    r_c = np.atleast_2d(np.asarray(r_c, dtype=float))
    v_c = np.atleast_2d(np.asarray(v_c, dtype=float))
    h = _cross(r_c, v_c)
    o_r = r_c / np.linalg.norm(r_c, axis=1)[:, None]
    o_h = h / np.linalg.norm(h, axis=1)[:, None]
    o_t = _cross(o_h, o_r)
    return np.stack([o_r, o_t, o_h], axis=1)


def hill_states(r_c, v_c, r_d, v_d) -> tuple[np.ndarray, np.ndarray]:
    """The deputy's position [m] and velocity [m/s] in the chief's Hill
    frame (module docstring), each ``(n, 3)``. Inputs are inertial
    ``(n, 3)`` arrays (a single ``(3,)`` state works too)."""
    r_c = np.atleast_2d(np.asarray(r_c, dtype=float))
    v_c = np.atleast_2d(np.asarray(v_c, dtype=float))
    r_d = np.atleast_2d(np.asarray(r_d, dtype=float))
    v_d = np.atleast_2d(np.asarray(v_d, dtype=float))
    dcm = hill_dcm(r_c, v_c)
    rho = np.einsum("nij,nj->ni", dcm, r_d - r_c)
    rho_dot_n = np.einsum("nij,nj->ni", dcm, v_d - v_c)
    h = np.linalg.norm(_cross(r_c, v_c), axis=1)
    rate = h / np.einsum("ni,ni->n", r_c, r_c)  # [rad/s] the frame's rate about its z axis
    omega = np.zeros_like(rho)
    omega[:, 2] = rate
    return rho, rho_dot_n - _cross(omega, rho)


def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Row-wise cross product of two ``(n, 3)`` arrays (``np.cross`` is
    several times slower on short rows)."""
    return np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1],
                     a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2],
                     a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], axis=1)


def clohessy_wiltshire(rho0, rho_dot0, mean_motion: float, t_s) -> tuple[np.ndarray, np.ndarray]:
    """The Clohessy-Wiltshire solution: position [m] and velocity [m/s] in
    the Hill frame at times ``t_s`` [s] from ``rho0`` [m] and ``rho_dot0``
    [m/s] at t = 0, for a circular chief of ``mean_motion`` [rad/s]. Used
    to check :func:`hill_states` and as a reference in the docs."""
    x0, y0, z0 = (float(v) for v in rho0)
    vx0, vy0, vz0 = (float(v) for v in rho_dot0)
    n = float(mean_motion)
    t = np.asarray(t_s, dtype=float)
    s, c = np.sin(n * t), np.cos(n * t)
    x = (4 - 3 * c) * x0 + s / n * vx0 + 2 / n * (1 - c) * vy0
    y = 6 * (s - n * t) * x0 + y0 - 2 / n * (1 - c) * vx0 + (4 * s - 3 * n * t) / n * vy0
    z = c * z0 + s / n * vz0
    vx = 3 * n * s * x0 + c * vx0 + 2 * s * vy0
    vy = 6 * n * (c - 1) * x0 - 2 * s * vx0 + (4 * c - 3) * vy0
    vz = -n * s * z0 + c * vz0
    return np.stack([x, y, z], axis=-1), np.stack([vx, vy, vz], axis=-1)


@dataclass(frozen=True)
class ApproachEllipsoid:
    """The approach ellipsoid about the chief: a semi-axis [m] on each Hill axis."""

    radial_m: float
    along_track_m: float
    cross_track_m: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(a) and a > 0.0 for a in self.semi_axes):
            raise RelativeMotionError("Each semi-axis of the approach ellipsoid must be greater than 0 m.")

    @property
    def semi_axes(self) -> tuple[float, float, float]:
        return (float(self.radial_m), float(self.along_track_m), float(self.cross_track_m))

    def inside(self, position_H: np.ndarray) -> np.ndarray:
        """Which of the ``(n, 3)`` relative positions [m] are inside."""
        scaled = np.atleast_2d(position_H) / np.asarray(self.semi_axes)
        return np.einsum("ni,ni->n", scaled, scaled) < 1.0


@dataclass(frozen=True)
class ApproachCorridor:
    """A cone about one Hill axis (a key of :data:`CORRIDOR_AXES`) of
    ``half_angle_deg`` [deg], with its tip at the chief."""

    axis: str
    half_angle_deg: float

    def __post_init__(self) -> None:
        if self.axis not in CORRIDOR_AXES:
            raise RelativeMotionError(f"No approach corridor along {self.axis!r}.")
        if not 0.0 < self.half_angle_deg < 90.0:
            raise RelativeMotionError("The corridor's half-angle must be between 0 and 90 deg.")

    @property
    def unit(self) -> np.ndarray:
        return np.asarray(CORRIDOR_AXES[self.axis][0])

    def within(self, position_H: np.ndarray) -> np.ndarray:
        """Which of the ``(n, 3)`` relative positions [m] are inside the cone
        (the chief's own position counts as inside)."""
        rho = np.atleast_2d(position_H)
        rng = np.linalg.norm(rho, axis=1)
        along = rho @ self.unit
        return along >= rng * math.cos(math.radians(self.half_angle_deg))


@dataclass
class TransferPlan:
    """A two-impulse rendezvous (module docstring): burns [m/s] in the
    chief's Hill frame (radial, along-track, cross-track) and the arc."""

    start_s: float  # [s] since the epoch
    transfer_s: float  # [s]
    target_H: np.ndarray  # (3,) [m]
    first_burn_H: np.ndarray  # (3,) [m/s]
    second_burn_H: np.ndarray  # (3,) [m/s]
    mean_motion: float  # [rad/s]
    time_s: np.ndarray  # (k,) [s] since the epoch, along the arc
    position_H: np.ndarray  # (k, 3) [m]

    @property
    def total_delta_v(self) -> float:
        return float(np.linalg.norm(self.first_burn_H) + np.linalg.norm(self.second_burn_H))  # [m/s]


def _cw_blocks(n: float, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``Phi_rr, Phi_rv, Phi_vr, Phi_vv`` of the Clohessy-Wiltshire solution
    after ``t`` [s] (the same equations as :func:`clohessy_wiltshire`)."""
    s, c = math.sin(n * t), math.cos(n * t)
    rr = np.array([[4 - 3 * c, 0, 0], [6 * (s - n * t), 1, 0], [0, 0, c]])
    rv = np.array([[s / n, 2 * (1 - c) / n, 0], [-2 * (1 - c) / n, (4 * s - 3 * n * t) / n, 0], [0, 0, s / n]])
    vr = np.array([[3 * n * s, 0, 0], [6 * n * (c - 1), 0, 0], [0, 0, -n * s]])
    vv = np.array([[c, 2 * s, 0], [-2 * s, 4 * c - 3, 0], [0, 0, c]])
    return rr, rv, vr, vv


def plan_two_impulse(rho0, rho_dot0, target_H, mean_motion: float, transfer_s: float,
                     start_s: float = 0.0) -> TransferPlan:
    """The two-impulse transfer from ``rho0`` [m], ``rho_dot0`` [m/s] to
    ``target_H`` [m], stopping there, in ``transfer_s`` [s] (module
    docstring). Raises :class:`RelativeMotionError` where the burns are not
    defined: a transfer of a whole number of orbits (in the orbit plane) or
    of half orbits that has to move the cross-track position."""
    rho0, rho_dot0, target = (np.asarray(v, dtype=float).reshape(3) for v in (rho0, rho_dot0, target_H))
    n, t = float(mean_motion), float(transfer_s)
    if not (math.isfinite(n) and n > 0.0):
        raise RelativeMotionError("The chief's orbit has no mean motion to plan with.")
    if not (math.isfinite(t) and t > 0.0):
        raise RelativeMotionError("The transfer time must be greater than 0 s.")
    rr, rv, vr, vv = _cw_blocks(n, t)
    aim = target - rr @ rho0
    in_plane = rv[:2, :2]
    if abs(np.linalg.det(in_plane)) * n * n < 1e-6:
        raise RelativeMotionError("A transfer of a whole number of orbits can't be planned with two burns: "
                                  "pick another transfer time.")
    v_plus = np.empty(3)
    v_plus[:2] = np.linalg.solve(in_plane, aim[:2])
    if abs(rv[2, 2]) * n > 1e-9:
        v_plus[2] = aim[2] / rv[2, 2]
    elif abs(aim[2]) < 1e-6:  # [m] half orbits bring the cross-track motion back by themselves
        v_plus[2] = rho_dot0[2]
    else:
        raise RelativeMotionError("A transfer of a whole number of half orbits can't change the cross-track "
                                  "position: pick another transfer time.")
    arrival = vr @ rho0 + vv @ v_plus
    arc_t = np.linspace(0.0, t, _PLAN_SAMPLES)
    arc, _velocity = clohessy_wiltshire(rho0, v_plus, n, arc_t)
    return TransferPlan(float(start_s), t, target, v_plus - rho_dot0, -arrival, n, float(start_s) + arc_t, arc)


@dataclass
class KeepOutPass:
    """One stay of the deputy inside the keep-out sphere: first and last
    sample inside [s], and the least range in it [m]."""

    start_s: float
    end_s: float
    min_range_m: float


@dataclass
class RelativeMotion:
    """The deputy seen from the chief over a run (module docstring)."""

    chief: str
    deputy: str
    time_s: np.ndarray  # (n,) [s] since the scenario epoch
    position_H: np.ndarray  # (n, 3) [m] radial, along-track, cross-track
    velocity_H: np.ndarray  # (n, 3) [m/s] seen in the turning frame
    resampled: bool = False  # the deputy's samples were interpolated onto the chief's times
    notes: list[str] = field(default_factory=list)
    frame_rate: np.ndarray | None = None  # (n,) [rad/s] the Hill frame's rate, |h_c| / |r_c|^2

    @property
    def range_m(self) -> np.ndarray:
        return np.linalg.norm(self.position_H, axis=1)

    @property
    def range_rate_mps(self) -> np.ndarray:
        """d|rho|/dt [m/s]: negative while the deputy closes in."""
        rng = self.range_m
        with np.errstate(invalid="ignore", divide="ignore"):
            rate = np.einsum("ni,ni->n", self.position_H, self.velocity_H) / rng
        return np.where(rng > 0.0, rate, 0.0)

    def closest_approach(self) -> tuple[float, float]:
        """(time [s], range [m]) of the least range sampled."""
        rng = self.range_m
        index = int(np.argmin(rng))
        return float(self.time_s[index]), float(rng[index])

    def keep_out_passes(self, radius_m: float) -> list[KeepOutPass]:
        """Each run of samples inside the sphere of ``radius_m`` [m]."""
        return self._passes(self.range_m < radius_m)

    def ellipsoid_passes(self, ellipsoid: ApproachEllipsoid) -> list[KeepOutPass]:
        """Each run of samples inside the approach ellipsoid."""
        return self._passes(ellipsoid.inside(self.position_H))

    def corridor_violations(self, radius_m: float, corridor: ApproachCorridor) -> list[KeepOutPass]:
        """Each run of samples inside the keep-out sphere of ``radius_m`` [m]
        but outside the approach corridor (decision PX-9)."""
        return self._passes((self.range_m < radius_m) & ~corridor.within(self.position_H))

    def _passes(self, inside: np.ndarray) -> list[KeepOutPass]:
        rng = self.range_m
        passes: list[KeepOutPass] = []
        if not inside.any():
            return passes
        edges = np.diff(np.concatenate([[0], inside.astype(np.int8), [0]]))
        for start, stop in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True):
            passes.append(KeepOutPass(float(self.time_s[start]), float(self.time_s[stop - 1]),
                                      float(rng[start:stop].min())))
        return passes

    def summary(self, keep_out_m: float, ellipsoid: ApproachEllipsoid | None = None,
                corridor: ApproachCorridor | None = None) -> list[tuple[str, float, str]]:
        """The headline values, ``(name, value, unit)``, in SI units; the
        approach ellipsoid's and the corridor's rows only when given."""
        t_min, r_min = self.closest_approach()
        rng = self.range_m
        passes = self.keep_out_passes(keep_out_m)
        span = np.ptp(self.position_H, axis=0) if len(self.time_s) else np.zeros(3)
        rows = [
            ("Closest approach", r_min, "m"),
            ("Closest approach at", t_min, "s"),
            ("Greatest range", float(rng.max()), "m"),
            ("Range at the end", float(rng[-1]), "m"),
            ("Radial span", float(span[0]), "m"),
            ("Along-track span", float(span[1]), "m"),
            ("Cross-track span", float(span[2]), "m"),
            ("Keep-out entries", float(len(passes)), "-"),
            ("Time inside keep-out", _time_in(passes), "s"),
        ]
        if ellipsoid is not None:
            inside = self.ellipsoid_passes(ellipsoid)
            rows += [("Approach ellipsoid entries", float(len(inside)), "-"),
                     ("Time inside approach ellipsoid", _time_in(inside), "s")]
        if corridor is not None:
            outside = self.corridor_violations(keep_out_m, corridor)
            rows += [("Corridor violations", float(len(outside)), "-"),
                     ("Time outside the corridor", _time_in(outside), "s")]
        return rows

    def plan_rendezvous(self, start_s: float, transfer_s: float, target_H) -> TransferPlan:
        """The two-impulse transfer (:func:`plan_two_impulse`) from the
        deputy's state at ``start_s`` [s] (linear between samples) to
        ``target_H`` [m] in ``transfer_s`` [s]."""
        if self.frame_rate is None:
            raise RelativeMotionError("This relative motion has no frame rate to plan with.")
        t0 = float(np.clip(start_s, self.time_s[0], self.time_s[-1]))
        velocity = np.array([np.interp(t0, self.time_s, self.velocity_H[:, k]) for k in range(3)])
        rate = float(np.interp(t0, self.time_s, self.frame_rate))
        return plan_two_impulse(self.at(t0), velocity, target_H, rate, transfer_s, t0)

    def series(self) -> list[TimeSeries]:
        """The relative states as series (for a CSV export or a plot);
        never added to the run's results (decision PX-1)."""
        prefix = f"relative.{self.chief}.{self.deputy}"
        return [
            TimeSeries(f"{prefix}.position_H", self.time_s, AXES, self.position_H, units="m"),
            TimeSeries(f"{prefix}.velocity_H", self.time_s, AXES, self.velocity_H, units="m/s"),
            TimeSeries(f"{prefix}.range", self.time_s, ("range",), self.range_m[:, None], units="m"),
            TimeSeries(f"{prefix}.range_rate", self.time_s, ("range_rate",), self.range_rate_mps[:, None],
                       units="m/s"),
        ]

    def write_csv(self, path, comments=()) -> None:
        """One CSV of the pair: ``time_s``, the position [m] and velocity
        [m/s] in the chief's Hill frame, range [m] and range rate [m/s],
        after ``# `` lines saying what the file holds and each of
        ``comments`` (the run's epoch)."""
        header_lines = [
            f"SpaceMissionStudio relative motion of {self.deputy} seen from {self.chief}",
            f"frame: Hill frame H of {self.chief} (x radial out, y along-track, z orbit normal); "
            "velocity as seen in the turning frame",
            *comments,
        ]
        if self.resampled:
            header_lines.append(self.notes[0] if self.notes else "deputy interpolated onto the chief's times")
        columns = (["time_s"] + [f"{axis}_m" for axis in AXES] + [f"{axis}_rate_mps" for axis in AXES]
                   + ["range_m", "range_rate_mps"])
        data = np.column_stack([self.time_s, self.position_H, self.velocity_H, self.range_m, self.range_rate_mps])
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            for line in header_lines:
                handle.write("# " + line.encode("ascii", "replace").decode("ascii") + "\n")
            handle.write(",".join(columns) + "\n")
            np.savetxt(handle, data, delimiter=",", fmt="%.17g")

    def at(self, time_s: float) -> np.ndarray:
        """The relative position [m] at ``time_s`` [s], linear between samples."""
        return np.array([np.interp(time_s, self.time_s, self.position_H[:, k]) for k in range(3)])


def spacecraft_with_states(result: ResultSet | None) -> list[str]:
    """The spacecraft of ``result`` with inertial position and velocity, in
    the order the run recorded them."""
    if result is None:
        return []
    names = []
    for key in result.series:
        if key.endswith(".position_N"):
            name = key[: -len(".position_N")]
            if f"{name}.velocity_N" in result.series and "." not in name and not key.startswith("ephemeris."):
                names.append(name)
    return list(dict.fromkeys(names))


def relative_motion(result: ResultSet, chief: str, deputy: str) -> RelativeMotion:
    """The deputy's motion in the chief's Hill frame over the run.

    Where both spacecraft were recorded at the same times (the usual case,
    one record interval per run), the samples are used as they are.
    Otherwise the deputy's states are interpolated linearly onto the
    chief's times where both exist, and the result says so."""
    if chief == deputy:
        raise RelativeMotionError("Pick two different spacecraft.")
    series = result.series
    for name in (chief, deputy):
        for leaf in ("position_N", "velocity_N"):
            if f"{name}.{leaf}" not in series:
                raise RelativeMotionError(f"The run has no {leaf} for {name!r}.")
    tc, rc, vc = _state(series, chief)
    td, rd, vd = _state(series, deputy)
    resampled = False
    notes: list[str] = []
    if tc.shape != td.shape or not np.array_equal(tc, td):
        lo, hi = max(tc[0], td[0]), min(tc[-1], td[-1])
        keep = (tc >= lo) & (tc <= hi)
        if keep.sum() < 2:
            raise RelativeMotionError(f"{chief!r} and {deputy!r} were not recorded at common times.")
        tc, rc, vc = tc[keep], rc[keep], vc[keep]
        rd = np.stack([np.interp(tc, td, rd[:, k]) for k in range(3)], axis=1)
        vd = np.stack([np.interp(tc, td, vd[:, k]) for k in range(3)], axis=1)
        resampled = True
        notes.append(f"{deputy} was recorded at other times than {chief}: its states are interpolated linearly "
                     "onto the chief's samples, so ranges between samples are approximate.")
    if len(tc) == 0:
        raise RelativeMotionError("The run recorded no states.")
    rho, rho_dot = hill_states(rc, vc, rd, vd)
    rate = np.linalg.norm(_cross(rc, vc), axis=1) / np.einsum("ni,ni->n", rc, rc)  # [rad/s]
    return RelativeMotion(chief, deputy, tc, rho, rho_dot, resampled, notes, rate)


def _time_in(passes: list[KeepOutPass]) -> float:
    return float(sum(p.end_s - p.start_s for p in passes))  # [s]


def pair_range(result: ResultSet, first: str, second: str) -> tuple[np.ndarray, np.ndarray]:
    """(the times of ``first``'s position series [s], the distance between
    the two spacecraft there [m]): the range of the Hill frame, which a
    rotation doesn't change, from the inertial positions alone. Where
    ``second`` was recorded at other times its position is interpolated
    linearly; outside its record the range is NaN."""
    a = result.series[f"{first}.position_N"]
    b = result.series[f"{second}.position_N"]
    t = np.asarray(a.time_s, dtype=float)
    ra = np.asarray(a.data, dtype=float)
    tb = np.asarray(b.time_s, dtype=float)
    rb = np.asarray(b.data, dtype=float)
    if tb.shape != t.shape or not np.array_equal(tb, t):
        rb = np.stack([np.interp(t, tb, rb[:, k], left=np.nan, right=np.nan) for k in range(3)], axis=1)
    return t, np.linalg.norm(rb[:, :3] - ra[:, :3], axis=1)


def _state(series: dict, name: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    position = series[f"{name}.position_N"]
    velocity = series[f"{name}.velocity_N"]
    if position.time_s.shape != velocity.time_s.shape:
        raise RelativeMotionError(f"{name!r}: position and velocity have different samples.")
    order = np.argsort(position.time_s, kind="stable")
    t = position.time_s[order]
    r, v = position.data[order], velocity.data[order]
    _unique, first = np.unique(t, return_index=True)  # a mission sequence may log a time twice
    return t[first], r[first], v[first]
