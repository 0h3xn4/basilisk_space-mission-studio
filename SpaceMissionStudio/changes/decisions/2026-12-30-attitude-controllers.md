## Choosing and testing an attitude controller (2026-12-30)

The owner, 2026-12-29: "would it not be better to give the users more
freedom in what kind of attitude control they want to choose? or even design
themselves and test in SpaceMissionStudio?" The owner approved all three
steps on 2026-12-30: choose, design, program. This is the first one.

- **CTL-1: the choice is kept in the modules that exist.** The group
  **Controller** writes the control modules of `flight_software.chain`
  (`schema/attitude_controllers.py`). The scenario file gets no new field.
  The standard controller keeps no module, so a scenario that has not chosen
  one saves and runs as before. A chain that is not in the list shows as
  "Own chain" and is not changed.
- **CTL-2: only what acts is shown.** With another controller, the group
  **Control gains** and its design are hidden: nothing reads them. Each
  value of a controller has a field with its unit. There is no box for JSON
  (decision NJ-1), and everything a template shows can be set from a blank
  scenario (the owner, 2026-12-30).
- **CTL-3: the controller test is a run of the scenario.** Each controller
  flies the scenario again, turned from its target, with its actuators,
  sensors and disturbances. A model of the loop alone would leave out the
  torque limits and the noise that decide between controllers. "Settled"
  needs the last tenth of the run within the limit, so that one lucky sample
  does not count. The other controllers have their default values, and the
  page says that this does not show which one is best.
- **CTL-4: no Python in a step of the test.** Basilisk's own recorder keeps
  the attitude error (`SimulationService(record_guidance=...)`). It is off in
  every other run, and it changes no number.
- **CTL-5: template 57 has a reason for its controller.** It is the
  satellite of template 07 with a limit on its turn rate. The number 56 is
  left for the template of the cFS interface.
- **CTL-6: `mrpPDRust` is not offered.** It is the same law as `mrpPD` in
  another language, so it gives the user no choice.
