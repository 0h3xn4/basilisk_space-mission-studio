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

No step calls into BLAS or LAPACK with a matrix (``@`` on a matrix,
``np.linalg.inv``): numpy's OpenBLAS runs those on its own thread pool,
and when other processes keep the processors busy (a parallel test run,
a Monte Carlo batch) its threads wait on one another, so one 186-node
inverse took 0.7 s instead of 2.5 ms and template 48's analysis took
five times as long. The preconditioner's inverse is made by Gauss-Jordan
elimination in numpy's own loops and applied with ``np.einsum``.
"""

from __future__ import annotations

import math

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


def solve_spd(diagonal: np.ndarray, i: np.ndarray, j: np.ndarray, g: np.ndarray, rhs: np.ndarray,
              preconditioner: "Preconditioner | None" = None) -> np.ndarray:
    """``x`` with ``(diag(diagonal) + L) x = rhs``, ``L`` the Laplacian of
    links ``g`` >= 0 between ``i`` and ``j`` (module docstring), by
    conjugate gradients preconditioned with ``preconditioner`` (a kept
    inverse of a recent matrix) or the diagonal. Raises
    :class:`SparseSolveError` when it does not converge (a part of the
    network with no capacity and no path to space)."""
    m = len(rhs)
    degree = np.bincount(i, g, minlength=m) + np.bincount(j, g, minlength=m)
    jacobi = diagonal + degree
    if np.any(jacobi <= 0.0):
        raise SparseSolveError("a node has no capacity, no emission and no link")
    norm_b = math.sqrt(float(rhs @ rhs))  # np.linalg.norm's value, without its overhead
    if norm_b == 0.0:
        return np.zeros(m)
    if preconditioner is not None and preconditioner.usable(m):
        inverse = preconditioner.inverse_for(diagonal, i, j, g)

        def precondition(r: np.ndarray) -> np.ndarray:
            return np.einsum("ij,j->i", inverse, r)  # not BLAS: no thread pool (module docstring)
    else:
        preconditioner = None
        scale = 1.0 / jacobi

        def precondition(r: np.ndarray) -> np.ndarray:
            return r * scale

    def apply(x: np.ndarray) -> np.ndarray:
        return diagonal * x - flow_in(i, j, g, x)

    x = precondition(rhs)
    r = rhs - apply(x)
    z = precondition(r)
    p = z.copy()
    rz = float(r @ z)
    limit = max(2000, int(MAX_ITERATIONS_FACTOR * np.sqrt(m)))
    for count in range(limit):
        if math.sqrt(float(r @ r)) <= TOLERANCE * norm_b:
            if preconditioner is not None:
                preconditioner.used(count)
            return x
        q = apply(p)
        pq = float(p @ q)
        if pq <= 0.0:
            raise SparseSolveError("the network matrix is not positive definite")
        alpha = rz / pq
        x += alpha * p
        r -= alpha * q
        z = precondition(r)
        rz_new = float(r @ z)
        p = z + (rz_new / rz) * p
        rz = rz_new
    if math.sqrt(float(r @ r)) <= 1.0e3 * TOLERANCE * norm_b:
        return x
    raise SparseSolveError(f"the conjugate gradients did not converge in {limit} iterations")


class Preconditioner:
    """The inverse of a recent ``D + L``, kept from solve to solve: the
    matrix of a time step differs little from the last one's (the heat
    capacity over the step is the same, the ``T^3`` terms move slowly), so
    with it the conjugate gradients take a few iterations instead of tens.
    It is made again when they need more than :data:`REFRESH_ITERATIONS`.
    Only for networks up to :data:`DENSE_LIMIT` nodes: its inverse is
    dense, and above about 300 nodes its product costs more than the
    diagonal's extra iterations (template 33's 578 nodes: 12 s against
    5.8 s a case; template 48's 186: 10.5 s against 21 s). Any symmetric positive definite
    preconditioner gives the same solution to the tolerance."""

    DENSE_LIMIT = 300
    REFRESH_ITERATIONS = 6

    def __init__(self):
        self.inverse: np.ndarray | None = None
        self.stale = True

    def usable(self, m: int) -> bool:
        return m <= self.DENSE_LIMIT

    def inverse_for(self, diagonal, i, j, g) -> np.ndarray:
        m = len(diagonal)
        if self.stale or self.inverse is None or self.inverse.shape[0] != m:
            matrix = np.diag(np.asarray(diagonal, dtype=float))
            np.add.at(matrix, (i, i), g)
            np.add.at(matrix, (j, j), g)
            np.add.at(matrix, (i, j), -g)
            np.add.at(matrix, (j, i), -g)
            self.inverse = spd_inverse(matrix)
            self.inverse = 0.5 * (self.inverse + self.inverse.T)  # symmetric to rounding
            self.stale = False
        return self.inverse

    def used(self, iterations: int) -> None:
        if iterations > self.REFRESH_ITERATIONS:
            self.stale = True


def spd_inverse(matrix: np.ndarray) -> np.ndarray:
    """The inverse of a symmetric positive definite ``matrix`` by
    Gauss-Jordan elimination without pivoting (a positive definite matrix
    needs none), in numpy's own loops instead of LAPACK's thread pool
    (module docstring): about 8 ms for 186 nodes."""
    a = np.array(matrix, dtype=float)
    for k in range(a.shape[0]):
        pivot = 1.0 / a[k, k]
        row = a[k] * pivot
        column = a[:, k].copy()
        a -= np.multiply.outer(column, row)
        a[k] = row
        a[:, k] = -column * pivot
        a[k, k] = pivot
    return a


def secant_radiation(i: np.ndarray, j: np.ndarray, ea: np.ndarray, sigma: float,
                     t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(heat into each node [W], secant conductances [W/K])`` of
    radiative links ``ea`` [m^2] at temperatures ``t`` [K]."""
    ti, tj = t[i], t[j]
    h = sigma * ea * (ti * ti + tj * tj) * (ti + tj)
    return flow_in(i, j, h, t), h
