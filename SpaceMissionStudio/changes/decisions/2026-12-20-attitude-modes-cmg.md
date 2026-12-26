## Spin-stabilised and momentum-bias modes and control moment gyros (ATM-1 to ATM-8, 2026-12-20)

Burki asked for every idea of the 42 review ("All of them", 2026-12-18,
and 2026-12-20: no idle or future-work items). This is the attitude modes
group: I42-09 and I42-11. 42 is NOSA 1.3: its ideas are used, none of its
code. The control laws are textbook ones (Wertz, Sidi).

- **ATM-1 Schema step 18.** The `fsw_mode` values `spinStabilised` and
  `momentumBias` and the actuator kind `control_moment_gyro` are values a
  version 18 reader refuses, so the file version steps;
  `_migrate_18_to_19` only sets the version.
- **ATM-2 The two modes have SMS's own controllers**
  (`engine.attitude_modes`), not `mrpFeedback`. Basilisk has no spinner
  or momentum-bias controller. Each writes an `AttGuidMsg` (its pointing
  error) and a `CmdTorqueBodyMsg`, so the control torque series and the
  thruster or ideal actuation are wired as before. The control gains do
  not apply to them; an operations plan is refused with them, since a
  plan switches between pointing modes.
- **ATM-3 A spinner drives thrusters or an ideal torque.** Reaction
  wheels and CMGs are refused with it: a wheel would take up the spin
  momentum instead of the body.
- **ATM-4 Momentum bias: one wheel, its momentum on the negative orbit
  normal.** The wheel's own `Omega` is the bias speed (no second field).
  The pitch loop is a PD law with damping ratio 0.707. With torque rods,
  the wanted torque turns the tilted momentum back along -(theta x g),
  damps nutation and holds the wheel's speed; it uses the field model's
  field (no magnetometer error), as the momentum management's own TAM
  has no noise. With this mode the rods need no
  `magnetic_momentum_management`, which is refused with it.
- **ATM-5 CMGs use Basilisk's chain unchanged**: `mrpFeedback`,
  `vscmgVelocitySteering`, `vscmgGimbalRateServo`, `vscmgStateEffector`,
  with the modules' documented weights and gain. The wheels are balanced
  (no jitter) and have no friction or motor limits.
- **ATM-6 CMGs are the only control actuators on their spacecraft** and
  come at least in pairs: the steering law needs two or more, and no
  allocation between CMGs and wheels or thrusters is built.
- **ATM-7 The run refuses a step longer than half a radian of the
  gimbal-body mode** (frequency h / sqrt(J_g I_min)). Checked on a
  four-CMG pyramid: unstable between 1.4 and 2.1 radians per step;
  at 1 radian stable but the gimbals drifted to 58 deg where a 0.1 s step
  leaves them near 0; at 0.5 radian the same as 0.1 s. The scenario
  checks warn first (`attitude.cmg_step_too_large`).
- **ATM-8 The singularity measure is a computed series**
  (det(D1 D1^T) / h_bar^6 from the recorded gimbal angles), the measure
  the steering law uses, since the module does not output it.
