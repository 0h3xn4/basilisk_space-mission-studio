## The tests of the C++ pages run on three runners, and template 51 on Windows (CI-12, 2026-12-29)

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
- **The rod command of template 51 is held to 1 % on Windows.** On
  develop d2e76b73 it moved by 7.47e-4 of its scale on one Windows
  runner, where the template is held to 5e-4. On another runner the same
  tree gave 0. On Linux a start changed by 3e-14 of itself moved it by
  1.86e-3 (PR 632). Its rods solve an ill-conditioned field-rod system,
  as in templates 33 and 34. A step that does not converge comes at
  another time, and the command differs for that step.
- Only the rod command gets the wider tolerance, about ten times the
  measured move and at most 1 % (`CROSS_LIBRARY_SERIES` in
  `tests/golden_capture.py`). The template's other outputs keep 5e-4,
  and Linux keeps 1e-5. The spread in the log still shows the full move.
- **No other template with rods needed it.** We read 9 Windows runs of
  2026-12-28 and 2026-12-29. Templates 13, 21, 23, 26, 27, 34 to 36, 48
  and 52 had a spread of 0 there. Template 33 had 5.17e-5, against its
  limit of 1e-3.
