### Added

- **NASA cFS in the window** (cFS interface, milestone 3). **Run › Run**
  connects the next runs to a cFS, tests the connection and writes the files
  for the cFS. While the run goes on, it shows each message with its values,
  the commands and the events of cFS. **Send a command...** sends a command by
  its name. **Results › cFS** keeps the tables, and **Scenario › NASA cFS**
  has the settings of the scenario file.
- **The how-to "Connect a run to NASA cFS"**
  (`docs/user-manual/cfs.md`), from `git clone` to a command. A test does its
  steps with the real cFS.
- Transparency: the script and the calls of a scenario show the switch
  between pointing modes, with each value and message that it reads.

### Changed

- The progress of a run shorter than 0.1 day is in minutes or seconds, for
  example "Propagating: 3.8 of 15 min". Before, it was "day 0.00 of
  0.0104167".
