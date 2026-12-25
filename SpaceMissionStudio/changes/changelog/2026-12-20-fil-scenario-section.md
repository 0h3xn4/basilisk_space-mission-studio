### Added

- **The scenario section `firmware`, schema version 18** (firmware in
  the loop slice FIL-11). A scenario can hold firmware projects. A
  project names its device interface or the attitude flight software,
  the spacecraft and its wheels, and the source folder with its build
  choices. It also holds the motor drive values, the test cases with
  their criteria, and the last build. The
  section is written only when there is a project. Every older file
  opens, and a file without the section saves as before, except for
  its `schema_version` line (2.31.0 and earlier do not open it).
