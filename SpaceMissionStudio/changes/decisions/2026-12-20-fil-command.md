## Firmware in the loop: the command line (FC-1 to FC-8, 2026-12-20)

Slice FIL-21 of `docs/developer/firmware-in-the-loop-design.md`
(sections 9.5 and 12.1). Modules `fil/project.py` and
`commands/firmware.py`.

- **FC-1 `fil build`, `fil test` and `fil report`.** `--project` may be
  left out when the scenario has one project. `--device` defaults to
  the first wheel the project runs on. `--compiler` takes a command or a
  path, as the compiler setting does.
- **FC-2 A device build links the math library on Linux and macOS.**
  C code calls `fabsf` and `sqrtf`, and the scenario section has no
  libraries field. MSVC needs no such library.
- **FC-3 Each project builds in its own folder.** The folder is
  `<app data>/fil/projects/<id>-<8 hex digits>/builds`, where the digits
  come from the scenario's path. Two scenarios with a project of the
  same id keep their builds apart.
- **FC-4 A project without cases runs the standard cases.** These are
  the cases of its interface, RW-01 to RW-11 for the wheel. `--case`
  keeps only the cases it names, and an unknown one is refused.
- **FC-5 `--expect-sources` compares the user's files only.** The files
  the app writes under `fil_gen/` are left out. The check runs after
  the snapshot and before the first compile. A difference names the
  changed, new and missing files, and no build folder is made.
- **FC-6 The exit statuses follow ICD-02.** 1: a project, device or case
  that is not there, or a refused flag. 2: no compiler, or no
  Basilisk for `fil test`. 3: the build failed. 5: a case failed or
  ended in an error, or the sources differ.
- **FC-7 An attitude flight-software project is refused for now.** It
  runs in a SIL run, not on the bench, and its build comes with slice
  FIL-08. The message says so.
- **FC-8 `fil report` also exits with 5 when the report has a failure.**
  A CI job can then check a saved report without running it again.
