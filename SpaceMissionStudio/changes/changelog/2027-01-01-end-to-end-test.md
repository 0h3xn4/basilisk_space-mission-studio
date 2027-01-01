### Added

- **New warnings before a run that cannot work** (decision E2E-D1):
  - Sun pointing, or a coarse sun sensor, without the Sun among the third
    bodies;
  - actuators without an attitude mode;
  - attitude gains K and P that are too strong for the step of the flight
    software.

### Changed

- **File dialogs start in the folder used last**: that of the open
  scenario, or of the last file you chose. The installed Windows app
  started them in its own program folder.
- **Save as proposes a file name**, made from the scenario's name.
- **A run without reference data shows what to do.** If you chose "Not now"
  at the first start, **Run** now opens Home with the download, not the Log.
- **The Sun-synchronous inclination helper says what it leaves out.** Orbit ›
  Orbit design includes the motion of the Earth's axis since 2000.
- **`thermal --sweep` and `--sensitivity` without `--case`** take the case
  "nominal", or the model's first case when none has that name.

### Fixed

- **Scenarios run on a Linux desktop with a decimal comma** (German,
  French and others). Before, each run in the app failed there, with a
  message about the space weather or the date (decision E2E-D8).
- **Table cells accept a decimal comma** ("12,5"), as the number fields do.
  A text with two meanings, such as "1,500", is refused with a message.
- **A new name reaches everything.** A spacecraft or a ground station that
  you rename on its page is now renamed in the Mission Sequence, the Monte
  Carlo batch, formations, pointing targets, export records and firmware
  projects too. Before, these kept the old name and the scenario could not
  run until you corrected each one (decision E2E-D7).
- **A part renamed in the 3D model editor** is renamed in the thermal
  model's nodes and faces and in the contact studies too.
- **The path in the top bar** shows the new name of a renamed spacecraft at
  once.
- **The CCSDS OEM of a long run is written and opened in seconds.** The
  check of the file read its whole text again for each state. The 60,000
  states of template 35 took 18 minutes, and now take under one second.
- **Recovered work is not lost** when two copies of the app run. It also
  stays when you open another file before you choose Restore or Discard
  (decision E2E-D5).
- **Results › Output names the Sun, the Moon and the planets.** Before, the
  Sun and the Earth had the same label.
- **A run that fails because its state became non-physical** says what to
  change, attitude gains included.
- **CelesTrak's text file (`SW-All.txt`) can be imported** as well as the
  CSV file. A space-weather file that cannot be read is named; before, the
  app said that no data was installed.
- **`compare` and `make-tle` say which input they take** when they get a
  folder or a scenario file.
- **The percentile plots of a Monte Carlo batch have names**, not code
  names.
- **Undo names an item as you wrote it** ("gs-1", not "Gs-1"), and the plot
  list shows "Access timeline", not "@access_timeline".
- **The install guide for a source checkout lists all system libraries.**
