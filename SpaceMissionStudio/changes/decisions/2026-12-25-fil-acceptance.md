## Firmware in the loop: phase 1 acceptance (slice FIL-25)

- **FA-1 The end-to-end test runs every standard bench case of the
  reference firmware through the window's commands.** It goes from New
  Firmware Test... to Export Evidence... and reads the report back.
  **Why:** the 15 cases take about 7 s, so the whole workflow fits in
  one test. A case that breaks in the app then shows there.
- **FA-2 The measured times are for one computer and are dated.** They
  come from the reference firmware on a 4-core Intel Xeon at 2.1 GHz
  with Linux. zig's first build takes 38 s, as it builds its C library
  once. **Why:** a user needs an order of size, and a dated measurement
  says what it is.
- **FA-3 The screenshot is made by `capture_screenshots.py` from the
  tests' reference firmware.** **Why:** the documentation's images are
  all made by that script, so the next capture makes this one again.
- **FA-4 The screenshot showed two faults; one is fixed.** The plot
  drew the first line's name on the "0 s" label, as Qt's SVG renderer
  ignores `dx`: the name now has its full x. The project list cuts its
  Interface column and scrolls sideways. That stays for now, as the list
  shares its narrow panel with the tabs.
