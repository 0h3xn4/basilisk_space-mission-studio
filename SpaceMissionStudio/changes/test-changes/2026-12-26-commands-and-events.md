## Commands and events between simulation and flight software (SW-19)

- `tests/test_sil_contract.py`: contract version 3 now exists, so the two
  checks of an unknown version use version 4.
- `tests/test_fil_schema.py`: an empty `firmware.sil` entry is refused
  with "give at least one criterion, fault or command".
