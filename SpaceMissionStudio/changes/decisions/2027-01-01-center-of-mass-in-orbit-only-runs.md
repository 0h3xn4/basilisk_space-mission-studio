## The centre of mass in orbit-only runs, and refused ports (2027-01-01)

- **E2E-D9. In an orbit-only run, the body's origin is the centre of
  mass.** The model editor and the manual said so already, but the run used
  the offset. Basilisk puts the force of the drag and the sunlight of a
  sphere, and each ideal burn, at the body's origin. Nothing in such a run
  holds the attitude, so the offset turned the spacecraft faster and
  faster. In template 50 with station keeping and 0.24 m, the run stopped
  after 12 days.

  A torque against each force was the other way. It needs
  the attitude at each step of the integrator, and it gives the same orbit.
  A full-attitude run is as before. No template has such an offset in an
  orbit-only run, so no result of a template changes.
- **E2E-D10. "Refused" is a third state of a port.** Windows refuses a port
  that it keeps for itself with error 10013. The same error comes for a
  port of another user's program. So the message names both, and says for
  cFS which command lists the ports that Windows keeps. On Windows this was
  not run with such a port: the tests give the error themselves.
