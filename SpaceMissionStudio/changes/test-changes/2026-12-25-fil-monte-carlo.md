## Firmware in the loop: Monte Carlo of bench cases (FMC-1 to FMC-6, 2026-12-25)

No test checks less than before.

- New: `test_fil_monte_carlo.py`. The draws follow the seed and stay in
  their bounds. The bit-for-bit check leaves out the host's timing. The
  reference firmware passes every run, with statistics and no finding. A
  firmware whose step counter survives a reset is found. The report
  carries the runs, draws and statistics.
- New data: `tests/data/fil/rw_static_state/rw_firmware.c`, the
  reference firmware with that one fault.
