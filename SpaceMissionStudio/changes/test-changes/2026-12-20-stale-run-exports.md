## Stale mark in OEM and CSV exports (DEC-11546, 2026-12-20)

- `tests/test_output_provenance.py`: new `test_an_oem_and_a_csv_of_a_run_older_than_the_editor_say_so`. A run marked older than the editor gets the STALE line first in its OEM COMMENT lines, its CSV comments and a written CSV file; with no mark or a True mark it gets none. It fails on the old code (no `STALE_LINE`, no line in the OEM).
