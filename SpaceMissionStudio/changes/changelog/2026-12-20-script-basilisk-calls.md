### Added

- **The exported script shows the Basilisk calls of the build** (transparency
  release R3, slice TR-R3-06). The script made by `export-script` or
  **File › Export script...** has a new function `build_basilisk()`: the
  calls that the app makes to build the simulation. This first slice
  shows the process, the tasks, the spacecraft objects and their
  integrators with their tolerances (TR-R3-06), and the hub's mass
  properties and initial state, the gravity bodies with a
  spherical-harmonics field or a polyhedron, and the SPICE interface
  (TR-R3-07), and the environment and forces: drag, solar radiation
  pressure, gravity gradient, eclipse, the atmosphere and wind models,
  space weather and the Earth orientation files (TR-R3-08), and the
  power, data and comms modules with their add methods (TR-R3-09), the
  wheels, thrusters and fuel tank, the sensors with the sun sensors'
  constellation, albedo and sensor faults, the flexible solar arrays,
  and the flight software with its configuration messages (TR-R3-10 to
  TR-R3-12), and SpaceMissionStudio's own modules through the app's
  builders (TR-R3-13), and the recorders at the recording interval,
  the data handling and optical and landmark navigation (TR-R3-14).
  The check names each module that the calls do not make. The script
  run with `--plan` prints how the app runs the values: one run, a long
  run in segments or the mission sequence, the re-entry checks, and the
  mission sequence as Python control flow (TR-R3-15, TR-R3-16). A
  value comes from `SCENARIO` or `PARAMETERS` where the build journal
  names its source, else it is a literal with a comment that names the
  source. Before the run, the script builds with these calls and
  compares the result with the app's build of the same values: the
  processes, the tasks, the order of the modules in each task, each
  value that the calls set, the payload of each configuration message
  that a module reads, and the message connections between Basilisk's
  compiled modules. On a difference it lists each one and stops
  with exit code 4 (`--skip-check` runs without the comparison). When
  the app cannot build the scenario as it writes the script, the script
  still has its values, and the app says that it has no Basilisk calls.
