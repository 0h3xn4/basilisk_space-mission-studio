## Arms and booms (MB-1 to MB-8, 2026-12-28)

The owner asked for multi-body simulation for all cases. It comes in
steps. This is the first one: joints on a spacecraft.

- **MB-1 (Basilisk's own effectors):** a chain of hinged segments is one
  `spinningBodyNDOFStateEffector`, a chain of sliding segments one
  `linearTranslationNDOFStateEffector`, with a `prescribedRotation1DOF`
  or `prescribedLinearTranslation` for each joint's plan. They are set up
  as in Basilisk's `scenarioRoboticArm.py` and `scenarioExtendingBoom.py`.
  **Why:** the reaction on the body is then part of Basilisk's equations,
  and the app adds none of its own.
- **MB-2 (one pose):** every position and direction is in the body frame
  with all joints at zero. **Why:** an arm is measured in one drawing, not
  joint by joint in nested frames.
- **MB-3 (chains, not trees):** a segment carries one other at most, and a
  chain has one kind of joint. **Why:** Basilisk's effectors take no more.
- **MB-4 (moves):** a joint's plan is a list of start times and targets.
  A move that starts before the last one ended is refused. **Why:**
  Basilisk's profilers read a new target only at rest, so it would start
  late without a word.
- **MB-5 (the motor and the step):** the user gives the motor's frequency
  and damping ratio, not a spring in N·m/rad. The default is 0.1 Hz. A
  step above 5 times the fastest joint motion is refused. **Why:** in test
  runs `rkf78` was right up to 6 and stopped from 8 on, with a message
  that did not name the arm.
- **MB-6 (mass and inertia):** the segments' mass is a part of the dry
  mass, as for flexible arrays. The flight software gets their inertia
  where they start and does not follow them. **Why:** real flight software
  has a table too, and the error it makes is part of what a run shows.
- **MB-7 (limits said openly):** drag, solar pressure, power and the 3D
  views do not see the segments yet, and a run with segments is one
  simulation of 100 days at most. The model page lists the limits.
- **MB-8 (no schema cost for others):** both lists are written only when
  set. The step to schema 39 only sets the version.
