## Firmware in the loop: battery and solar charge control (slice FIL-33)

- New `test_fil_power.py`: the interface's signals and sizes, the
  cells' voltages and the bus's currents. The panel's power and the
  stored energy are Basilisk's.
- With a compiler, the reference firmware passes PWR-01 to PWR-08 and
  holds the highest cell at its limit while the current tapers. A
  firmware without control fails the cases that say so.
- New in it: a power project is checked against its spacecraft, and the
  wizard offers the power control. `fil test` runs two cases and writes
  the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the magnetometer, the IMU, the star tracker and the power control.
