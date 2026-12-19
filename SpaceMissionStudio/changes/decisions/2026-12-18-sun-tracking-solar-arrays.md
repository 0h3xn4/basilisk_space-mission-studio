## Sun-tracking solar arrays (42 review I42-05, SAD-1 to SAD-7, 2026-12-18)

- **SAD-1. A drive is three flat fields of `SolarArrayConfig`
  (`drive`, `drive_max_rate_deg_s`, `drive_initial_angle_deg`), each
  written only when it differs from its default (`fixed`, 0.5 deg/s,
  0 deg); schema version 11, a migration that only sets the version.**
  The owner approved the schema step on the 42 card ("Big features
  first", 2026-12-18). Rationale: flat fields fit the array table and
  the wizard; leaving defaults out keeps every template's text and
  scenario hash apart from the version line, as at the steps to 6-10.
  With the step, 2.29.0 refuses a drive file by its version instead of
  by an unknown field.
- **SAD-2. The drive turns about the deploy direction (the boom axis)
  toward the true Sun direction in the body frame, from the ephemeris
  and the attitude, also in eclipse and whatever the attitude control
  does.** Its target is the angle about the axis from the cell normal to
  the Sun with its part along the axis removed (Basilisk
  `solarArrayReference`'s maximum power mode; 42's
  `PointGimbalToTarget` as an idea only, no code: 42 is NOSA 1.3). A
  Sun-tracking array needs `sun` in the third bodies. Rationale: the
  simplest model that a real one-axis drive matches; it does not depend
  on an FSW mode, and SMS's navigation has no error by default.
- **SAD-3. The drive turns without end stops (a slip ring) and the short
  way round, at no more than its maximum rate; within 0.5 deg of the
  axis it stops.** Rationale: most one-axis array drives on Earth
  orbiters turn continuously; 0.5 deg/s is a typical slew limit, and a
  rate of 0.06 deg/s (one turn an orbit) is what tracking needs in low
  Earth orbit. End stops and two-axis drives are later work.
- **SAD-4. A rate loop, not an angle servo: the effector's axis-1 damper
  acts on the rate less the commanded rate (`k1 = 0`,
  `c1 = J 2 pi 0.2 Hz`, `J = m w^2 / 12`), and the Python module
  `engine.array_drive.SolarArrayDrive` commands the target's rate plus
  0.2 /s (at most 0.5 / step) times the angle still to go, limited to the
  maximum rate.** A first trial with a spring-damper servo toward a
  rate-limited angle overshot the rate by 38 % at the start of a slew.
  The rate loop approaches the command from below, so the drive never
  turns faster than its maximum (tested to 0.1 %), and with the target's
  rate fed forward it holds the best angle within 0.05 deg.
- **SAD-5. An array with a drive is Basilisk's
  `spinningBodyTwoDOFStateEffector`: body 1 the drive, without mass;
  body 2 the panel, on the same hinge spring and damper as before; its
  flexing is recorded from `spinningBodyOutMsgs[1]` under the same
  series names.** A "fixed" drive with an angle is locked
  (`motorLockInMsg`). An array without a drive stays the
  `hingedRigidBodyStateEffector`, so no result of an existing scenario
  changes. The flight software's inertia stays that of the arrays at
  drive angle 0 (the nominal one; the panel's own inertia about its long
  axis is all that turns). Rationale: Basilisk's own two-axis body, no
  framework change; the panels' mass and inertia move with them and act
  on the hub.
- **SAD-6. The thermal model turns a driven array's faces by the
  recorded drive angle, then tips them by the deflection about the
  turned hinge; before a run, and in the meshed model, the array starts
  at its initial drive angle.** Rationale: the faces follow the panel as
  the power does (T-37's rule).
- **SAD-7. The 3D view does not turn the model's parts with the
  drive.** Model parts are not linked to arrays (the view does not show
  the hinge's flexing either); the manual says so. Rationale: a link
  between parts and arrays is a schema change of its own.
