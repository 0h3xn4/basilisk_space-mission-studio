## The tests of the C++ pages run on three runners (CI-12, 2026-12-29)

- **Decision CI-12: the step "The C++ pages in today's window" runs as
  three jobs of its own.** In the Linux C++ job it came after six other
  steps and took 29 to 52 minutes. On 2026-12-28 the job took 74 minutes
  on develop, and on PR 633 it passed its 75-minute limit.
- That was no hang. The last 8 % of the tests took 25 to 43 minutes in
  each run. The longest tests of the field forms came last there. In the
  Python suite they take up to 4 minutes each.
- Each of the three jobs builds the libraries again (about 2 minutes).
  It runs its share of the same tests, shared out by their measured
  time, the longest first (`pytest --shard K/3`, decision CI-5).
- A test that runs for over 10 minutes prints the stacks of its
  threads, so a real hang shows where it is. Each share also lists its
  15 slowest tests.
- The Linux C++ job without the step has a limit of 50 minutes, and
  each new job 40.
