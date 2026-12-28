## WJ-11 to WJ-14: rotor modes of a reaction wheel (2026-12-27)

**Context.** The second pass over NASA's 42 (reviews
`42-second-pass-2026-12.md`, I42-38) found that the wheel jitter of I42-06
leaves out the rotor's own modes, which test stands show to amplify the
imbalance near certain speeds. Burki picked Wave A, which holds it, on
2026-12-27. The model is the published one of Masterson, Miller and
Grogan (J. Sound Vib. 249(3), 2002) and Masterson's MIT thesis (1999), written in this project's own words;
no 42 code is used.

- **Decision WJ-11: five optional params of a reaction wheel, for the
  jitter estimate only.** `radial_mode_hz` needs `radial_damping`;
  `rocking_mode_hz` needs `rocking_damping` and `rotor_inertia_ratio`
  (`I_p / I_t`, more than 0 and at most 2). Each damping ratio is between 0
  and 1. The engine leaves the keys out of `rwFactory.create()`, like
  `U_harmonics`. No schema step: the params of an actuator are open, and a
  file without the keys reads as before. Rationale: these are measured
  wheel data, like the imbalance; no Basilisk wheel has them.
- **Decision WJ-12: the rotor sits on a spring and a damper on a stiff
  mount.** The static imbalance's part is multiplied by the radial
  transmissibility `G_r`, the dynamic part by the rocking one `G_t`, with
  the gyroscopic term `s p (Omega / w_t) r`. The imbalance is a forward
  whirl. A harmonic's whirl is not known, so the larger swing of the
  forward and the backward one is taken. Rationale: the forward whirl is
  the physics of an imbalance; for harmonics the safe side is the larger.
- **Decision WJ-13: the modes act only with a known speed.** Without one,
  the frequency is not known; the swing stays the one without the modes,
  with a note. With one, a note gives the factor by which the modes change
  the torque at the wheel's speed, and the contributor's source names the
  modes. The torque reported with modes is the peak over a turn.
- **Decision WJ-14: the check run leaves the modes out and says so.**
  Basilisk's `JitterSimple` has no rotor modes, so the run and the estimate
  printed beside it are both without them; the report names the wheels.
