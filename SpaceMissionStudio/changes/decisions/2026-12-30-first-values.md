## VAL-10: the first values fit the scenario (2026-12-30)

- **The owner**, 2026-12-30, on the question whether another value should be
  visible right away: "Yes, display whatever you think makes sense for each
  specific simulation scenario."
- **The scenario's content decides, not its name.** Each value has a rank that
  depends on what the scenario has: a partner, burns, a pointing mode, a power
  system. The closed card shows the six lowest ranks. A new scenario of the
  user gets the same choice as a template with the same content.
- **Six at most**, because VAL-9 asked for a calm card. Yaw, pitch and roll
  stay together or go together. The pointing error stands for them where there
  is one.
- **The choice stays the same during a run.** The orbit at the start decides
  about apsides and longitude, not the orbit of the frame.
- **Every number is from the run.** `engine/scene_values.py` samples recorded
  series once, when the scene is built. The C++ view calculates the numbers
  that follow from position and attitude for each frame. Nothing is estimated,
  and the results of a run have no new series.
- **The pointing error** is the recorded one where the run has it. Else the
  view calculates it for the orbit frame, the velocity frame, an inertial
  attitude and the Sun. This needs one mode for the whole run, so a plan or a
  mode change of the flight software gives no calculated error.
- **Left out, because the results do not have them:** the pointing error of
  modes that point at a body or a ground target, and the battery, the data and
  the body rate while a run goes on (VAL-6).
- **The reference of the attitude** is "What suits the scenario" at first. The
  angles of a satellite that follows the orbit are then small numbers, not a
  turn once per orbit. The setting has a new key, `attitude_axes`, because the
  old one always had a value.
