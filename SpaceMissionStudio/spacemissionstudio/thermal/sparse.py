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
"""The linear algebra of a meshed thermal network (decision TM-03), numpy
only: a network of thousands of elements has a few neighbours per node,
so its matrices are kept as lists of links ``(i, j, g)`` instead of dense
``n x n`` arrays.

Each Newton step of the solver solves ``(D + L) delta = b``: ``D`` a
diagonal (heat capacity over the step, ``4 eps sigma A T^3``), ``L`` the
weighted graph Laplacian of the conductors, the heat pipes and the
radiative links. A radiative link enters with its secant conductance
``h = sigma eA (T_i^2 + T_j^2)(T_i + T_j)``, so that ``L`` stays
symmetric: then ``D + L`` is symmetric positive definite and the
conjugate gradient method with a Jacobi (diagonal) preconditioner solves
it. The secant is exact for the flow (``h (T_j - T_i)`` is the link's
heat) and close to the true derivative near the solution, so Newton still
converges; the solver checks it does.
"""

from __future__ import annotations

import numpy as np

#: Relative residual at which the conjugate gradients stop.
TOLERANCE = 1.0e-11
#: Most conjugate-gradient iterations, as a multiple of the square root of the size (and at least 2000).
MAX_ITERATIONS_FACTOR = 60


class SparseSolveError(RuntimeError):
    """The linear solve did not converge."""


def flow_in(i: np.ndarray, j: np.ndarray, g: np.ndarray, x: np.ndarray) -> np.ndarray:
    """``K x``: the net heat [W] into each node through links ``g`` [W/K]
    between ``i`` and ``j`` at temperatures ``x`` (positive from j to i)."""
    flow = g * (x[j] - x[i])
    m = len(x)
    return np.bincount(i, flow, minlength=m) - np.bincount(j, flow, minlength=m)


def solve_spd(diagonal: np.ndarray, i: np.ndarray, j: np.ndarray, g: np.ndarray, rhs: np.ndarray) -> np.ndarray:
    """``x`` with ``(diag(diagonal) + L) x = rhs``, ``L`` the Laplacian of
    links ``g`` >= 0 between ``i`` and ``j`` (module docstring). Raises
    :class:`SparseSolveError` when it does not converge (a part of the
    network with no capacity and no path to space)."""
    m = len(rhs)
    degree = np.bincount(i, g, minlength=m) + np.bincount(j, g, minlength=m)
    precondition = diagonal + degree
    if np.any(precondition <= 0.0):
        raise SparseSolveError("a node has no capacity, no emission and no link")
    inverse = 1.0 / precondition

    def apply(x: np.ndarray) -> np.ndarray:
        return diagonal * x - flow_in(i, j, g, x)

    x = rhs * inverse
    r = rhs - apply(x)
    z = r * inverse
    p = z.copy()
    rz = float(r @ z)
    norm_b = float(np.linalg.norm(rhs))
    if norm_b == 0.0:
        return np.zeros(m)
    limit = max(2000, int(MAX_ITERATIONS_FACTOR * np.sqrt(m)))
    for _ in range(limit):
        if float(np.linalg.norm(r)) <= TOLERANCE * norm_b:
            return x
        q = apply(p)
        pq = float(p @ q)
        if pq <= 0.0:
            raise SparseSolveError("the network matrix is not positive definite")
        alpha = rz / pq
        x += alpha * p
        r -= alpha * q
        z = r * inverse
        rz_new = float(r @ z)
        p = z + (rz_new / rz) * p
        rz = rz_new
    if float(np.linalg.norm(r)) <= 1.0e3 * TOLERANCE * norm_b:
        return x
    raise SparseSolveError(f"the conjugate gradients did not converge in {limit} iterations")


def secant_radiation(i: np.ndarray, j: np.ndarray, ea: np.ndarray, sigma: float,
                     t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(heat into each node [W], secant conductances [W/K])`` of
    radiative links ``ea`` [m^2] at temperatures ``t`` [K]."""
    ti, tj = t[i], t[j]
    h = sigma * ea * (ti * ti + tj * tj) * (ti + tj)
    return flow_in(i, j, h, t), h
