### Added

- **Your own attitude flight software, built in the app** (slice
  FIL-08). A firmware project with the interface `attitude_fsw` holds
  your version of the export's `adapter/fsw_adapter.c`. `fil build`
  writes the rest of the adapter into its own build folder, builds
  `fsw_adapter_host` and prints the `sil` command that flies it. Your
  folder is never written to.

### Changed

- **A program that the app built runs without the trust tick.** The
  program must come from the app's own build and still have the SHA-256
  of its build record. The SIL form then shows a line in place of **I
  trust this program**. A program that you pick or build elsewhere still
  needs the tick.
