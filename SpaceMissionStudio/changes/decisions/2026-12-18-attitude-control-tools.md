## Attitude control sizing and margin tools (42 review I42-02 to I42-04, 2026-12-18)

The ideas came from NASA's 42 simulator (review
`reviews/42-inspiration-2026-12.md`). 42 is under NOSA 1.3, so only the
published methods are used; no 42 code or data is in the app.

- **ACT-1. The gains read-out is the small-angle, continuous loop.**
  `w_n = sqrt(K / (4 I))` and `zeta = P / sqrt(I K)`, because the MRP is a
  quarter of the angle near zero error. The settling time is computed
  from the exact free response (2 % band), not from the 4 / (zeta w_n)
  rule, which is 30 % off near zeta = 1. Rationale: the formulas are
  textbook and need no run.
- **ACT-2. The read-out uses the diagonal moments.** The products of
  inertia are left out. The spacecraft page uses the form's moments (as
  its "Applied while unticked" legend does); Control margins uses the
  flight software's inertia, with the arrays. Rationale: the axes that
  the user sees.
- **ACT-3. Two warnings, no finding.** A natural frequency above a tenth
  of the flight software rate (the usual ten samples per period), and a
  damping ratio below 0.3. Rationale: the read-out is advice; no rule
  could be sourced that would make it a design finding.
- **ACT-4. The margin stage is a Python module given to the builders in
  the controller's place.** `engine.loop_margin.LoopMargin` has the
  attributes that `engine.fsw` reads from `mrpFeedback` (`ModelTag`,
  `cmdTorqueOutMsg`), so `engine.fsw` does not change. It is added to
  the task between the controller and the actuators. With gain 1 and no
  delay every series is identical to the run without it (tested for
  ideal torque, wheels and thrusters). It is built only for the test.
  Rationale: no change to any other run.
- **ACT-5. A run is judged by its error's envelope.** Four windows after
  the baseline has settled; stable when the last window's largest error
  is below half of the first's, or below the noise floor (three times
  the baseline's final level plus 1 µrad). Each run gets a small extra
  initial body rate (1 deg times w_n), so a run that starts on its
  reference is still excited. Rationale: simple, and it found the delay
  margin within one step of the closed form.
- **ACT-6. The search.** Gain by 3 dB steps from 1 to 10 (20 dB) and down
  to 0.25 (-12 dB), then halving to 0.5 dB. Delay in whole steps, from
  half the predicted margin, doubling, then bisecting to one step or 2 %.
  The margins are the largest stable values found. Rationale: about 20
  runs; a "> 20 dB" upper gain margin is the honest answer for a rigid
  body under PD control.
- **ACT-7. The test's settings live on the page and on the command line,
  not in the scenario.** Rationale: no format change.
- **ACT-8. The page is Software › Control margins.** The attitude loop is
  flight software. Rationale: the area already holds the flight
  software's projects and SIL runs.
- **ACT-9. The sizing splits the momentum over whole orbits.** The secular
  torque is the momentum change over the whole orbits divided by their
  time; the cyclic amplitude is half the peak-to-peak of the rest. The
  wheels need the cyclic amplitude times one plus the margin; the time
  between dumps is what is left over the secular torque, from a dump to
  zero. The rods need `|T_sec| / B_min`. Rationale: the classic method;
  a wheel kept at the centre of its swing. Each sizing figure has a trace;
  the run's report holds the needed momentum and the time between dumps
  at margin 0, and Results › Model analyses makes their traces again at
  the margin it shows.
- **ACT-10. The sizing margin is 0 % by default and adds no finding.**
  Rationale: decision D-18 found no margin to source; existing findings
  and results do not change. The record gains the key
  `disturbances.sizing` (a new output; no value already there changes).
