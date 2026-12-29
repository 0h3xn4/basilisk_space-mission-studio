# Operations planning

Plan what your spacecraft do over days or weeks. The plan tells which
targets they image and when, which passes send the data down, and when
they calibrate. Then fly the plan in the simulation and
check it. Export the products for an operations team, and plan again
when a problem occurs.

The planner uses the `operations` section of the scenario. It finds the
opportunities (target windows, station passes, eclipses), and places the
activities with a deterministic scheduler. It tells you why it could not
place a request. A plan is a planning product, not a command load: the
app never writes a telecommand.

| Template | What it shows |
|---|---|
| **35 - Operations: a week of an Earth observation microsatellite** | One spacecraft, a week |
| **36 - Operations: three imagers sharing two stations** | Several spacecraft that share stations |

[The operations model](../models/operations.md) describes the method.
[The V&V record](../../compliance/validation/operations-vv.md) tells what
was checked, and how well it agrees.

## Edit the operations section

The **Scenario** area shows the section as the node **Operations**. Each
part of the section has a page under it. A scenario without the section
has no **Operations** node. To add a section, click
**Add operations section** on **Run › Plan**. You can also use
**Tools › Scenario › Add operations section**. The new section plans each
spacecraft for one day from the scenario epoch.

You can also add a target from the map of **Results › 3D View**
([Targets on the map](../../USER_MANUAL.md#targets-on-the-map)). This adds
a section too when there is none.

| Page | What you edit |
|---|---|
| **Operations** | The horizon (start and end, in UTC) and the geometry (source and step). **Remove operations section** removes the section |
| **Activity types** | Each kind of activity: kind, pointing, duration, setup and teardown, the pointed equipment or a boresight, the instruments, the transmitter and the load. A maneuver also has its impulse and frame |
| **Targets** | Each place to image: a point or a polygon, the priority, the activity type, the off-nadir limit, the band of Sun elevation and the spacecraft. **Import...** reads targets from a CSV or GeoJSON file |
| **Requests** | Each calibration, maneuver or other activity: the activity type, the spacecraft, the priority, the count in each period, and a window or a fixed time |
| **Station planning** | The settings of each ground station: capacity, setup, handover, the horizon mask and the windows without contacts |
| **Spacecraft planning** | Each planned spacecraft: the pointing between activities, the contact activity type, the limits, the agility, the detector and the contingency rules |
| **Scheduler** | The objective, the improvement steps, the seed, the score weights, and the priority weights of a weighted sum |
| **What-if events** | The events that **Replan** applies: a lost pass, an outage, an extra request, a delayed maneuver |
| **Verification** | The tolerances of **Fly and verify** |

To edit a list:

1. Click a row of the table.
   The form of the row opens under the table.
2. Change a value.
   The app applies the value when you stop typing for 0.3 s. The
   **JSON** page, **Edit › Undo** and **Run › Plan** use the new value.
3. To add a row, click **Add**.
4. To copy the row, click **Duplicate**.
5. To remove the row, click **Remove**.
   **Edit › Undo** brings it back.

The form shows only the fields of the kind that you select. A number with
a tick box before it can have no value: clear the tick box to remove the
value. A field with a value that is not correct shows the problem under
it. The **Problems** panel lists the problem too. Double-click the
problem to go to the field.

When you rename an activity type, a target or a request, the new name
goes into each item that uses it. These items are targets, requests,
locks and what-if events.

**Tools › Scenario** also has **Add activity type**, **Add target**,
**Add request** and **Add what-if event**. The command palette (`Ctrl+K`)
finds each of them. **Run › Plan** locks, unlocks and moves activities
(`operations.locked`). The **Operations** page shows how many activities
are locked.

## Plan a week of operations

1. On **Home**, open template 35.
   You can also type its name in the command palette (`Ctrl+K`).
2. Click **Run** on the navigation rail, then the tab **Plan** (or
   **Run › Plan**).
3. Click **Plan**.
   The planner makes the geometry from an orbit-only propagation of the
   week (about 12 s). It finds the target windows and the passes. Then it
   makes the schedule: about half a minute with 20 improvement steps.

   ![Run › Plan for template 35: the chart with the activities, the eclipses, the charge, the memory and three ground stations](../images/operations_plan.png)

4. Read the chart.

   | Row | What it shows |
   |---|---|
   | The activities of a spacecraft | Each activity, with the slew before it as a thin bar |
   | Its eclipses | The eclipses |
   | Its state of charge | The planned charge. The dashed line is the planned floor |
   | Its memory | The planned memory |
   | Each ground station | Its passes (pale), and the contacts planned in them |

   To zoom, turn the mouse wheel. To move along the week, use
   `Shift`+wheel or drag with the right button. To see all of it, click
   **Fit** (or press `0`).
5. Read **Requests not placed**.
   It lists each target or request that the plan does not hold, with the
   reason. Examples: no window, conflict, slew, station busy, battery,
   memory, a limit per orbit or per day, too short. Put the pointer on the reason
   to see how often each reason applied. The **Problems** panel lists the
   same requests. Only the page lists the passes that the plan does not
   use.
6. Move the time cursor: click the chart, or a time in a view of the
   run.
   **Plan status at the time cursor** shows the status of each
   spacecraft. It gives the activity at that time and the next one, and
   the pointing mode. It also gives the planned state of charge and
   memory, and the activities done.
7. Open the **Timeline**.
   You should see the activities of the plan, under
   **Planned activities**.

To change what the plan asks for, edit the section on its pages under
**Scenario › Operations** (see
[Edit the operations section](#edit-the-operations-section)). For
example, add a target, or change a priority, the off-nadir limit, the
contact time per day, or the mask or capacity of a station. Then click
**Plan** again. The **JSON** page shows the same section as text, with
completion and help for each field. The **Customize and open...** dialog
of templates 35 and 36 offers the most useful of these values.

### Fix an activity by hand

Click an activity on the chart, or a row of **Activities**, to select it.

| Action | What it does |
|---|---|
| **Lock** | Keeps the activity where it is the next time that you plan. The scenario keeps the lock (`operations.locked`), so **Edit › Undo** removes it, and the command line sees it |
| **Unlock** | Removes the lock |
| Drag the activity along its row | Moves it, but only in its window or pass. When you release it, the app locks it at its new time and makes the rest of the plan again |
| **Delete** | Removes it from the shown plan. The app checks the other activities again in time order; they keep their ids |

### Geometry from the last run

By default, the geometry comes from the `geometry.source` of the
section:

| Source | What it is |
|---|---|
| `propagation` | An orbit-only Basilisk run with the force model of the scenario |
| `analytic` | Mean elements with J2: within about 7 km of the propagation over a day. It is fast, for a first look |

To use the trajectory of your last run, tick
**Geometry from the last run**. The run must cover the horizon of the
plan.

## Fly and verify a plan

1. Make a plan (above).
2. In the group **Fly and verify**, click **Fly and verify**.
   The simulation runs from the scenario epoch to the end of the plan.
   The plan executor switches the pointing and the devices at the planned
   times. The guidance and control of the spacecraft give the attitude.
   To stop the flight at the next step, click **Stop**.
3. Read the list of flags.
   It tells each value that is out of the tolerances of the
   verification. An empty list means that the flight did what the plan
   said.

   | Flag | When |
   |---|---|
   | A slew that is not finished at the start of an activity | The pointing error is above the convergence threshold, 5 deg |
   | Off-nadir angle or Sun elevation of a target | More than 1 deg or 0.5 deg from the plan |
   | State of charge | More than 5 points from the plan |
   | Memory | More than 2 % of its capacity from the plan |

4. Read the tables.

   | Table row | What it gives |
   |---|---|
   | Each activity | The pointing error at its start and the largest one, and the planned and the flown off-nadir angles |
   | Each contact | The lowest link margin |
   | Each spacecraft | The largest differences in state of charge and memory |

5. Move the time cursor.
   **Plan status at the time cursor** also shows the flown mode and the
   pointing error.

To fly a week of template 35 takes about ten minutes. To check a change
quickly, plan a shorter horizon first.

On the command line:

```
spacemissionstudio plan schedule my_scenario.json --plan-out plan.json
spacemissionstudio plan verify my_scenario.json plan.json --out products --strict
```

With `--strict`, the command exits with 1 when it flags a value.

## Export operations products

1. Click **Export...**.
2. Choose a folder.
   The folder gets these files:

| File | What it holds | Standard |
|---|---|---|
| `passes.csv` | Each pass of each planned spacecraft: AOS, LOS, the highest elevation and its time, the predicted link margins, and the contact planned on it | CSV |
| `passes.ics` | The contacts as calendar events | iCalendar (RFC 5545) |
| `activities.csv`, `activities.json` | The activity timeline with the predicted geometry, and the requests not placed | CSV; JSON documented in [the model](../models/operations.md#the-activity-timeline) |
| `commands.json`, `commands.csv` | The time-tagged requests that fly the plan: pointing, instruments, transmitter, loads, maneuvers | The terminology of ECSS-E-ST-70-41C service 11; a planning product, not telecommands |
| `pointing.csv` | The azimuth, elevation and range of each contact from the station | CSV |
| `<spacecraft>.oem` | The planned trajectory | CCSDS OEM (502.0-B-3) |
| `<spacecraft>.aem` | The planned attitude | CCSDS AEM 2.0 (504.0-B-2) |
| `report.md` | The plan in words: the activities, the requests not placed and why, the resources, and the verification when there is one | Markdown |

Each file has its provenance: the tool version, the SHA-256 of the
scenario, the geometry, the seed and the SHA-256 of the plan. For a CSV
file, the provenance is in a `.provenance.json` beside it. For the other
files, it is in the file.

| Button | What it does |
|---|---|
| **Save plan...** | Writes the plan file itself (`spacemissionstudio-plan` JSON) |
| **Open plan...** | Shows a plan file. The command line also reads it |

On the command line: `spacemissionstudio plan export my_scenario.json
plan.json --out products`.

## Replan after a lost pass

A pass is lost: the station is down, or the antenna did not acquire the
spacecraft. Plan again from that time:

1. Click the contact on the chart.
2. Click **Lose this pass**.
   The planner keeps each activity that started before the contact. It
   marks that pass lost, and plans the rest of the horizon. The data that
   was to go down stays in the memory: the memory row shows it.
3. Read the group **Replan and compare**.
   It shows the new plan against the plan before. For each spacecraft, it
   gives the activities, the images, the contact time and the lowest
   state of charge. It also lists the requests that only one of the two
   plans holds.

To replan from a different time, for example after you edit the section:

1. Type a UTC time in **Replan from (UTC)**. Leave it empty to use the
   time cursor.
2. Click **Replan**.

The events on the page **Scenario › Operations › What-if events**
apply:

- a lost pass;
- a station or instrument outage;
- an extra request that comes in (a target or request kept
  `enabled: false` until then);
- a delayed maneuver.


To compare the plan with a plan file, click **Compare with...**.

```
spacemissionstudio plan replan my_scenario.json plan.json --from 2030-06-05T12:00:00Z --plan-out replan.json
spacemissionstudio plan compare my_scenario.json plan.json replan.json
```

## How robust is the plan?

The group **Robustness** draws random conditions for each run:

- lost passes: each planned contact is lost with the probability
  **Lost pass [-]**;
- an offset on each link margin (**Link sigma**);
- a factor on each slew time (**Slew spread [-]**);
- a start state of charge.

1. Set **Runs** and **Seed**, and the spreads.
2. To plan again for each draw, tick **Replan each draw**. Else the app
   checks this plan again under each draw.
3. Click **Run robustness**.
   The table gives the least, mean and most of each outcome:
   - the images and the contacts lost;
   - the lowest state of charge;
   - the data lost, and the data in the memory at the end.
4. To keep the draws, click **Save batch...**.
   The **Results › Monte Carlo** view then shows their state of charge and
   memory over time. Its **envelope** plot gives the percentiles of the
   runs at each time.

The same seed gives the same draws.

## Several spacecraft

A section can plan several spacecraft. A station serves `capacity`
spacecraft at the same time (one by default). When more spacecraft want
a pass, the lower `contact_priority` number wins. Then the spacecraft
with the fewest contacts wins. Template 36 shows three spacecraft that
share two stations. The station rows of the chart tell whose contact each
pass holds.

## Limits

The models of the planner are simpler than the simulation:

- the slew time comes from a one-axis model of the controller, planned
  to half the convergence threshold, as a margin;
- the angle of the panel to the Sun comes from the planned attitude;
- the resources are at the step of the geometry.

**Fly and verify** tells you how much that matters for your spacecraft.
The plan does not model weather or clouds, conjunctions, the costs or
bookings of a ground network, or binary telecommands. See
[Limitations](../reference/limitations.md#operations-planning).

---

**Next:** [Thermal analysis](thermal.md) ·
[How-to guides](README.md)
