## A user's own control law in C (2026-12-30)

- New: `tests/test_own_law.py`: the flight software around the law, and the
  starter beside the controller that it took its gains from. It also covers a
  law that gives no number or does not build, the warnings, the file and the
  command line.
- `tests/gui/test_controller_choice.py`: the tick of a program, what the test
  gets, and why its row cannot be used as a controller.
- `tests/gui/test_firmware_wizard.py`: from **Control law in C...** to a
  project that is ticked, and **Fly in SIL Mode...**. The wizard lists the
  control law after the attitude flight software.
- `tests/gui/test_firmware_page.py`, `tests/test_fil_starter.py`: the new
  text and the new entry of the list.
- `tests/data/scenario_hashes.json`: the schema version of each template.
