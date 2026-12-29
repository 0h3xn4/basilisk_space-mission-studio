## 2026-12-29: ground link, the window (GL-54 to GL-62)

Milestone 5 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-54. The window does not remember that the link was on.** Each start of
  the app begins without it, because a run with the link waits for a ground
  tool. It remembers the transport, the port and the other choices.
- **GL-55. The window reads the link with a timer, four times a second.** The
  C++ part gives a copy of its counters and lists. A thread in Python would
  add a second reader and make nothing faster.
- **GL-56. A child process makes the files and the list of packets.** Both
  build the simulation, which takes seconds and would stop the window.
- **GL-57. Scenario › Ground link is a page of tables in Python**, like
  **Software › Modules and modes**. It is not one of the forms in C++: it has
  no work that takes time.
- **GL-58. The how-to is in the app, and Run › Run opens it.** It is the first
  page that a new user of the link needs, also without a network.
- **GL-59. No ground link in a Monte Carlo, a sweep, a solve or a debug run**,
  and none when one case of them runs again. Many runs cannot share one port.
  A debug run stops for the user, and the ground tool would show a run that
  stands still.
- **GL-60. "Repeat with these commands" sets up the next run and does not
  start it.** The user sees what the run will use, then presses **Run**.
- **GL-61. The link frees Python's lock while it waits.** It waits for a ground
  tool to connect, or for one that reads slowly. Before, the window stood still
  for that time and its button **Start without it** did not work.
- **GL-62. The commands of a run of the window are kept** in
  `~/.spacemissionstudio/ground_commands`, one folder for each run, the newest
  only. The commands of a SIL run are beside its traces, as with `sil`.
