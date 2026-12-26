### Added

- **The report of a firmware test and its evidence folder** (slice
  FIL-18). The report lists each criterion's value, limit, margin and
  verdict, with how the value was computed. It also names the build,
  the program's SHA-256 and the limits the plant applied. The evidence
  folder holds `fil_report.json`, an offline HTML page with plots, a
  CSV file per case, the build record and the interface files. The
  command and the button that write it come in later slices.
