### Added

- **Each SIL run is recorded and can be replayed offline** (FSW review
  SW-08, FSW-UX-11). The app records every SIL run, also a failed one,
  in `~/.spacemissionstudio/sil-runs` and keeps the newest 10. A run
  folder holds the inputs that the program received, its answers and
  the reference answers of the simulation, in the export's trace format,
  with the report and the program's output. **Replay Offline** on the
  comparison's **Program output** tab runs the recorded steps again
  without the simulation and says if the answers are the same. **Copy
  Replay Command** gives the command to run it under a debugger. On the
  command line, `sil --trace-dir DIR` records a run.
