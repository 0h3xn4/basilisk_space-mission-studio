## Firmware in the loop: phase 1 acceptance (slice FIL-25)

- New `tests/gui/test_firmware_end_to_end.py`: New Firmware Test...
  adds a wheel project for the reference firmware. Run Firmware Tests
  builds it and passes every standard bench case. Export Evidence...
  writes the folder, and its report reads back.
- New in `test_fil_report.py`: each line's name in a plot has its x in
  full, with no `dx`, and clears the time axis's first label.
