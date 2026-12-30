## The orbit controllers in C++ (2026-12-30)

The second part of the move of the app's own code of each step
(STEP-1 to STEP-7).

- **STEP-8. A C++ controller flies, and the Python one plans.** The
  controllers of station keeping, formations, libration orbits, constant
  thrust and finite burns work in `cpp/step_modules` now.
  `engine/native_orbit_control.py` gives
  each the names and settings of its Python controller.

  Python runs at rare events only: a burn to plan, a target to change, and the
  decisions of a debug run. For these, the C++ controller asks a Python one
  with the same settings. During a finite burn the spacecraft must take over
  its new mass in each step. Basilisk's `bsk-sdk` has no header of the
  spacecraft, so that one call stays in Python.
- **STEP-9. The force goes to Basilisk in a message.** The SDK has no header
  of `ExtForceTorque` either. The controller writes a `CmdForceInertialMsg`,
  which the effector reads itself. So the effector comes after every
  controller in the task. All 54 examples gave the same numbers with this
  order, but for the last digits in the next point.
- **STEP-10. The formation examples move by rounding.** NumPy's arc
  tangent and arc cosine differ from the C library's in the last digit. So
  templates 05 and 24 change by 3e-15 degrees in 40 days, template 03 by
  8e-8 rad and template 29 by 3 micrometres.

  The continuous law of a formation answers such a digit with a jump of
  millimetres. No example uses it. In a test run, the C++ and the Python
  controller differed by up to 99 m on the way to a new target. Two days
  later it was 0.15 m. The Python controller alone differed by up to 110 m
  between two processors in the same run.
