## Firmware in the loop: data handling on Basilisk's store (slice FIL-35)

- New `test_fil_data_handling.py`: the interface's signals and sizes,
  the ledger's rule, and a bit flip in an integer input. Basilisk's
  store fills at the instruments' rates and the link empties it; the
  ledger follows it.
- With a compiler, the reference firmware passes DHS-01 to DHS-06, one
  test each, and deletes the least important partition to keep the
  camera's data. A firmware that keeps everything fails the cases that
  say so.
- New in it: a data handling project is checked against its
  spacecraft, and the wizard offers the data handling. `fil test` runs
  two cases and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the data handling.
