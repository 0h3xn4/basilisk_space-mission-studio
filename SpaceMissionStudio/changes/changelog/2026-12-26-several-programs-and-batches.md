### Added
- **Several spacecraft with flight software in one SIL run.** **Also fly**
  on the SIL form adds the program of each other spacecraft, and so does
  `sil --also SPACECRAFT=PROGRAM`. All programs step together. Each
  spacecraft has its own comparison, criteria and record (SW-25).
- **Your flight software in every case of a Monte Carlo batch.** Tick **Fly
  every case with your flight software in the loop**, or use `monte-carlo
  --sil SPACECRAFT=PROGRAM`. The largest residual, the dropped steps and
  the requirement criteria become outcomes of the batch. A case whose
  program crashes is a failed case with its reason in
  `run<N>.flight-software.txt`. **Run this case** flies it again with the
  program (SW-24).
