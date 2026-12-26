## Firmware step-time budget (slice FIL-41)

- New `test_fil_budget.py`: the target step time is the host's times
  the scale, and overruns count the steps over the period. RW-11 has
  the budget criterion, and both metrics are in the catalogue. Section
  sizes are read from the host's ELF objects. Where zig is found,
  `fil size` measures the reference firmware on two microcontrollers
  and gates on `--max-flash`.
