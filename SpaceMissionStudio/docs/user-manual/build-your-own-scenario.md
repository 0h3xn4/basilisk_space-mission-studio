# Build your own scenario

Make a mission of your own: start from a starter template, or build it
from an empty scenario.

## Start from a starter template

1. On **Home**, open one of the two starter templates:
   - **22 - Starter: your first LEO satellite**: one satellite, orbit
     only;
   - **23 - Starter: complete small-satellite mission**: sensors, wheels,
     power and a radio link.
2. Click **File › Save as...** (`Ctrl+Shift+S`) and give it a name of
   your own.
3. Change what you need in the **Scenario** area.
   The template's description tells what to change first.

![The Scenario area with template 22: the scenario tree at the left, and the page of the selected item](../images/scenario_editor_tab.png)

## Start from an empty scenario

1. Click **File › New scenario** (`Ctrl+N`).
   You should see the **General** page.
2. Type a **Name** and set the **Epoch (UTC)**.
   The epoch sets the positions of the Sun and the Moon. It also sets the
   density of the upper atmosphere and the times of the ground passes.
   You can type a time with a UTC offset, for example
   `2030-01-01T08:30:00+02:00`. When you leave the field, it shows the
   same time in UTC: `2030-01-01T06:30:00Z`. The line below the field
   shows what you typed.
3. Keep **Simulation mode** at **Orbit only** for now.
4. Click **Environment** in the scenario tree. For a satellite around the
   Earth:
   - tick **Enable spherical-harmonics gravity** and set
     **Degree/order** to 10;
   - tick **Sun** and **Moon** under **Third-body perturbers**;
   - set **Duration [days]** to 1.
5. Keep the atmosphere on the bundled, real space-weather data.
6. Click **Spacecraft** in the scenario tree, then **Add**.
   To pick any satellite of the examples by its picture, click
   **Choose a satellite...** instead
   ([The satellite gallery](satellite-gallery.md)).
7. On the spacecraft's **Orbit** page, set the orbit. Use one of
   these:

   | Orbit input | How |
   |---|---|
   | **Classical elements** | Set **Semi-major axis [km]** to 6378 km plus the altitude: 6928 km for 550 km |
   | A Sun-synchronous orbit | Click **Compute Sun-sync inclination for this altitude**, then **Compute RAAN for LTAN...** (10:30 is usual; mean solar time) |
   | **TLE** (Two-Line Element) | Paste the two lines of a real satellite |
   | A CCSDS OPM or OMM file | Click **Import CCSDS OPM/OMM...** ([Orbit files](orbit-files.md#in-the-app)) |

   A note under a computed field marks the value as computed. If you
   change it, **Give a reason...** records why, and the value is then
   overridden ([Computed and overridden values](../models/value-marks.md)).
   When you change the orbit type, the app asks whether to convert the
   orbit that you have.
8. Set **Dry mass [kg]**.
9. Tick **Enable atmospheric drag** and set its area. Tick
   **Enable solar radiation pressure** too, if you need it.
10. Click **Ground stations** in the scenario tree, then **Add**.
11. Set the **Name**, the latitude, the longitude and the
    **Minimum elevation mask [deg]** (10 deg is usual).
12. Look at the problem count in the status bar.
    **No problems** means that you can run. Else press `Ctrl+J` to open
    the **Problems** panel, and double-click a problem to go to its
    field.
13. Click **Overview** in the scenario tree.
    You should see the orbit type and the predicted ground passes.
14. Click **File › Save as...** and save the scenario.
15. Click **Run** (`Ctrl+R`).

## Add to it, one step at a time

Run after each step. Then you know why a result changes.

1. Set **Simulation mode** to **Full attitude** and choose a pointing
   mode ([Attitude and hardware](attitude-and-hardware.md)).
2. Add sensors and actuators.
3. Add station keeping
   ([Orbit keeping and formations](orbit-keeping-and-formations.md)).
4. Add power, a radio link or data handling
   ([Power, link and data](power-link-and-data.md)).
5. Add a [Mission Sequence](mission-sequence.md).

Template 23 is the result of these steps.

## Edit the scenario as text

Click **JSON** at the top of the **Scenario** area. The page shows the
scenario as the text of its file, and you can edit it.

| Key | Does |
|---|---|
| `Ctrl+Space` | Shows the fields that an object can have, with their defaults, and the values that a field takes |
| `Ctrl+.` | Offers a fix for the problem under the cursor |
| `F2` | Renames a spacecraft, a ground station or a part everywhere |

The page underlines each problem where it is, and describes the key
under the cursor. Click **Form** to go back to the forms
([the JSON page](../../USER_MANUAL.md#edit-the-scenario-as-text-the-json-page)).

## Build it in Python

[`examples/build_a_scenario.py`](../../examples/build_a_scenario.py)
builds the same kind of scenario in code. It prints the summary that
**Scenario › Overview** shows.

**More detail:** User Manual chapter 5,
[Building your own scenario, step by step](../../USER_MANUAL.md#building-your-own-scenario-step-by-step).

---

**Next:** [Read the results](read-the-results.md) ·
[Attitude and hardware](attitude-and-hardware.md)
