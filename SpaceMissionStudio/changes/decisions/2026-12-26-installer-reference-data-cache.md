## The installer builds take the reference data from the Actions cache too (CI-10, 2026-12-26)

- **Decision CI-10: the release workflow (Linux and Windows) and the
  Windows installer workflow restore the reference data through
  `.github/actions/sms-reference-data`, as the test jobs do (CI-9).**
  The runner's Python gets Basilisk and the tool only for that action.
  The action's folders then go to `packaging/bundle_python.py` as
  `SMS_SUPPORT_DATA_SEED` and `SMS_EARTH_ORIENTATION_SEED`.
- **The bundle does not change.** `bundle_python.py` uses a seeded
  support-data file only when it matches Basilisk's registry checksum
  or `kernels.KNOWN_SHA256`, else it downloads the file. It still
  downloads the Earth orientation files from NAIF first. Only when NAIF
  does not answer after four attempts does it install the seed's files.
  It checks each one against the SHA-256 of its manifest and keeps its
  NAIF address as the source, with a warning in the log.
- **Never worse than before.** The new steps may fail
  (`continue-on-error`). Then `bundle_python.py` downloads everything,
  as before. A build without the variables, such as a local `.deb`
  build, also downloads everything.
- **The case.** On 2026-12-26 the installer build on develop e3765f7
  failed twice. First NAIF did not answer, then raw.githubusercontent.com
  answered HTTP 503 for two support-data files.
