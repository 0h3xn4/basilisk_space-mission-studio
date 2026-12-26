## Commands to the flight software and events back (SW-19, 2026-12-26)

- **CMD-1 Contract version 3, chosen by the program.** A program speaks
  version 3 only when it calls `fsw_set_commands` (or fills `COMMANDS` in
  Python). Every other program keeps its version 1 or 2 session, frame
  for frame.
- **CMD-2 A command is a frame of its own, not a port.** Ports are
  compared with the simulation's own modules at each step. A command has
  no such reference and comes rarely.
- **CMD-3 A command arrives before the step it is due at.** The program
  answers it before the step runs, so a run repeats exactly.
- **CMD-4 Wrong commands stop the run before its first step.** An unknown
  name or a wrong count of numbers is a mistake in the scenario. A
  refusal by the program is a result, so the run goes on.
- **CMD-5 The export's own program leaves the commands out.** It repeats
  the simulation's modules, which take none. A warning says how many were
  left out, so the scenario still runs with it.
- **CMD-6 Commands act in software-in-the-loop runs only.** A normal run
  has no external program, and its results do not change.
- **CMD-7 `fsw_init` now runs before the `HELLO`.** The program declares
  its commands there, and the `HELLO` carries them. The simulation sends
  nothing earlier than before.
