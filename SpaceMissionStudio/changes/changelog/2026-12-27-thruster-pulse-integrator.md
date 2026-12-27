### Fixed

- **Short thruster pulses have the right strength** (known problem K-59).
  The default integrator, rkf78, did not see a thruster pulse shorter than
  a dynamics step. It gave each one the same strength, whatever its length.
  A run with thruster attitude control or wheel momentum dumping now uses
  rkf45 when the scenario chooses rkf78. **Run › Log**, **Explain** and the
  provenance name the integrator that ran.
  **Results change** for such runs. Template 11: the attitude error at 60 s
  was 37.6° and is now 20.2°. Template 12: the wheel speeds after the dumps
  change by 0.1 %, and the largest attitude error from 12.31° to 12.38°.
  Template 17: the propellant used goes from 16.4 g to 17.5 g. The table in
  `docs/changes.md` has all values. If your scenario has thrusters, run it
  again.
- **Problems warns about RK2 with thrusters.** RK2 counts a pulse shorter
  than a step as half a step.
