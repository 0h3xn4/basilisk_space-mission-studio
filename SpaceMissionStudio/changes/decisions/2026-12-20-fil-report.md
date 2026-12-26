## Firmware in the loop: the report and the evidence (FR-1 to FR-7, 2026-12-20)

Slice FIL-18 of `docs/developer/firmware-in-the-loop-design.md`
(sections 9.4 and 9.5). Module `fil/report.py`; ICD section 5.3.3.14.

- **FR-1 The report is strict JSON, format `fil_report` version 1.** A
  value that is not finite is `null`. A reader refuses another format
  and a newer version, as the other report files do.
- **FR-2 Each verdict row holds the trace of its metric.** The trace
  names the equation `fil.<metric>`, so the report says how each value
  was computed (design section 14).
- **FR-3 The offline page draws its plots as inline SVG.** Plotly needs
  a script, and the page must run nothing. Each line keeps at most 640
  points, the minimum and maximum of each of 320 buckets. So a single
  slow step still shows on the step time plot.
- **FR-4 A limit "acted" on a step when the series shows it.** The
  drive's limits come from the series `drive_limits`. The wheel's
  `u_max` acts when the motor torque is above it, and `Omega_max` when
  the speed is at 99.9 % of it or more.
- **FR-5 The interface files are generated again, not copied.** The
  header and the interface ICD depend only on the interface, so the
  folder needs no build folder.
- **FR-6 `provenance.json` holds the `firmware` block of each case
  for now.** The block names the interface, build key, program hash,
  compiler, device period and isolation. The full run provenance comes
  with the transparency hooks (slice FIL-23).
- **FR-7 The Report tab and Export Evidence wait for the Firmware tab.**
  The design puts them on the Firmware tab (slice FIL-09), and the
  command `fil test --out` comes with slice FIL-21. This slice gives
  the module they will call.
