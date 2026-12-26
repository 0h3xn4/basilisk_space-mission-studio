## Firmware in the loop: the command line (FC-1 to FC-8, 2026-12-20)

No test checks less than before.

- New: `test_cli_fil.py`. `fil build` prints the key, the program and
  its hash, and reuses the build. `fil test` writes the evidence, and a
  failed case gives status 5. `--expect-sources` refuses changed code
  before it compiles. `fil report` prints a report and writes its page.

- The refusals: an unknown project, device or case, a scenario without
  a project, and no compiler (status 2).
