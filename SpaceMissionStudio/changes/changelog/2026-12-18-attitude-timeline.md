### Added

- **Attitude timeline: change the pointing during a run.** A new FSW
  mode, **Attitude timeline**, flies a list of pointing entries. Each
  entry points a primary body axis exactly at a target and turns the
  spacecraft until a secondary axis is as near as possible to a second
  target. Targets: the Sun, nadir, the velocity, the orbit normal, a
  ground station, a tracked body, another spacecraft or a fixed J2000
  direction. An entry starts at a time, or each time an event occurs:
  eclipse entry or exit, a pass start or end over a station, periapsis
  or apoapsis. The entry that started last is in force. The spacecraft
  editor's **Attitude control** page has a table of the entries and a
  form for each. The run records the entry in force and the pointing
  error of each axis, and the Events tab shows each entry's spans as
  mode events. The idea comes from NASA's 42 simulator; the app uses its
  own code. **Scenario schema version 12**: the migration from version
  11 only sets the version, so every older file opens as it was. A file
  saved with version 12 does not open in 2.29.0 or earlier. No template
  changes its results.
