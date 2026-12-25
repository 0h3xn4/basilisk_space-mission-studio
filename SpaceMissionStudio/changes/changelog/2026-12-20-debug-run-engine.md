### Added

- **Debug run, the engine part** (transparency release R5, slices
  TR-R5-01 to TR-R5-06, TR-R5-08, TR-R5-09, TR-R5-11 and TR-R5-12).
  `engine.run_control.DebugSession` pauses a run at a task step,
  steps it one task step, runs it to a time, to the next event or to
  the next Mission Sequence command, and continues it. Breakpoints stop
  it at a time, on an event (a pass starts or ends, eclipse entry or
  exit, a burn starts or ends, the attitude mode changes) or on a
  condition on a field of a message (above, below, crosses). While
  paused, the run's messages are listed with their producers and read
  with units, and the spacecraft states are read from the dynamics
  manager. The watch probe (`engine.watch_probe`) keeps each step's
  value of the watched fields. Cancel while paused ends the run at
  once. One session runs across the segments of a long run. A debug run
  that is not paused, and one that is paused and stepped, gives the
  series of a normal run bit for bit; a normal run builds no debug part
  (decision TR-4). The app's Debug Run, its controls and the Inspect
  panel follow in the next part of R5.
