### Added

- **End stops, two-axis drives and drive power for Sun-tracking solar
  arrays** (follow-up FU-SAD, decisions SAD-8 to SAD-10, schema version
  26). In the solar array table, a Sun-tracking drive can have end stops
  (Min stop and Max stop). It then turns only between them and waits at the stop
  nearer the Sun. The drive "Sun tracking (two axes)" also tips the
  array about its hinge line, within its elevation limit. The cells can
  then face the Sun fully; the run records the tip
  (`<sc>.solar_array.<array>.drive_elevation`) and the flexing about it.
  A drive power is drawn from the battery while the drive tracks.
  Template 51 shows a one-axis drive and a two-axis drive with end
  stops side by side.
- **Script export shows the Sun-tracking drives.** The exported script
  makes each drive with `array_drive.SolarArrayDrive` from its array and
  connects it to the spacecraft, the Sun and its array, so template 51's
  script builds every module of the app's build. The build journal now
  names the drive's messages.
