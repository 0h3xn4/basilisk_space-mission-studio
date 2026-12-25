### Added

- **A 32-bit build beside the 64-bit one (slice FIL-40).**
  `fil test --also-32-bit` builds the firmware a second time as a
  32-bit program and runs the same cases with it. The report and its
  page show both verdicts side by side and name each case that
  differs. A `long` or a pointer that wraps on a 32-bit device then
  shows up on your computer.
