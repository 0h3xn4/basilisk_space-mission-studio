## Firmware in the loop: the scenario section `firmware` (FWS-1 to FWS-9, 2026-12-20)

Slice FIL-11 of `docs/developer/firmware-in-the-loop-design.md`
(section 13). Module `schema/firmware.py`.

- **FWS-1 Schema 18, written only when used.** The section is a new
  top-level field, `None` by default and then not written. Thus a
  scenario without a project saves and hashes as before, except for the
  `schema_version` line. `_migrate_17_to_18` only sets the version, as
  the steps to 6 to 17 did. Version 18 marks the files that the
  versions before it cannot read.
- **FWS-2 The section has its own `version` (1).** A later change of the
  section does not need a scenario schema step, as with `budgets` and
  `operations`.
- **FWS-3 The saved form is compact.** A plant value equal to the motor
  drive's default is not written (design section 13.2). Thus a later
  change of a default shows as "default". The other fields at their
  default, an unset last build and empty lists are also left out.
- **FWS-4 The source folder.** `source.folder` is relative to the
  scenario file's folder when the code is in that folder or in a
  sibling of it, else absolute (`folder_text`, `source_folder`). The
  include and exclude patterns and the include folders stay inside the
  source folder: no absolute path and no `..`.
- **FWS-5 The attitude flight software** is the interface
  `attitude_fsw` version 1. It has no plant, no devices and closed-loop
  cases only. A spacecraft has at most one such project. Its rate is
  0.1 to 1000 Hz. A device project takes its rate range from its
  interface.
- **FWS-6 A case needs at least one criterion,** else it would always
  pass. A case with more than one run needs a dispersion. A dispersion
  spreads a motor drive parameter or the initial wheel speed about the
  project's value. A `normal` spread has a 1-sigma; a `uniform` spread
  has bounds that are added to the value.
- **FWS-7 A profile segment** is a hold, step, ramp or sine on one input
  signal of the interface. Its `scale` can make the values fractions of
  the wheel's torque, speed or current limit. Thus "10 % over
  Omega_max" (case RW-07) is the value 1.1 with the scale `speed_max`.
  A criterion's limit can have the same scale ("1 % of `u_max`", case
  RW-10).
- **FWS-8 Reading a scenario needs no build code.** The C standards and
  warning profiles are copied into the schema. A test keeps them equal
  to `fil.flags`. The extra flags go through the build's own refusal
  rules when the scenario is checked, so a refused flag shows before a
  build.
- **FWS-9 Three more metrics and the initial speed.** The metric names
  are the library of design section 9.2, plus `change`, `mean` and
  `longest_near_zero`. The standard cases need them: RW-03 checks the
  sign of the speed change, and RW-04 the longest stop near zero. A
  bench case has an `initial_speed`, in [rad/s] or as a fraction of
  `Omega_max` (RW-04 starts at 50 rad/s, RW-08 at 80 % of `Omega_max`).
- **FWS-10: Checking the section needs no code above the schema.** The
  bottom layer imports no layer above it (tests/test_import_layers.py).
  So the build flag rules moved to `schema/c_flags.py`, which
  `fil/flags.py` builds on. The motor drive's `DriveParameters` moved to
  `schema/firmware.py`, and `fil/plants/wheel_drive.py` imports it. Each
  device interface's rates and input names are copied into
  `INTERFACE_FACTS`, and a test keeps the copy equal to the interfaces.
  The interface types moved to `fil/interfaces/core.py`, so an
  interface module no longer imports its own package.
