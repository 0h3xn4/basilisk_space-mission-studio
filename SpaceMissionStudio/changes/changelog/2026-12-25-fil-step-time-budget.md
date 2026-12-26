### Added

- **Step-time budget for firmware tests (slice FIL-41).** Two metrics
  take a host-to-target scale. `target_step_time_p99` estimates the
  step time on the device. `budget_overruns` counts the steps that
  would not fit in one device period. Case RW-11 checks the overruns.
- **`fil size`.** It compiles a firmware project's own C files with zig
  for a microcontroller (a Cortex-M0+, M3, M4, M7 or 32-bit RISC-V).
  It prints their code and data sizes, and `--max-flash` gates on the
  total.
