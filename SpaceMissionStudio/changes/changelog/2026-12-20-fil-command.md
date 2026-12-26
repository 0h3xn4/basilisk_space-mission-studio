### Added

- **The command `fil`: build and test firmware from the command line**
  (slice FIL-21). `fil build` builds a firmware project of the scenario
  and prints the build key, the program and its SHA-256. `fil test`
  runs its bench cases, and `--out DIR` writes the evidence folder.
  `fil report` prints a saved report. `--expect-sources build.json`
  refuses code that differs from a known build, before anything is
  compiled. A failed case gives exit status 5.
