### Added

- **Firmware in the loop: Monte Carlo of bench cases** (slice FIL-20). A
  case with spread plant values runs as many times as you ask, each run
  from its own seed. Each criterion gets its pass rate, its worst run and
  percentiles. Two checks find faults one run cannot show: state that
  survives a reset, and code that does not repeat bit for bit.
  `fil_report.json` gives the runs, draws and statistics of such a case.
