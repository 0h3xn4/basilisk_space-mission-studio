## Mid-step eclipse and density for rkf78 (MSE-1, MSE-2, 2026-12-20)

The Prince-Dormand thread found that the eclipse model and the
atmosphere read the spacecraft state of the start of the step. That
state is half a step behind the orbit they act on (decision LRI-2). For
rkf78 the lag is a bias, as it was for dp87. Ten days of a 700 km
Sun-synchronous orbit at a 60 s step were 338 m from dp87 at 10 s.
Burki agreed (2026-12-20) that rkf78 results may move to fix it. No
Basilisk code changes.

- **MSE-1 rkf78 reads the environment at mid-step.** rkf78 now builds
  what dp87 builds (`engine/mid_step.py`). The eclipse model, the
  atmosphere's geodetic proxy and the wind model read the state moved
  half a step forward on a Kepler orbit. The proxy also reads the
  mid-step planet orientation. The same ten days at 60 s are then 0.5 m
  from the reference, and at 10 s 0.0 m (56 m before).

  rkf78 keeps the one-step planet orientation. Its error, about
  `(omega h / 2)^4`, is negligible at the steps rkf78 is checked for.
  rkf45, RK2 and Euler stay as they were, so their results do not move:
  Burki's yes named rkf78. The golden outputs of every rkf78 template
  are recorded again.
- **MSE-2 Mid-step series are stamped half a step earlier.** Some
  modules run before the spacecraft: the eclipse, the atmosphere and the
  panels. Their series were stamped one step before their step (SIM-06).
  That was the time of the state they read. With dp87 and rkf78 that
  state is half a step on. So the series are stamped half a step before
  their step.

  At t = 0 the mid-step state is the initial state, unmoved: no step
  integrates with it. So the first sample stays at 0, and an eclipse at
  the start still starts at 0. The panels' power takes the eclipse's stamp.
  Their Sun angle comes from the start-of-step attitude, which changes
  slowly. This also fixes dp87: since it was added, its series were
  stamped a full step early. At a 600 s step its eclipse edges were
  300 s early.
- **MSE-3 The mid-step model has no random seed.** Basilisk's Monte Carlo
  Controller draws a seed for every model that has `RNGSeed`. It does so
  before the dispersions, from the same generator. A seed for the
  mid-step model would move every dispersion of the rkf78 Monte Carlo
  templates, and with them their stated outcomes. The model draws no
  random numbers, so it has no `RNGSeed`. Every Monte Carlo draw stays
  as it was, and the provenance lists no seed for it.
