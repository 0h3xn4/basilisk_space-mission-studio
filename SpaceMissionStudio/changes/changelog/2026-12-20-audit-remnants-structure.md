### Changed

- **No import cycles are left in the package, and no GUI test calls a private handler** (audit 2026-12
  CQ-04 and CQ-10, closed). Nine import cycles are broken: shared pieces moved to lower modules
  (`model3d/part_frames.py`, `gui/mission_view_payload.py`, `gui/restart.py`) or are handed in (the
  service class to a long run; the `config` package wires its registry and models). The 158 GUI test
  calls of `._on_...()` handlers now click the button, trigger the action or emit the signal the handler
  is connected to, so a control that is no longer connected fails its test. Nothing the user sees changes.
