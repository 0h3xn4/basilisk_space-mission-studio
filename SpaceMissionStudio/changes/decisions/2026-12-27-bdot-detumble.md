## BD-1 to BD-8: B-dot detumble with the torque rods (2026-12-27)

**Context.** The second pass over NASA's 42 (reviews
`42-second-pass-2026-12.md`, I42-32 and I42-28) found a gap. The app
cannot show a spacecraft that starts tumbling, as after separation, and
that its torque rods detumble. Burki picked Wave A, which holds it, on
2026-12-27; the pick approved the schema step. The law and the gain are
published ones, written in this project's own words; no 42 code is used.

The model page (`docs/models/detumble.md`) lists the sources in full, with
a disclaimer. Everything runs through Basilisk's own modules and messages:
the magnetometer, `tamComm`, the `MtbEffector` and the wheels' motor
command.

- **Decision BD-1: the law `m = -(k / |B|^2) dB/dt` with a finite
  difference over the flight software step.** The body dipole is split
  over the rods by least squares. When one rod would pass its largest
  dipole, all are scaled down together, so the direction stays. Rationale: the
  classic B-dot law (Stickler and Alfriend, 1976) needs only the field;
  the common scale keeps the torque across the field.
- **Decision BD-2: a spacecraft's optional `detumble`, schema 37.**
  `until_rate_deg_s`, `hold_s` (60 s) and `gain_n_m_s` (null: BD-3). It
  needs torque rods, reaction wheels and a pointing `fsw_mode`; no control
  moment gyros, thrusters only next to wheels, and not `spinStabilised` or
  `momentumBias`. The central body needs a magnetic field model. Written
  only when set, so every older file saves and hashes as before.
  Rationale: the wheels are what the detumble hands over to.
- **Decision BD-3: the published gain `k = 2 n (1 + sin xi) J_min`**
  (Avanzini and Giulietti, J. Guid. Control Dyn. 35(4), 2012), from the
  orbit at the start and the smallest principal inertia. The app takes
  `xi` as the orbit's inclination to the body's equator. Rationale: a
  gain the user does not have to tune; the dipole's tilt is a small
  correction for a first estimate.
- **Decision BD-4: a magnetometer of its own, without noise or bias.**
  Rationale: the finite difference of a noisy sensor would turn its noise
  into the dipole. A sensor model for the detumble can come later.
- **Decision BD-5: the hand-over is one way.** A Python module sits
  between the flight software's wheel command and the wheels, and writes
  zero while detumbling. The detumble ends for the rest of the run when
  the rate stays below the limit for the hold time. Then the wheels get the
  flight software's command. The rods get the magnetic momentum
  management's dipoles, or none. Rationale: a re-entry into detumble needs
  a mode logic that `flight_software.modes` already offers for pointing.
- **Decision BD-6: a detumble that did not end is a warning
  (`detumble.not_ended`).** Rationale: the pointing results of such a run
  do not show the pointing mode.
- **Decision BD-7: the discrete limits are a pre-run finding
  (`detumble.unstable_step`).** `k dt / J_min` of 2 or more, or a start
  rate that turns the body half a turn in one step (arXiv:2009.14292).
  Rationale: both make the law unstable, and the user sets both values.
- **Decision BD-8: template 52, a microsatellite after separation.** The
  150 kg bus of template 13, with its wheels and three 15 A·m² rods, in a
  550 km Sun-synchronous orbit, tumbling at 5.4 deg/s. It hands over at
  73 min to `hillPoint`. A first try with a 12U CubeSat broke the rule
  that every template flies a 100 to 500 kg spacecraft.
  The C export and SIL refuse a detumble, as they refuse comms pointing:
  it runs in Python. The Python script export makes the controller with
  the journal's values, as it makes a Sun-tracking array drive, so its
  check finds every module. Rationale: a common case that shows the whole
  sequence in 2.5 hours.
