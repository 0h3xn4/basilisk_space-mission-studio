## Thermal solves stored with their runs (KS-01 to KS-07, 2026-12-25)

Thermal coherence review S6 (backlog package P8). A solve takes up to
minutes, and it was kept for the session only. A saved run came back in
a later session without its thermal results. The coordinator picked
"store and replay" on 2026-12-25, under Burki's standing permission.

- **KS-01 A solve on a saved run is stored in the run's folder.** It
  goes in `thermal/`, one JSON record and one compressed NumPy file per
  spacecraft, written in a worker. A solve on a run still being saved
  waits for the save. A run kept for the session only stores nothing.
  A failed store is logged; the run and the page are not affected.
- **KS-02 Store the solve, replay the rest.** The record keeps each
  case's temperatures over time, the heater and heat pipe states, how
  the solve converged and the sized heater powers. It also keeps the
  scenario solved. Showing it prepares the run again and builds each
  case from the stored solution instead of solving it. **Why:**
  everything the page shows is computed from those on the run, so the
  record stays small and the result is the solve's own.
- **KS-03 A meshed case stores its element temperatures.** The case
  keeps the solver's own solution per element beside the per-node one,
  so a stored meshed solve replays exactly. It costs about twice the
  element field's memory.
- **KS-04 A stored solve that no longer matches is out of date.** The
  status line says "Out of date" when another app version solved it. It
  also says so for a solve on another scenario than the run's, unless
  its thermal model was edited on purpose. A thermal model changed since is said as for
  any solve. **Why:** a stored solve must never pass for current
  temperatures.
- **KS-05 Kept solves lists the stored solves.** The open scenario's
  saved runs with a stored solve are listed after the session's own,
  unless the session already keeps that run and spacecraft.
- **KS-06 Records that do not fit are refused whole.** A record of
  another format or a case not in the model gives a message. So do
  temperatures that do not fit the network and a file that does not
  read. Nothing is
  shown in part.
- **KS-07 Additive.** A run saved again keeps its stored solve. A run
  without one opens as before, and the run's own files are unchanged.
  The scenario format does not change.
