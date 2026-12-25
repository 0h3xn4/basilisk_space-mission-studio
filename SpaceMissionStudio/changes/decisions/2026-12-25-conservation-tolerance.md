## The two-body drift check for the adaptive integrators (DEC-11445, 2026-12-25)

F6 left the 1 % tolerance for every integrator. It noted that a tighter
one changes the status of runs. Burki was asked on a card, with 1e-6 for
the adaptive integrators recommended. The coordinator took the
recommendation on 2026-12-25 and withdrew the card: it changes no
result and is easy to undo. Burki was told.

At 7000 km, an energy drift of 1e-6 moves the semi-major axis by 7 m.
An angular momentum drift of 1e-6 moves it by about 14 m. The card said
"about a metre", which was wrong.

- **DEC-11445 `dynamics.conservation_tolerance` is 1e-6 and applies to
  rkf45, rkf78 and dp87.** Measured on a 700 km circular orbit, two-body
  only. Over 30 days rkf78 drifted 1.8e-14 at 10 s and 2.7e-7 at 600 s.
  rkf45 drifted 1.3e-7 at 300 s, and dp87 1.5e-10 at 900 s. Orbits with
  an eccentricity up to 0.95 stayed under 3e-8 over three days. The four
  two-body templates (01, 09, 10, 13) drift 1e-12 or less.

  **Why:** at 1 % the check found only a blow-up. At 1e-6 it also finds
  a long run at a long step, which loses real accuracy. It still gives
  no false alarm on a run the pre-run checks accept.
- **The new `dynamics.conservation_tolerance_fixed_step` (1 %) applies
  to euler and rk2.** rk2 drifted 1e-3 in 30 days at a 10 s step.

  **Why:** their steps are graded before the run (`step.euler`,
  `step.low_order`). A second warning for the same step would add
  nothing.
- **A drift or a limit below 0.1 % is written as a number.** At 1e-6 a
  percentage would read "0.0%" against a limit of "0.0001%".
