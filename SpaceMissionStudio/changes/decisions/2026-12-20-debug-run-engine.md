## Debug run, the engine part (DR-1 to DR-12, 2026-12-20)

Transparency release R5 (`docs/developer/transparency-design.md`
section 6, slices TR-R5-01 to TR-R5-06, TR-R5-08, TR-R5-09, TR-R5-11
and TR-R5-12). No decision of the owner was needed: TR-4 and the
choices of section 9.1 apply.

- **DR-1 The run pauses in the watch probe, after the task step.** The
  probe (`engine.watch_probe`) is the last model of the dynamics task.
  In its `UpdateState` the session waits for a request. Every other
  model of the step has run, so the messages and states are those that
  a run ending at that time leaves. The plain run, the Mission Sequence
  and the long run keep their loops unchanged. Basilisk is not changed.
- **DR-2 The debug parts are built in `initialize()` only when
  `SimulationService.debug` is set** (TR-4): after the random seeds and
  the live 3D probe, so the probe has no seed and is not in the
  provenance. A test checks that a normal run builds no probe and no
  Cancel event. `long_run.run_segmented` takes the session and gives it
  to each segment.
- **DR-3 Cancel is a terminal Basilisk event checked every 64 task
  steps** (`CANCEL_CHECK_STEPS`). Without it, Cancel waited for the end
  of the run's chunk (1/60 of the run). An event checked at every step
  made `ExecuteSimulation` loop once per step: about 0.2 ms per step,
  40 % slower on template 06 (0.1 s step). Every 64 steps costs little
  and ends a cancelled run within 64 steps.
- **DR-4 A watch is one number of one linked message**: the module key
  and output name of `engine.pipeline.snapshot`, the payload field and,
  for an array, the element. A read of an unlinked output links it and
  can change the run, so the probe refuses it and says why. Each step's
  value is kept up to 100,000 values; then every second value is
  dropped and the stride doubles, so the whole span stays.
- **DR-5 Reads of the run go through `DebugSession.submit`**, on the
  worker thread, only while the run is paused. Basilisk is not
  thread-safe. A request while the run goes is refused with "pause it
  first".
- **DR-6 Breakpoints are checked by the probe, not by Basilisk
  terminal events.** A terminal event ends `ExecuteSimulation` early;
  `run_live` and the Mission Sequence then take the chunk as done, and
  the sequence's event propagate reads its own event's `occurCounter`.
  A pause inside the probe does not end the call, so these loops do
  not change. The events are edges from one step to the next, read
  from linked messages: a pass (the access message's `hasAccess`), the
  eclipse (`shadowFactor` below 1, the rule of `engine.events`), a burn
  (a thruster's `thrustFactor` above 0, and each impulsive burn of the
  Mission Sequence) and the attitude timeline's entry. This replaces
  the backlog's "Basilisk terminal events told apart by
  `occurCounter`" for TR-R5-11.
- **DR-7 A condition holds at the step where it becomes true.** Above
  and below stop when the value starts to be above or below the value
  (also at the first step checked), not at each step after. Crosses
  stops when two steps lie on the two sides of the value, or a step
  reaches it.
- **DR-8 The cost per step is measured and shown**
  (`DebugSession.cost_per_step_us`, waits left out). On template 06 in
  a 4-CPU container: the probe alone 8 us per step (the run 5 % slower
  than a normal run); with one watch on the spacecraft state and one
  condition, 50 us per step (18 % slower). The design estimated 20 us
  for a breakpoint; the read of a SWIG payload costs most of it.
- **DR-9 States are the hub's four states** (position, velocity,
  attitude, body rate) from the dynamics manager. Basilisk's state
  container cannot be listed through SWIG; the other states (wheel
  speeds, fuel) are in the messages.
- **DR-10 Units of payloads without a vendored header.** The payload
  reader takes units from the C headers that `fsw_export` vendors. For
  the payloads a debug run reads most and that have none (spacecraft
  state, eclipse, access, planet state, atmosphere, battery, mass
  properties), `run_control.PAYLOAD_UNITS` gives them, as Basilisk
  2.12's headers say.
- **DR-11 The time of a stop is the series' time** (nanoseconds times
  1e-9, as the recorders give it), plus a long run's offset. Its UTC
  comes from `engine.time_system.elapsed_to_utc` (the simulation counts
  TDB seconds), rounded to the millisecond.
- **DR-12 Where a debug run can stop first.** With "stop at start", at
  t = 0 after the first task step (the spacecraft writes its first
  state then). A Mission Sequence stops before a command through
  `MissionEngine`'s `on_step`, between two `ExecuteSimulation` calls,
  so `mission_engine.py` does not change.
