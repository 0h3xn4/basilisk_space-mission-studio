### Changed

- **A failed SIL run says where, how and with which inputs** (FSW
  review SW-03, FSW-UX-08 and FSW-UX-13). A crash is named by its
  signal or Windows exception ("segmentation fault (SIGSEGV, signal
  11)", "access violation (0xC0000005)"), not "status -11", with the
  time and the step ("at t = 30 s, step 31"). `sil` lists the inputs the
  program received at that step and the file that keeps the program's
  whole output (kept when a run fails). `sil --report` and
  `--residuals-csv` are now written when the run fails too, for the
  steps run before it: the report has `"completed": false` and its first
  warning gives the reason. Its keys are unchanged. The exit status
  stays 1. When the program wrote no output at all, the summary says "no
  output written by the flight software" instead of "largest |residual|
  0"; when every step missed the deadline, it says so. The exit status
  without `--max-error` is unchanged. In the app, the comparison on
  Exports › Flight Software shows the step the run stopped at, a **Last
  inputs** tab and where the whole output is; **Save report...** writes
  the reason as the report's first warning too.
