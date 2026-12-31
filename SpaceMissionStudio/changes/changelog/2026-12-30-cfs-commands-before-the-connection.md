### Fixed

- **A command to NASA cFS can no longer go out too early.** On **Run › Run**,
  **Send a command...** and **Start the plan** were on before cFS was
  connected, and a command sent in that time was lost. Both are now off until
  cFS is connected and the run has started. The window says why they are off,
  also in a run without its cFS and in a run that repeats a record. The
  window to choose a command closes when the run ends.
