# Run a template

Run a ready-made mission (a template) and look at its results.

## In the app

1. Start the app: type `spacemissionstudio gui`, or use the application
   menu after an install.
   You should see **Home**: the template cards, your recent scenarios,
   **New blank scenario** and **Open a scenario file...**.
2. Click the card **22 - Starter: your first LEO satellite**, the first
   card under **Getting started**.
   The card's details show what the template does and what to look at.
3. Click **Open template**.
   You should see the **Scenario** area with **Scenario › Overview**, a
   summary of the mission.
4. Click **Run** in the top bar, or press `Ctrl+R`.
   The run mode beside **Run** shows **Single run**. The status bar shows
   the progress and the time left. Template 22 takes some seconds.
5. Wait for the end of the run.
   You should see **Results › Plots**.
6. Click a plot in the catalog at the left, for example
   **Inertial Position (ECI)**, or click a button after **Suggested:**.
7. Tick more plots to show them side by side.
8. Press `Ctrl+6` to open the **Timeline**.
   You should see the ground-station passes and the eclipses.

To stop a run, click **Cancel Run** or press `Esc`.

To keep a copy that you can change, click **File › Save As...**
(`Ctrl+Shift+S`). The app never changes the template file.

## From the command line

```bash
cd SpaceMissionStudio
spacemissionstudio run spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json --out-dir out
```

You should see `Wrote 20 result file(s) to out:` and the list of files.
The folder `out/` holds:

| File | What it holds |
|---|---|
| One `.csv` file for each quantity | The recorded series, in SI units |
| `events.csv` | The passes and the eclipses |
| `provenance.json` | What made the run: versions, settings, data files |
| `scenario_as_run.json` | The scenario as the run used it |

## Which template next?

The [template catalog](../../spacemissionstudio/scenarios/templates/README.md)
lists the 47 templates in the nine categories of **Home**, with what each
one teaches. Start with 22, then 01 (the simplest orbit). The number
tells the order in which the templates were added, not an order to read
them in.

**More detail:** User Manual section 4,
[Your first simulation](../../USER_MANUAL.md#4-your-first-simulation-in-five-minutes).

---

**Next:** [Customize a template](customize-a-template.md) ·
[Read the results](read-the-results.md)
