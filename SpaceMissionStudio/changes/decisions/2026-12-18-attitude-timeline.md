## Attitude timeline (AT-1 to AT-8, 2026-12-18)

Idea I42-01 of the review of NASA's 42 simulator
(`/mnt/project-files/reviews/42-inspiration-2026-12.md`); the owner chose
"Big features first" on 2026-12-18, which approves the schema step. 42 is
under NOSA 1.3, which is not compatible with the EUPL: the app takes the
idea and published methods only, no 42 code.

- **AT-1: a new `fsw_mode` `"attitudeTimeline"` with a new list
  `SpacecraftConfig.attitude_timeline`, schema version 12.** The list is
  written only when it is set, and the 11 to 12 step only sets the
  version. **Why:** a mode keeps the existing modes and files as they
  are; a separate list, not `fsw_params`, gets typed records, validation
  and field help like every other section.
- **AT-2: each entry is a primary axis on a target and a secondary axis
  toward a second target (TRIAD).** **Why:** two vectors fix every
  pointing that operators ask for (nadir with yaw steering, Sun with a
  roll target, a station with the arrays toward the Sun) and need no
  quaternions in the file. The axes must be at least 1 deg apart.
- **AT-3: starts are a time (once) or an event edge (each time): eclipse
  entry/exit, pass start/end of a station, periapsis, apoapsis. The
  entry that started last is in force; in one step, the lower entry in
  the list wins; one entry must start at 0 s.** **Why:** a rule an
  operator can predict from the table alone. The eclipse rule is the
  Events tab's (sunlight below 1), so the two always agree.
- **AT-4: the app's own Python `SysModel` writes Basilisk's `AttRefMsg`,
  followed by `attTrackingError` and `mrpFeedback` as for `hillPoint`.**
  **Why:** Basilisk has no module that switches references by events;
  the existing controller, gains and actuators stay as they are.
- **AT-5: the reference rate is a central difference of [RN] over 0.5 s
  on each side, with the positions propagated over that span; the
  angular acceleration is zero.** **Why:** no lag of one step and no
  analytic rate for each pair of targets. Nadir with the orbit normal
  matches `hillPoint` to 2e-7 (MRP) on template 06. Cost: about 0.3 ms
  for each dynamics step.
- **AT-6: pass events read the access messages of the step before.**
  **Why:** the access modules are built after every spacecraft; the
  reference runs in the spacecraft's flight software. A pass event can
  come one dynamics step late.
- **AT-7: parallel targets (|P x S| < 1e-6) keep the secondary direction
  of the step before and are counted in
  `<sc>.attitude_timeline.degenerate`.** **Why:** the attitude stays
  continuous; the count shows the user where it happened.
- **AT-8: the run records `<sc>.attitude_timeline.entry` (1 for the
  first entry, 0 none), `.primary_error_deg`, `.secondary_error_deg` and
  `.degenerate`; the Events tab shows "attitude entry N" mode events.**
  **Why:** the events read the result only, which holds numbers, not
  names; the number is the entry's row in the table. No new template:
  the 42 threads for Sun-tracking arrays and crosslinks also add schema
  steps, and an example template follows when they are in.
