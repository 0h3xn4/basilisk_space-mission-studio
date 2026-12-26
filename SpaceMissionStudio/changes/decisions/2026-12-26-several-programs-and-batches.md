## Several programs in one run, and in Monte Carlo batches (SW-25, SW-24, 2026-12-26)

- **SSC-1 One link and one process per program.** Each program keeps the
  contract as it is and knows one spacecraft. A single program for a
  constellation is then only several copies of it.
- **SSC-2 The first program's report holds the others.** `sil --report`
  gains `others` only with several programs, so every other report file is
  unchanged.
- **SSC-3 One failure stops the run.** The spacecraft can depend on each
  other, so the rest of the run would show nothing reliable.
- **SMC-1 A batch draws the simulated world only.** The program keeps the
  settings it was built with, as on a real spacecraft.
- **SMC-2 The same draws with and without a program.** The bridge between
  the simulation and the program takes no random seed. Case 7 then has the
  same world in both batches.
- **SMC-3 Results of the loop are outcomes of the batch.** The statistics,
  requirements, plots and tables of a batch then work on them without a
  second kind of report.
- **SMC-4 The program's SHA-256 is fixed when the batch starts.** A new
  build during the batch fails the cases after it. One batch then never
  mixes two programs.
- **SMC-5 No cases added to such a batch.** The program can have changed
  since. A new batch is the safe way.
- **SMC-6 No Mission Sequence.** A SIL run has none either, so the app
  refuses the batch and names the reason.
