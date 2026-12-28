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
"""How far apart the same spacecraft is in two runs (GMAT review GM-08,
decisions TD-1 to TD-6): run ``b``'s position and velocity less run
``a``'s, on the radial, along-track and cross-track axes of the orbit in
run ``a``, over the time both runs have. Results › Compare › Trajectory
and ``compare --trajectory`` show it. An ephemeris opened as a run
(``engine.external_run``) compares in the same way.

* **The times** are run ``a``'s samples. They are matched by date: two runs
  with different epochs compare where they overlap.
* **The axes:** radial away from the central body, cross-track along the
  angular momentum, along-track completing them (near the velocity).
* **The velocity difference** is the inertial one, on these axes. It is not
  the rate of the position difference, which also turns with the axes.
* **Other sample times:** run ``b``'s states are interpolated with its four
  nearest samples (Hermite, degree 7, position and velocity). A burn
  between them blurs over these samples.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .relative_motion import RelativeMotionError, _state, hill_dcm, spacecraft_with_states
from .time_system import tdb_seconds_between

AXES = ("Radial", "Along-track", "Cross-track")
_WINDOW = 4  # [-] samples an interpolated state is made of
_SAME_TIME_S = 1e-6  # [s] sample times this close are the same


class TrajectoryDifferenceError(ValueError):
    """The two runs' trajectories cannot be compared; the message says why."""


@dataclass(frozen=True)
class Figures:
    """One axis, or the total: the largest (with its sign), the root mean square and the last."""

    largest: float
    rms: float
    last: float


@dataclass
class TrajectoryDifference:
    """Run ``b`` less run ``a`` (module docstring): ``time_s`` (n,) [s]
    since run ``a``'s epoch, ``position_m`` and ``velocity_m_s`` (n, 3) on
    :data:`AXES`."""

    spacecraft: str  # in run a
    other: str  # in run b
    time_s: np.ndarray
    position_m: np.ndarray
    velocity_m_s: np.ndarray
    interpolated: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def distance_m(self) -> np.ndarray:
        return np.linalg.norm(self.position_m, axis=1)

    @property
    def speed_m_s(self) -> np.ndarray:
        return np.linalg.norm(self.velocity_m_s, axis=1)

    def figures(self, quantity: str = "position") -> list[Figures]:
        """Of each of :data:`AXES`, then of the distance (``quantity`` "velocity": of the speed)."""
        data, total = ((self.position_m, self.distance_m) if quantity == "position"
                       else (self.velocity_m_s, self.speed_m_s))
        found = []
        for values in (*data.T, total):
            largest = float(values[int(np.argmax(np.abs(values)))])
            found.append(Figures(largest, float(np.sqrt(np.mean(values ** 2))), float(values[-1])))
        return found


def pairs(a_result, b_result) -> list[tuple[str, str]]:
    """The spacecraft to compare, ``(in a, in b)``: those of the same name,
    or the only one of each run whatever it is called."""
    a, b = spacecraft_with_states(a_result), spacecraft_with_states(b_result)
    if len(a) == 1 and len(b) == 1:
        return [(a[0], b[0])]
    return [(name, name) for name in a if name in b]


def difference(a_scenario: dict, a_result, b_scenario: dict, b_result, spacecraft: str,
               other: str | None = None) -> TrajectoryDifference:
    """``other`` in run ``b`` (default: the same name) less ``spacecraft``
    in run ``a``. The scenarios as they ran (``Scenario.to_dict()``): their
    epochs and central bodies."""
    other = other or spacecraft
    bodies = [str((scenario.get("gravity") or {}).get("central_body", "earth")) for scenario in (a_scenario, b_scenario)]
    if bodies[0] != bodies[1]:
        raise TrajectoryDifferenceError(f"the runs have other central bodies: {bodies[0]} and {bodies[1]}")
    try:
        ta, ra, va = _state(a_result.series, spacecraft)
        tb, rb, vb = _state(b_result.series, other)
    except KeyError as exc:
        raise TrajectoryDifferenceError(f"a run has no states of {str(exc).strip(chr(39)).partition('.')[0]}") from exc
    except RelativeMotionError as exc:
        raise TrajectoryDifferenceError(str(exc)) from exc
    epochs = [scenario.get("epoch_utc") for scenario in (a_scenario, b_scenario)]
    if all(epochs) and epochs[0] != epochs[1]:
        tb = tb + tdb_seconds_between(*epochs)  # [s] on run a's clock
    if not len(ta) or not len(tb):
        raise TrajectoryDifferenceError("a run recorded no states")
    keep = (ta >= tb[0] - _SAME_TIME_S) & (ta <= tb[-1] + _SAME_TIME_S)
    if not keep.any():
        raise TrajectoryDifferenceError("the runs have no time in common")
    notes = []
    if not keep.all():
        notes.append(f"Compared over the time both runs have: {ta[keep][0] / 3600.0:.3f} h to "
                     f"{ta[keep][-1] / 3600.0:.3f} h after the start of the base run.")
    ta, ra, va = ta[keep], ra[keep], va[keep]
    nearest = np.clip(np.searchsorted(tb, ta), 1, max(len(tb) - 1, 1)) if len(tb) > 1 else np.zeros(len(ta), dtype=int)
    if len(tb) > 1:
        nearest = nearest - (np.abs(tb[nearest - 1] - ta) <= np.abs(tb[nearest] - ta))
    interpolated = bool(np.any(np.abs(tb[nearest] - ta) > _SAME_TIME_S))
    if interpolated:
        rb, vb = hermite_states(ta, tb, rb, vb)
        notes.append("The runs have different sample times: the other run is interpolated between its samples.")
    else:
        rb, vb = rb[nearest], vb[nearest]
    dcm = hill_dcm(ra, va)
    return TrajectoryDifference(spacecraft, other, ta, np.einsum("nij,nj->ni", dcm, rb - ra),
                                np.einsum("nij,nj->ni", dcm, vb - va), interpolated, notes)


