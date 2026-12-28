## Finite burns in the Mission Sequence (FB-1 to FB-8, GMAT review GM-04, 2026-12-27)

Asked by Burki on 2026-12-27 ("yes to the GMAT ideas, as per your suggested
order"). The idea is from the finite burns of NASA's GMAT (Apache-2.0). The
code is not GMAT's.

- **FB-1 (an option of `maneuver`, not a new command):** the delta-V and its
  frame stay the same fields, so a mission changes from an instant to a
  finite burn with one choice. An impulsive burn saves as before.
- **FB-2 (thrust and specific impulse in the step):** a spacecraft has no
  engine object for the Mission Sequence. A new part of the spacecraft
  would be a second place beside the thrusters and station keeping.
- **FB-3 (the force through Basilisk's `extForceTorque`):** as the other
  orbit controllers do it. Basilisk integrates the burn with all other
  forces. The force of a step gives exactly the delta-V of the rocket
  equation in it, so the totals do not depend on the step.
- **FB-4 (a centered burn makes the propagate before it stop early):** the
  user keeps the event that they mean, the apogee for example. The app looks
  half the burn time ahead on the two-body orbit. The step before must be a
  propagate, and not one to a pass or an eclipse.
- **FB-5 (steering inertial or with the frame):** the two that GMAT has
  without an attitude. Inertial is the default, as most spacecraft hold
  their attitude in a burn.
- **FB-6 (the gravity loss from the energy):** H. M. Robbins, *AIAA Journal*
  4(8), 1966. Both burns fly in two-body gravity, so that the number is the
  loss alone. A burn across the velocity has none.
- **FB-7 (the propellant from the mass of the body):** the Mission Sequence
  has no tank. A tank would need the choice of which one, and the tanks of
  station keeping count for the lifetime.
- **FB-8 (the burn time as a value to solve for):** `maneuver.burn_time_s`
  is in the sweep and the solve. The delta-V then gives the direction.
