### Added

- **Settings with preferences that change how the app works** (PREF-1 to
  PREF-8). Settings has a list of its sections, **Find a setting**, and a
  button on Home. The command palette finds each setting by name. New:
  - **Start and files:** the folder for your files, where the first Open,
    Save as or export looks.
  - **Runs:** save the scenario's file before each run; open the results,
    the 3D view or nothing when a run ends; mark the app in the taskbar,
    with a sound, when a run ends while you work in another program; keep
    processor cores free during batches; keep more or fewer saved runs
    (20 to 200 runs, 1 to 50 GB).
  - **Plots:** the time axis that the plots start with; exported plots in
    light colours on a white page, whatever the theme; three sizes of
    exported plots.
  - **Keyboard:** a shortcut of your own for any command. The shortcuts
    of the app keep working.
  - **Back up and reset:** your preferences to and from a file, and back
    to the defaults.

  Each default is what the app did before. No preference changes a
  scenario file or a number of a run.

### Changed

- **Settings:** At start and Home's Learn moved from Layout to Start and
  files. Plot units, Exported plots and Draw plots without GPU compositing
  moved from Appearance to Plots. The tip on traces moved to Runs.

### Fixed

- **The fields of a form could start at different places** when the page
  was built while it was hidden. The label column is now applied at once.
