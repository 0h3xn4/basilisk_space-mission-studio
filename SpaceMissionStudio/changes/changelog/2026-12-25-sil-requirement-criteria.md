### Added

- **Requirement criteria for SIL runs (FSW review slice SW-11).** A
  scenario can list criteria for a spacecraft's SIL runs in
  `firmware.sil`. Each is a metric of a signal with a limit. The signals
  are the pointing and rate error, the wheel speed and its fraction of
  the limit, the wheels' momentum and the commanded torque. Every SIL run
  is judged on them.

  The comparison page shows a verdict table above the residuals, the
  `sil` summary lists the verdicts, and the report keeps them under
  `criteria`. A criterion that fails or has no value makes `sil` exit
  with status 5.
