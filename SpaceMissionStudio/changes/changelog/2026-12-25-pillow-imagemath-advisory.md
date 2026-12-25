### Security

- **pillow's CVE-2026-137940 is accepted, not reached.** ImageMath's
  integer divide and modulo can crash the process on a crafted 32-bit
  image. The fix, pillow 13.1.0, is not released yet, and the qualified
  Basilisk keeps pillow at 12.2.0. Nothing in the app, Basilisk or the
  other bundled packages calls ImageMath, so the advisory is accepted with
  that reason in `packaging/audit-exceptions.txt`.