def recorded_states(result, spacecraft: str, body: str) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """``(times [s], positions [m], velocities [m/s])`` of ``spacecraft``
    about ``body``, each time once; None where the run did not record them."""
    position, velocity = (result.series.get(f"{spacecraft}.{part}") for part in ("position_N", "velocity_N"))
    if position is None or velocity is None or not len(position.time_s):
        return None
    times, keep = np.unique(np.asarray(position.time_s, dtype=float), return_index=True)
    r = np.asarray(position.data, dtype=float)[keep]
    v = np.column_stack([np.interp(times, velocity.time_s, velocity.data[:, k]) for k in range(3)])
    centre = result.series.get(f"ephemeris.{body}.position_N")
    if centre is not None:
        r = r - np.column_stack([np.interp(times, centre.time_s, centre.data[:, k]) for k in range(3)])
    return times, r, v


def hermite_states(t: np.ndarray, ts: np.ndarray, r: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The states at ``t`` from the samples ``(ts, r, v)``: the polynomial
    through the position and the velocity of the :data:`_WINDOW` nearest."""
    size = min(_WINDOW, len(ts))
    first = np.clip(np.searchsorted(ts, t) - size // 2, 0, len(ts) - size)
    index = first[:, None] + np.arange(size)
    middle = ts[index].mean(axis=1, keepdims=True)
    scale = np.maximum(ts[index[:, -1]] - ts[index[:, 0]], 1e-9)[:, None]  # [s] the nodes on about -0.5 to 0.5
    nodes, x = (ts[index] - middle) / scale, (t[:, None] - middle) / scale
    position, velocity = np.zeros((len(t), 3)), np.zeros((len(t), 3))
    for j in range(size):
        value, slope, slope_at_node = np.ones(len(t)), np.zeros(len(t)), np.zeros(len(t))
        for k in range(size):
            if k == j:
                continue
            gap = nodes[:, j] - nodes[:, k]
            factor = (x[:, 0] - nodes[:, k]) / gap
            slope = slope * factor + value / gap
            value = value * factor
            slope_at_node += 1.0 / gap
        d = x[:, 0] - nodes[:, j]
        # The two Hermite basis functions of node j and their derivatives.
        h, dh = (1.0 - 2.0 * slope_at_node * d) * value ** 2, (-2.0 * slope_at_node * value ** 2
                                                               + (1.0 - 2.0 * slope_at_node * d) * 2.0 * value * slope)
        g, dg = d * value ** 2, value ** 2 + 2.0 * d * value * slope
        r_j, v_j = r[index[:, j]], v[index[:, j]] * scale
        position += h[:, None] * r_j + g[:, None] * v_j
        velocity += (dh[:, None] * r_j + dg[:, None] * v_j) / scale
    return position, velocity


HEADERS = ("Quantity", "Unit", "Largest", "RMS", "At the end")


def rows(found: TrajectoryDifference) -> list[tuple[str, ...]]:
    """``found`` under :data:`HEADERS`: each axis and the total, of the
    position (in km from 10 km up) and of the velocity."""
    out = []
    for quantity, total, unit in (("position", "Distance", "m"), ("velocity", "Speed", "m/s")):
        figures = found.figures(quantity)
        factor, decimals = (1.0, 3) if quantity == "position" else (1.0, 5)
        if quantity == "position" and abs(figures[-1].largest) >= 1e4:  # [m]
            factor, unit, decimals = 1e-3, "km", 4
        for name, figure in zip((*AXES, total), figures):
            label = f"{name} {quantity}" if name in AXES else name
            out.append((label, unit, *(f"{round(value * factor, decimals) + 0.0:,.{decimals}f}"  # + 0.0: no "-0.000"
                                       for value in (figure.largest, figure.rms, figure.last))))
    return out


def csv_text(found: TrajectoryDifference) -> str:
    """The difference over time as CSV, in SI units."""
    lines = [f"# {found.other} in the other run less {found.spacecraft} in the base run, on the base orbit's axes; "
             "time_s: seconds since the base run's epoch",
             "time_s,radial_m,along_track_m,cross_track_m,distance_m,radial_m_s,along_track_m_s,cross_track_m_s,speed_m_s"]
    table = np.column_stack([found.time_s, found.position_m, found.distance_m, found.velocity_m_s, found.speed_m_s])
    lines += [",".join(f"{value:.9g}" for value in row) for row in table]
    return "\n".join(lines) + "\n"
