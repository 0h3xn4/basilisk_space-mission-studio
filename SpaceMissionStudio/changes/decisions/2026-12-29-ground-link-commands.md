## 2026-12-29: ground link, commands and exact repeats (GL-38 to GL-47)

Milestone 3 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-38. A run takes no commands unless the user allows it.** It answers
  each command with `COMMANDS_OFF`. A ground tool that sends one by mistake
  then learns why nothing happens.
- **GL-39. The module that takes the commands runs first in each step.** The
  plan says right before the flight software. First in the step is one place
  for all commands: a wheel, an instrument and a program see the command in
  the same step.
- **GL-40. The code of a command is its place in the description.** The
  identifier of the description covers the list, so a code from another
  scenario is refused.
- **GL-41. `SET_DEVICE_POWER` switches the instruments and the
  transmitter.** Each has its own Basilisk module with an input for this. The
  plan also names loads. The constant load of a spacecraft is one module
  with one number, so it has no device to switch.
- **GL-42. Each instrument gets a power module that gives its power back
  while it is off.** The instruments' power is one load in the simulation.
  The new module adds exactly 0 while the device is on, so a run without a
  command has the same bits. It is there only in a run that takes commands.
- **GL-43. A SIL run has no `SET_WHEEL_AVAILABLE`.** The program does the
  flight software's work. The modules that read the message fly only as a
  reference beside it.
- **GL-44. There is one record for each spacecraft**,
  `ground_commands_<spacecraft>.txt`, in the form of the commands of a SIL trace. For one
  program, the two files are the same.
- **GL-45. The first step of a later segment of a long run takes no
  command.** It has the time of the last step of the segment before it. So
  each time in a record belongs to one step, and a repeat finds it again.
- **GL-46. The block `ground_link` is a part of the spacecraft** (schema
  45). Each spacecraft has its own packets and its own program. A name in it
  that the run does not have stops the run with a message, because a wrong
  name would else do nothing without a word.
- **GL-47. A command table that does not fit the program is an error.** It
  would show a number under a wrong name. A run without the program does not
  read the table.
