# Send or receive a project

Put all the scenarios of a folder in one file, with the files they need.
Send the file to a colleague, or keep it as a record. The file has the
extension `.smsproj`.

A project file holds:

- each scenario of the folder (each `.json` file there that opens as a
  scenario);
- the change history of each scenario
  ([The change history](change-history.md));
- each file that a scenario names: 3D model meshes, the project
  configuration, the space-weather and MSFC files;
- on request, the last saved run of each scenario;
- `manifest.json`: the size and the SHA-256 of each file, the app
  version, the plugins and the SHA-256 of your reference data.

The reference data (SPICE kernels, gravity fields, Earth orientation)
is not in the file. It is large, and each computer has its own copy.

## Export a project

1. Click **File › Export Project...**, or type `export project` in the
   command palette (`Ctrl+K`).
   You should see the window **Export Project**. It starts at the folder
   of the open scenario.
2. In **Scenarios in**, choose the folder.
   **Project file** follows the folder: `mission/mission.smsproj` for
   the folder `mission`. Click **Browse...** to choose another file.
3. To add the last run of each scenario, select **Include the last run
   of each scenario**. It is off by default: the runs can be large, and
   the receiver can run the scenarios again.
4. Click **Export**.
   The progress strip at the bottom shows each scenario. Press `Esc` to
   cancel: the app then writes no file.

A message tells how many scenarios and files the app wrote. A file that
a scenario names and that the app cannot find is left out. The message
then tells how many, and the **Log** names each one.

## Import a project

1. Click **File › Import Project...**, or type `import project` in the
   command palette.
2. Choose the `.smsproj` file.
3. Choose the folder for the project. Use an empty folder.
   The app checks the whole file before it writes: the size, the names
   and the SHA-256 of each file. If a check fails, it writes
   nothing and tells why. It also writes nothing when the folder holds a
   different file of the same name.
4. When the import is done, the window **Project imported** opens.
   It shows the folder, the number of scenarios and files, and the
   scenarios. Under **Needs a look** it lists what to examine:
   - a scenario of an older version, which opens migrated;
   - a plugin that is not installed here, or of a different version;
   - reference data that is different from the exporter's: the results
     can be different;
   - a file that was missing at the export;
   - a scenario with a script block, which runs only after you allow it.
5. Click **Open Scenario...** to open a scenario of the folder.

The import runs nothing. You cannot cancel an import: the app checks
all the files first and then moves them in one step.

A file that was outside the scenario's folder at the export (an absolute
path) goes into the folder, under `external/`. The scenario then names
that file. The window lists these files.

## On the command line

```bash
spacemissionstudio project export mission --results
spacemissionstudio project import mission.smsproj received
```

`project export` writes `mission/mission.smsproj`; `--out` gives another
file. `project import` prints the same notes as the window.

Code: `spacemissionstudio/project_file.py`,
`gui/project_file_dialogs.py`.

---

**Next:** [Add your own models and rules](plugins.md) ·
[How-to guides](README.md)
