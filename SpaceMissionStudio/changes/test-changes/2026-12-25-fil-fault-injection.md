## Firmware fault injection (slice FIL-42)

- New `test_fil_faults.py`: bit flips of integers and floats, and
  encoder faults that hold or zero the readings. Also a current bias,
  friction that never reverses the wheel, and the schema's refusals.
- Changed in `test_fil_rw_cases.py`: the library has RW-13 to RW-16,
  and the reference firmware passes them. New: on the bench, a stuck
  encoder holds its readings and a seized wheel stands still. A bias
  moves the measured current, and a bit flip corrupts one command.
