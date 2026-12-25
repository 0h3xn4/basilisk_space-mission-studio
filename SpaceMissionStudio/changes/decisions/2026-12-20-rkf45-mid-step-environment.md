## Mid-step eclipse and density for rkf45 (2026-12-20)

- **MSE-4 rkf45 takes the mid-step environment.** Burki asked on
  2026-12-20 that no open item is left. The coordinator then asked for
  the rkf78 fix (MSE-1, MSE-2) to be given to rkf45 as well. rkf45 is
  now one of `service.MID_STEP_INTEGRATORS`. Its eclipse, atmosphere
  proxy and wind read the state moved half a step on, and its series
  take the half-step stamps. It keeps the one-step planet orientation,
  as rkf78 does.

  The test orbit is a 700 km Sun-synchronous orbit with degree-8
  gravity, drag, SRP, the Sun and the Moon. Ten days, against dp87 at
  10 s:

  | Step | Before | After |
  |---|---|---|
  | 10 s | 54.8 m | 1.2 m |
  | 30 s | 117.9 m | 286.2 m |
  | 60 s | 32.8 m | 304.6 m |

  The rise at 30 s and 60 s is not from the fix. It is rkf45's own
  error at the relative tolerance of 1e-10, which it shares with rkf78.
  At 1e-13, rkf45 was 0.7 m off at 30 s and 4.2 m at 60 s. The half-step
  lag pulled the other way, so the old values were small partly by
  chance. The tolerance stays as it is: changing it would move rkf78
  results too. For steps above 10 s, the docs advise rkf78.

  Euler and RK2 keep the start-of-step environment. Their error at any
  useful step is far larger than the lag.
