## 2026-12-29: cFS, the packages (CFS-69 to CFS-73)

Milestone M7 of `docs/cfs/CFS_PLAN.md`.

- **CFS-69. The check of the packages looks for code of cFS too.**
  `packaging/check_no_ground_tool.py` finds the program `core-cpu1`, the
  headers of cFE and OSAL, and the notice at the start of each source file of
  cFS. It runs for the wheel and for both installers, as for the ground tools.
- **CFS-70. The how-to asks for the reference data.** A trial with a new
  installation stopped at the first run. The support data and the space
  weather are not in the packages (Q-02). The page has the same step as the
  how-to for the ground tools (GL-66).
- **CFS-71. The numbers of a record are read with `std::from_chars`.** With
  GCC 13, `std::strtoll` asks for glibc 2.38, and the package promises 2.34.
  The build of the package found this and stopped.
- **CFS-72. `Ctrl+C` ends a run with cFS at its next step.** A run is one
  call into Basilisk, and Python acts on `Ctrl+C` only after it. At real time
  that was up to the whole length of the run. A thread now waits for the
  signal and ends the run (`cfs/interrupt.py`). A run without cFS is not at
  real time and stays as it was.
- **CFS-73. Template 56 has a radio link and a station in Tokyo.** Its camera
  wrote data that no station could receive, and the summary of the scenario
  warned about that. Tokyo has a pass in the 15 minutes. The attitude, the
  battery and the mode changes have the same bits as before.
