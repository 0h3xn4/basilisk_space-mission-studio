## 2026-12-29: cFS in the window

Milestone M3 of `docs/cfs/CFS_PLAN.md`, section 10. These choices are new, or
differ from the plan:

- **CFS-36 A run of the window with cFS has a process of its own.** The window
  computes in Python, and a step of the run waited up to 1.5 s for it. In its
  own process, a step starts 0.2 ms late while the window is busy. The run
  sends its results and the state of the link through a pipe. The process
  ends with the run.
- **CFS-37 No garbage collection of Python over the whole run.** To look at
  all objects took 0.1 s, and a step waited for it. The objects that are there
  before the first step are left out (`gc.freeze`) until the run ends. The
  largest delay went from 65 ms to 0.4 ms in a run of 20 s.
- **CFS-38 Only a single run can have cFS in the window.** A Monte Carlo
  batch, a sweep or a debug run does not go at real time. A SIL run follows
  with milestone M4.
- **CFS-39 A run has cFS or a ground link in the window, not both.** Two
  sources of commands in one run have no clear order. The run does not start
  and names the switch to turn off. A ground tool can get a copy of the
  messages.
- **CFS-40 No live 3D View in a run with cFS.** The view needs the run in the
  process of the window. The switch is off, and it says why.
- **CFS-41 The app remembers the ports, not the switch.** So the app never
  opens a connection that the user did not ask for in this session.
- **CFS-42 The rows on the Timeline come with milestone M5.** The mode changes
  of a run are there already. Results › cFS lists the commands and the events.
  M5 adds the stored commands and the limits, and the rows need both.
- **CFS-43 The window shows the octets of a command before it sends it.** The
  user can compare them with those that an app of cFS makes.
- **CFS-44 The journal has what the mode switch reads.** Template 56 is the
  first template with pointing modes. It showed that the script export left
  out the switch. The journal now has each message and value of it.
