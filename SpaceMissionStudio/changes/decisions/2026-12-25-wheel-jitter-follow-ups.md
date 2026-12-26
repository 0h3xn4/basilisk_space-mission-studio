## Wheel jitter follow-ups (2026-12-25)

Follow-up FU-WJ of the 42 review idea I42-06. The work ran under the
owner's standing permission (2026-12-13). No schema step: the harmonics
are a params key of the wheel, as `U_s` and `U_d` (WJ-1).

- **Decision WJ-9: with flexible solar arrays and a known speed, the
  swing is the frequency response of the hub with each array's hinged
  panel.** The panels are undeflected at their initial drive angle; each
  adds its hinge angle, coupled to the hub's rotation about body point B
  by `D = I_c h + m r_c x (h x s)`, with the spring and damper of its
  first mode with the hub held (`engine.solar_arrays`). `J` is the
  flight software's inertia (hub with undeflected arrays). Far below the
  modes this gives the rigid spacecraft, near the coupled mode a
  resonance (template 27: 0.26 Hz, as its wings ring in the run), at the
  hub-fixed mode an antiresonance. Without a speed the rigid hub's swing
  stays, with a note. Rationale: before, the hub alone was taken as the
  upper bound above an appendage's mode, but near the mode the swing is
  larger; the arrays' hinged model is already the run's own.
- **Decision WJ-10: harmonics are `[ratio, U_s, U_d]` entries of params
  `U_harmonics`, each a torque of the fundamental's form at that ratio to
  the speed, and each its own periodic contributor named "... at 2x
  speed".** The ratio is more than 0 and not 1 (the fundamental is `U_s`
  and `U_d`). The engine leaves the key out of `rwFactory.create()`;
  `JitterSimple` has no harmonics, so the check run measures the
  fundamental only. A wheel with harmonics only adds no empty
  fundamental. Rationale: test-stand models of wheel disturbances give a
  coefficient per harmonic ratio; separate contributors keep their
  periods for the budget's windows.
