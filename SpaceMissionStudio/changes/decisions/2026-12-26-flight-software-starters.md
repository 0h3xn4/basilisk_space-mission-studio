## Flight software starters and machine-readable interfaces (SW-17, SW-18, 2026-12-26)

- **FSX-1 The Python starter speaks the contract itself.** `sms_sil.py`
  uses the standard library only and follows `SIL_CONTRACT.md` version 1.
  It is a third implementation of the contract, and the loop tests run it
  over TCP and the pipe. A binding to the C harness would need a compiler,
  which the starter is there to avoid.
- **FSX-2 A `.py` program runs with the app's own Python** (`sil.program`),
  unbuffered and without `__pycache__`. The user needs no Python
  installation and gets NumPy. The SHA-256 the user confirms is of the
  chosen file. The manual says that it does not cover the files it imports.
- **FSX-3 C++ is off until asked for.** `FSW_BUILD_CPP` defaults to off, so
  an export still builds on a computer with a C compiler only.
- **FSX-4 The export format number stays 1.** The new files change no
  existing file's meaning. A higher number would mark every export stale.
- **FSX-5 XTCE describes packets, not C structs.** A C payload is
  little-endian with padding, which ground software does not read. One
  packet per port, big-endian and packed, is what the telemetry link of
  SW-21 will send. The root container is named `CCSDSPacket`, the name
  XTCE readers look for first.
