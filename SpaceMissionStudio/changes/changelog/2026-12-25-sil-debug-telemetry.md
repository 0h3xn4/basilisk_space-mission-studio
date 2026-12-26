### Added

- **Debug values from the flight software (FSW review slice SW-12).**
  Exported flight software can call `fsw_debug("name", value)` to watch
  a value of its own. The harness prints it with the step's time. The
  SIL comparison then plots each name in its Residuals tab, the summary
  lists the names, and the report keeps the values under `debug`. The
  SIL contract, the answers and the residuals do not change.
