## SIL test API and CI outputs (slice SW-13)

- New `test_junit.py`: the XML counts each outcome and keeps each
  message. Characters XML cannot hold are left out, and the summary has
  the verdict, the counts and one row per case.
- New in `test_sil.py`: `run_until` stops at its time, and the checks
  hold or name the sample that broke them. `sil --tests` writes JUnit
  and a summary with a passed, a failed and a broken test, and exits 5.
- Changed in `test_cli_fil.py`: the failing case is a JUnit failure and
  a summary row.
- New in `test_sil.py`: the app's run worker runs a test file on the
  finished run and keeps each verdict; a file that cannot load is one
  error, and the run stands.
- New in `gui/test_sil_widgets.py`: a test file on the SIL form needs
  its own tick, and the comparison lists the checks' verdicts.
