## A user's own control law in C (2026-12-30)

The third of the three steps that the owner approved on 2026-12-30: choose,
design, program. The approval covers the optional addition to the scenario
file.

- **CTL-9: the user writes the law only, and the app's flight software calls
  it.** A firmware project can have the interface `control_law` (schema 48).
  The app generates the spacecraft's flight software as the export does. The
  module `userController` takes the place of the control modules and calls
  `control_law_init` and `control_law_step`. The other way was a new link
  for the torque alone. It would need a second contract, and the program
  could not go to a flight computer as it is.
- The program keeps the ports and the configuration digest of the export.
  Therefore it flies in a SIL run without a change there, and a program built
  before a change of the scenario is reported as stale.
- A low-pass filter of the chain stays after the law, because it is a choice
  of the scenario. A telemetry port of a module that is gone stays too, and
  reads "not written".
- The app's files compile with the flags of an export. The user's warnings
  are for the user's file.
- The starter is a law that works, not an empty function. Its gains are
  those of the controller that the spacecraft has. So the first flight shows
  that the chain works, before the user changes anything.
- **CTL-10: the controller test flies the user's programs.** A firmware
  project that is the control law, or the whole attitude flight software, has
  a tick under **Your programs**. It is built for the test's own scenario,
  in a folder of its own, so the project's last build stays. It has no
  calculated delay margin.
- **Use this controller** stays off for a program. It would need a run that
  starts the user's code without a question. The whole mission flies with a
  program in SIL mode, where the user agrees to it.
