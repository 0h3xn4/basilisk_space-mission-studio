## Firmware in the loop: the closed loop (FCL-1 to FCL-9, 2026-12-25)

Slice FIL-19 of `docs/developer/firmware-in-the-loop-design.md`
(sections 8.5 and 8.6). Module `fil/closed_loop.py`.

- **FCL-1 The firmware sits where the torque bias sits.** It is a model
  between the wheel torque command and the wheels, at priority 21. The
  service gets a general hook, `wheel_plants`, so the engine never
  imports `fil`. A run that does not ask for it is built as before.
- **FCL-2 The run copy steps at the device period.** The scenario
  itself never changes. The copy records at the scenario's own step and
  drops the sequence, Monte Carlo and the firmware section. A scenario
  step that is no whole number of device steps is refused with the
  reason.
- **FCL-3 The flight software keeps its period by a hold.** Basilisk has
  one dynamics task, so its modules compute at each device step. The
  model takes their command only once per scenario step and holds it.
  It reads the command at the step after the modules wrote it, as the
  wheel effector does in a normal run. `cmd_seq` counts up with each
  new command.
- **FCL-4 Each wheel runs its own build in its own process.** The inputs
  are made as on the bench: torque mode, Basilisk's `encoder`, the
  encoder count and the current sensor, with a seed per wheel. A wheel
  without firmware gets the held command as it is.
- **FCL-5 Case RW-12 judges against the scenario's own run.** The
  reference run is the copy at the scenario's step, where the model
  only passes the command on: a plain run, bit for bit.
  The pointing error at the end may be at most 1.1 times the
  reference's. The wheel nearest its speed limit must stay within it.
  RW-12 is not in the default cases, because it flies the whole
  scenario. Its default length is 60 s.
- **FCL-6 The tests fly template 07.** The design names template 06,
  which has no wheels. Template 07 has four, and the tests set its step
  to 0.1 s. At its own 1 s step the reference firmware's 0.2 s command
  timeout acts, and a test keeps that.
- **FCL-7 A closed-loop case builds every wheel first.** `fil test` and
  **Run Tests** build the firmware for each wheel of the project. A
  firmware failure ends the run, and the case shows the reason.

- **FCL-8 The attitude program and the wheel firmware fly in one run**
  (owner answer Q4). The SIL run gets the wheel model on the run copy.
  Its program still steps at the scenario's step, and between its steps
  the bridge writes its last outputs again. The configuration digest is
  checked against the scenario, not the copy. `sil --wheel-firmware
  PROJECT` builds the project for each wheel and flies both.
- **FCL-9 The model reads the guidance without a subscription.** A
  subscription would make the guidance an output in the SIL's graph of
  ports, which the exported program does not have.

Two parts are left: the run-time estimate on the page, and the firmware
entry in the run's provenance.
