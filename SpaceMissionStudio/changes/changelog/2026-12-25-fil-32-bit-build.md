### Added

- **A 32-bit build beside the 64-bit one (slice FIL-40).**
  `fil test --also-32-bit` builds the firmware a second time as a
  32-bit program and runs the same cases with it. The report and its
  page show both verdicts side by side and name each case that
  differs. A `long` or a pointer that wraps on a 32-bit device then
  shows up on your computer.
- **Fixed-point checks (slice FIL-40).** `fil size --fixed-point`
  compiles the firmware for a Cortex-M0+, which has no floating-point
  unit. It lists each implicit conversion and each floating-point
  function the code calls, and exits with status 5 when there is any.
