## App preferences (PREF-1 to PREF-8, 2027-01-02)

Burki: "Users are missing a preferences/settings option for the app. it
must be genuinely useful." The app had a Settings page, behind a gear
without a word, as one long page without a list. It had no setting for
runs or files.

- **Decision PREF-1: Settings is easy to find and to search.** Home has a
  **Settings** button. The page has a list of its sections and **Find a
  setting**. The palette has an entry for each labelled row, made from the
  page itself, so a new setting is found without more work.
- **Decision PREF-2: a preference belongs to the app.** It is kept in
  `~/.spacemissionstudio/settings.ini` (`gui/preferences.py`), never in a
  scenario. It changes no scenario file and no number of a run. Each
  default is what the app did before, so an update changes nothing for a
  user who sets nothing.
- **Decision PREF-3: what happens around a run is the user's choice.**
  Save first: a failed save starts no run, and a template is never
  written. At the end: the results, the 3D view or nothing; a failure
  always opens the Log. The notification comes only while another window
  is in front (`QApplication.alert`, `beep`), so there is no new
  dependency and no notification service.
- **Decision PREF-4: the limits of the saved runs are settings** (20 runs
  and 2 GB by default, as before). The page shows the space in use and
  says what is deleted. Pinned runs stay, as before.
- **Decision PREF-5: cores to keep free** goes to the batches through the
  environment variable `SPACEMISSIONSTUDIO_CORES_FREE`
  (`schema.scenario.usable_cpu_count`), since they run in processes of
  their own. The number of processes does not change the results of a
  batch. At least one core works.
- **Decision PREF-6: exported plots can always be light.** The figure is
  built again in the light theme's colours, on a white page. The plot on
  the screen does not change. Without the setting, an export keeps the
  colours of the theme and has no background, as before.
- **Decision PREF-7: an own shortcut is one more, not another.** The
  app's shortcut keeps working. Thus each tooltip, page of the manual and
  video that names one stays true. Keys that type text, edit text, or
  have a use already are refused, with that use named. If a later version
  gives the same keys to a command of its own, the app's command wins.
- **Decision PREF-8: the preferences file is JSON and is checked as it is
  read.** It can come from anywhere: an unknown name or a wrong value is
  left out and named. It holds no folder, compiler, offline choice or
  name, which belong to one computer.

Left out on purpose: the interval of the recovery copies and the folder of
the saved runs (a wrong value loses work), local time in place of UTC (two
time scales on one screen lead to errors), and the switches of the 3D View
(its Show menu keeps them already).
