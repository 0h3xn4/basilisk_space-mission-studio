### Added

- **Write your flight software in Python or C++** (FSW review SW-17).
  The export of a spacecraft's flight software has two new starters
  beside the C adapter, with the same ports. `python/fsw_starter.py`
  needs no compiler: choose the file as the program of a SIL run, and
  the app runs it with its own Python. `cpp/fsw_starter.cpp` builds with
  `-DFSW_BUILD_CPP=ON`. An exception in either stops the run, and the
  app shows its text.
- **The flight software's interfaces for other tools** (FSW review
  SW-18). The export has `icd.json`, the interface document as data, and
  `icd.xtce.xml`, one CCSDS packet per message in XTCE 1.2 for ground
  software. Exports made before stay up to date.
