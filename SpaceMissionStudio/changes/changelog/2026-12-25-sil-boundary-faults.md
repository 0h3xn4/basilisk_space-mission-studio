### Added

- **Faults at the SIL boundary (FSW review slice SW-14).** The
  scenario's `firmware.sil` entry for a spacecraft can hold faults on a
  schedule. An input can be frozen, dropped, biased, noisy or delayed. A
  step can be left out, and a command can be held at its old value.
  Every SIL run of that spacecraft has them. The report lists each fault
  with the steps it acted, and the run's warnings say it had faults.
