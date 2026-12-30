### Added

- **Write your own attitude control law in C.** **Attitude › Controller
  test › Control law in C...** writes a C file with a law that works, with
  the gains of your spacecraft's controller. You change that file only. The
  app keeps the pointing mode, the sensors and the commands to the actuators.
- **Test your law beside the other controllers.** The controller test builds
  your law and flies it in its own process, with the same turn. The command
  `controller-test` has the new option `--programs`.
- **Fly in SIL Mode...** on **Software › Firmware** puts the program of an
  attitude project into **Run › Run**, for the whole mission.

### Changed

- **The scenario file moves to version 48**, for firmware projects that are a
  control law. Older files open as before, and their results do not change.
