## The loads in the joints (MB-34 to MB-36, 2026-12-28)

The last engine step of multi-body simulation: what the bearing and the
structure of each joint carry.

- **MB-34 (from the motion):** the loads come from the motion of the
  segments that Basilisk computes, summed from the end of the arm inward.
  **Why:** Basilisk's equations have no loads between the segments, and
  Basilisk itself must not change. The sum needs no second model of the
  arm, and the torque about the axis must equal that of the motor, which a
  test compares.
- **MB-35 (always there, without a switch):** each joint of an arm or a
  boom records its loads. **Why:** the module reads the segments only at
  the steps that end at a record, so it costs little. A switch would be one
  more field to know about.
- **MB-36 (the mean of one step):** a value is the mean over the dynamics
  step before its record. **Why:** the mean follows exactly from the
  speeds at both ends. An instant value would need the acceleration, which
  Basilisk does not give.
