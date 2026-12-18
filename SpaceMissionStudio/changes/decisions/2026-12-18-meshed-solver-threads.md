## TM-10 The meshed solver stays off the BLAS thread pool (2026-12-18)

**Context.** After the meshed templates (TM-07) the Linux test shard
that runs the golden outputs went from 24-38 min to past the 90 min
limit. The thermal analyses of templates 33, 34 and 48 stalled in
`np.linalg.inv` inside `Preconditioner.inverse_for`. Measured: one
186-node inverse 2.5 ms alone and 0.7 s with three other solves running;
template 48's first case 8-12 s alone and 57 s with four side by side.
numpy's OpenBLAS runs LAPACK and matrix products on its own threads, and
those threads wait on one another when the processors are shared.

**Decision.** `thermal.sparse` makes the kept inverse by Gauss-Jordan
elimination in numpy's own loops (`spd_inverse`, about 8 ms for 186
nodes, no pivoting because the matrix is positive definite), applies it
with `np.einsum` instead of `@`, and takes norms as `sqrt(r @ r)` (the
same value as `np.linalg.norm`, a vector product stays single-threaded).
No thread setting is changed (numpy has no call for it, and the app
should not change how other code uses BLAS).

**Consequences.** The same case takes about 12 s with four side by side.
Solutions differ from before by 2e-11 K at most (the preconditioner
changes the rounding, not the tolerance); the golden outputs are
unchanged. `tests/test_thermal_mesh.py` makes a kept inverse with
`np.linalg` switched off.

**Rationale.** The cause was the thread pool, not the algorithm: the
same solve single-threaded was as fast as before. A long-test tier for
the meshed templates would have hidden the slowdown that users also
see when the app runs a Monte Carlo batch or other programs.
