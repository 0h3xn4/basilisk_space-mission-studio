## Firmware in the loop: the report and the evidence (FR-1 to FR-7, 2026-12-20)

No test checks less than before.

- New: `test_fil_report.py`. The reference firmware's cases give one
  verdict row and one trace per criterion. A case whose program is
  missing is an error with no series. The evidence folder holds the
  files of design section 9.5, and each CSV file has a row per step.
  The HTML page fetches nothing and runs nothing. A file of another
  format or a newer version is refused, and the plots keep a one-step
  spike.
