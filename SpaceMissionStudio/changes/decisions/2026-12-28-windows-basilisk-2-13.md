## The Windows version moves to Basilisk 2.13.0 (2026-12-28)

- **WIN-11 (a second archive):** the Windows version starts from the
  prerelease `windows-stack-2`. It holds Basilisk 2.13.0 and MuJoCo
  3.17.0, compiled with GCC from their source releases, without a change
  to Basilisk. Python, Qt and the other libraries are those of
  `windows-stack-1`, except Pillow, which is 13.0.0.
- Basilisk 2.13.0 puts most of its modules into four libraries. The
  script that gives this build the official package's file list knows
  that the library of the camera modules is a part of `bsk-opnav`.
- Checked on Windows before the archive was published: NumPy's and part
  of pandas' own tests, the archive alone on a path with a space, the
  bundle of the setup program with its licence check, and the app's own
  tests (11,911 passed).
