## SIL debug telemetry (slice SW-12)

- New in `test_sil.py`: template 07's exported flight software sends two
  debug values each step. The run keeps both as series with the step
  times and a cleaned name. The answers stay exact, the Program output
  has no debug lines, and the values plot in the Flight software group.
  The report's JSON reads them back.
- New in `test_sil_contract.py`: the parser reads the debug lines,
  counts broken ones and keeps to its limits.
