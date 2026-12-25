## Solar array drive follow-ups (2026-12-25)

Follow-up FU-SAD of the 42 review idea I42-05. The work ran under the
owner's standing permission (2026-12-13). Schema version 20 (the next
free number at the time; renumbered at merge if another step lands
first).

- **Decision SAD-8: end stops are two optional angles of a Sun-tracking
  drive, within 180 deg, and the drive never crosses the gap between
  them.** Of the turns of the best angle, the drive heads for the one
  between the stops nearest its angle; with none between them it goes
  to the stop nearer the best angle and waits there, without the
  target's rate fed forward. The angle still to go is not wrapped, so
  it goes the long way round rather than across the gap. Stops on a
  fixed drive are refused (it does not turn). Rationale: many drives
  with a cable harness instead of a slip ring turn less than a full
  turn; within 180 deg the recorded angle (wrapped to 180) and the long
  runs' carried angle stay as they are.
- **Decision SAD-9: a two-axis drive tips the array about its hinge
  line, as a reference for the panel's own hinge spring and damper.**
  The tip that turns the cells onto the Sun, with the first axis at its
  goal, is `e* = atan2(-(s . a), s . n)`, within
  `drive_elevation_limit_deg` (60 deg by default, a cautious value that
  keeps the panel clear of the body; set it from the drive's data
  sheet); its reference turns at no more than the
  drive's rate, by the first axis's rate command but without the
  target's rate fed forward. The target moves with the hub, so a
  feed-forward passes the hub's motion to the panel at every frequency.
  In the demonstration template, with the attitude control holding the
  orbit frame, that loop grew until the spacecraft turned at 3 deg/s;
  without it the tip lags the Sun by 0.3 deg in low Earth orbit. Basilisk's
  `spinningBodyTwoDOFStateEffector` acts with `k2` and `c2` on the
  panel's angle less the reference (`spinningBodyRefInMsgs[1]`), so the
  panel follows the tip and flexes about it: the run records the tip as
  `drive_elevation` and `deflection` as the flexing about the tip. A
  third body on the same line (a gimbal without mass and the flexing
  panel) would make the mass matrix singular, so no third body is
  used. Rationale: the tip and the first bending mode share their axis
  at the root; the hinge spring then stands for the stiffness behind
  the gimbal, and the thermal model and the power turn with the panel
  as recorded.
- **Decision SAD-10: a drive's power is a constant load on the battery
  while the drive tracks, a `simplePowerSink` of its own.** A drive
  that only holds an angle ("fixed") draws nothing and refuses a power.
  Rationale: the stepper and electronics of an array drive draw a few
  watts whether they step or hold; the drive tracks all the run long.
- 3D view articulation (FU-SAD's last part) waits for the model joints
  (model editor S13, PR 548), which can name a solar array: the 3D view
  will then turn the parts of a joint named after an array with the
  recorded drive angle.
