## Firmware in the loop: the New Firmware Test wizard (FW-1 to FW-7, 2026-12-25)

Slice FIL-10 of `docs/developer/firmware-in-the-loop-design.md`
(section 5.2). Modules `fil/starter.py` (the model) and
`gui/firmware_wizard.py` (the dialog).

- **FW-1 The wizard offers what the scenario has.** That is each
  spacecraft's attitude flight software when the export can write it,
  and the wheel interface for all its wheels and for each wheel.
- **FW-2 One modal dialog with four steps.** A step opens only once the
  one before it is done: a choice, then a folder. Back keeps what was
  entered.
- **FW-3 Starter files never overwrite.** Each file is opened in the
  mode that refuses an existing one, and the wizard names what it kept.
  A wheel gets the interface header, a stub and a README. The attitude
  flight software gets the export's `fsw_adapter.c` and a README.
- **FW-4 The attitude starter reads the ports in a worker.** It needs a
  short Basilisk run, as the build does (FA8-2). The compiler for the
  review is looked up in a worker too.
- **FW-5 Create checks the project as the scenario does.** The project
  goes into a copy of the section, which is validated before the dialog
  closes. A wrong entry name shows the scenario's own reason.
- **FW-6 The project gets an id of its own.** It is made of the
  spacecraft and the wheel, with `-2`, `-3` and so on when taken. The
  folder is written relative to the scenario file when it lies next to
  it.
- **FW-7 The new project is a scenario edit.** The window puts the
  section into the Scenario area, so the scenario is unsaved, Undo takes
  it back, and Software › Firmware shows the project.
