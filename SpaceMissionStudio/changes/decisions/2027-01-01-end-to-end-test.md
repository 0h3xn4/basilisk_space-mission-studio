## The end-to-end test of the whole app before release 2.40.0 (2027-01-01)

Burki asked for it on 2027-01-01: test everything from end to end and fix
the faults and the weaknesses. No result of a simulation changes.

- **E2E-D1. Warn, and let the run decide.** Sun pointing without the Sun,
  a coarse sun sensor without the Sun, actuators without an attitude mode
  and gains that are too strong get a warning each
  (`attitude.sun_missing`, `sensors.sun_missing`, `attitude.no_mode`,
  `attitude.gains_too_strong`). None stops a run, as for every other
  pre-run check. The gains check uses the calculated closed loop of the
  controller design, one axis at a time. No template gets this warning.
- **E2E-D2. The quick Sun-synchronous helper stays simple.** It leaves out
  the motion of the Earth's axis since 2000, which moves the local time by
  up to half an hour a year in 2030. Its tooltip says so and names Orbit
  design, which includes it. A change would alter the orbits of scenarios
  that are made with the button.
- **E2E-D3. The content tells the format of a space-weather file.** The app
  keeps an imported file under one name, so the name cannot tell it.
- **E2E-D4. Missing reference data is no error of the run.** The window
  shows the download and logs one line, without a traceback. In offline
  mode the message stays in the Log.
