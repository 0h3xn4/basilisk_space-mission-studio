## Prince-Dormand 8(7) integrator for long orbit-only runs (LRI-1 to LRI-6, 2026-12-20)

Burki asked (2026-12-19) for an integrator that runs orbit-only
simulations of up to ten years in reasonable time, and picked a
high-order variable-step integrator such as Dormand-Prince 8(7) or a
multistep method. Mean-element propagation was not picked. Splitting
the attitude from the orbit was rejected and is not built.

- **LRI-1 Prince-Dormand 8(7) on Basilisk's generic class.** Basilisk
  2.12 ships `svIntegratorAdaptiveRungeKutta` (here with 13 stages),
  which takes any embedded Butcher table. The app gives it the RK8(7)13M
  table of Prince and Dormand (J. Comput. Appl. Math. 7(1), 1981),
  checked against GMAT's `PrinceDormand78` (Apache-2.0; numbers only, no
  code used) and by its order conditions in exact arithmetic. No
  Basilisk code changes. Basilisk keeps the solution of its `b_star`
  weights, so `b` is the 7th-order and `b_star` the 8th-order set;
  swapped, a ten-day two-body test was 21 m off instead of 0.40 m. A
  multistep method was not taken: Basilisk has none, and one would mean
  new C++ in Basilisk. Why not RKF78 alone: its error estimate belongs
  to the 7th-order solution; at relative tolerance 1e-12 and a 600 s
  step it was 20 m off Kepler in ten days where Prince-Dormand was
  0.40 m, in the same time.
- **LRI-2 Mid-step environment, for dp87 only.** A long step moved the
  orbit through what Basilisk refreshes once per step, not through the
  integrator. (a) The gravity model's mid-step orientation was the
  linear extrapolation made orthonormal by one Newton step: 8.6 km in
  a two-body day at 1800 s, whatever the tolerance. dp87 turns the
  orientation exactly about its spin axis: within 0.5 m at 600 s and
  1800 s. (b) The eclipse and the air density come from the state at
  the start of the step and lag the orbit by half a step. The lag is a
  bias (the eclipse arc and the density pattern move along the orbit):
  in ten days, SRP alone moved the orbit 4.2 km at a 600 s step. dp87
  gives the eclipse model, the atmosphere's geodetic proxy and the wind
  model the state moved half a step forward on a Kepler orbit
  (`engine/mid_step.py`), and the proxy the mid-step orientation:
  426 m in the same ten days. rkf45 and rkf78 keep the old behaviour so
  that no existing result changes (the golden files are byte for byte
  the same). The same lag is in their results: rkf78 at 60 s was 334 m
  off a 10 s run in those ten days; changing that needs its own
  decision, because it moves every result.
- **LRI-3 Own tolerances, 1e-12.** `dynamics.prince_dormand_relative_tolerance`
  (1e-12) and `..._absolute_tolerance` (1e-8, Basilisk's default), so
  that tuning dp87 leaves rkf45 and rkf78 runs as they were. Ten
  two-body days at 600 s: 24 m off Kepler at 1e-10, 0.40 m at 1e-12,
  for about 1.5 times the work; in a perturbed run 1e-10 is about 12 %
  faster and no more accurate, as the step's remaining error dominates.
- **LRI-4 Orbit-only runs only.** The attitude controllers, sensors and
  flight software run once per dynamics step, so a long step would skip
  them; validation refuses dp87 when `simulation_mode` is not
  `orbit_only`.
- **LRI-5 Step: 300 s advised, flagged above 600 s.** Thirty days,
  700 km Sun-synchronous, degree 8, drag (95th percentile), SRP, Sun and
  Moon, against dp87 at 10 s: dp87 58 m off at 120 s, 479 m at 300 s,
  1.4 km at 600 s, 10.9 km at 900 s; rkf78 585 m at 10 s, 3.5 km at
  60 s. 300 s is closer than rkf78 at 10 s; 600 s is closer than rkf78
  at 60 s (today's limit `checks.long_step_s`). Above 600 s the
  tesseral terms' frozen orientation, eclipse edges inside a step and
  the Kepler shift grow fast. `checks.long_step_prince_dormand_s`
  = 600 s. Ten years of that orbit (four runs at once on 4 CPUs):
  13.5 min at 300 s, 9.0 min at 600 s, rkf78 at 60 s 29 min. Against
  dp87 at 60 s over the ten years (the semi-major axis decays 33.5 km):
  dp87 at 300 s was 4.4 km off along the orbit after one year and
  ended with the semi-major axis 0.2 km off; at 600 s 8.0 km and
  0.8 km; rkf78 at 60 s was already 499 km off after one year.
- **LRI-6 Scenario schema 16.** The integrator lives in the scenario's
  simulation settings, so the new value is a schema step, as steps 5 to
  15 were for their new options (Burki, decision card, 2026-12-20, which
  said 15; the gains-from-bandwidth step took 15 first, so this one is
  16). `_migrate_15_to_16` only sets the version; the templates change only
  on their `schema_version` line.
