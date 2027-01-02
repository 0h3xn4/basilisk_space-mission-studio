# Start here

This page is for your first hour with SpaceMissionStudio. It tells which
page to read, in which order, and what you can skip.

## Pick your path

| You | Read, in this order |
|---|---|
| Are new to satellites | [Space basics](space-basics.md), [Install the app](getting-started.md#2-pick-an-install-path), then [your first hour](#your-first-hour) below |
| Know orbits, but not this app | [Install the app](getting-started.md#2-pick-an-install-path), [Run a template](user-manual/run-a-template.md), [Build your own scenario](user-manual/build-your-own-scenario.md) |
| Want to know if you can trust the numbers | [Capabilities and verification](reference/capabilities.md), [Known limitations](reference/limitations.md), [How each model calculates](models/README.md) |
| Write scripts | [Python examples](../examples/README.md), [The Python API](api.md), [Use the command line](user-manual/command-line.md) |
| Want to change the code | [Contributing](../CONTRIBUTING.md), [Developer guide](developer/README.md), [Code map](../spacemissionstudio/README.md) |

## Five words to know

| Word | Meaning |
|---|---|
| **Scenario** | One mission set-up: the satellites, their orbits, the ground stations, the start time and the duration. It is one file. |
| **Template** | A ready-made scenario. The app has 57. |
| **Run** | One simulation of a scenario |
| **Results** | The plots, the events and the files that a run gives |
| **Basilisk** | The simulation engine in the app. It calculates the physics. You do not use it directly. |

The [glossary](glossary.md) has the other terms.

## Your first hour

You always do the same three steps: open a scenario, click **Run**, look
at **Results**. Do them with these templates, in this order. Click the
card of the template on **Home**, then **Open template**.

| Step | Template | What you learn |
|---|---|---|
| 1 | **22 - Starter: your first LEO satellite** | One satellite, one day. See when Berlin can speak to it, and when it is in the shadow of the Earth. |
| 2 | **01 - Two-body circular orbit** | The simplest orbit. Nothing disturbs it, so nothing drifts. |
| 3 | **02 - Elliptical orbit with perturbations** | What the shape of the Earth, the Sun and the Moon do to an orbit |
| 4 | **08 - Mission sequence: impulsive orbit raise** | A burn that raises the orbit |
| 5 | **06 - Basic attitude pointing** | A satellite that also points: its instrument looks at the Earth |
| 6 | **23 - Starter: complete small-satellite mission** | The parts together: sensors, wheels, power and a radio link |

Then make a mission of your own:

1. Open template 22.
2. Click **File › Save as...** (`Ctrl+Shift+S`), and give it a new name.
3. Change one value, for example the altitude or the ground station.
4. Click **Run** (`Ctrl+R`).
5. Compare the two runs in **Results › Compare**.

The [template catalog](../spacemissionstudio/scenarios/templates/README.md)
tells what each of the other templates shows.

**Can you trust the numbers?** The page
[Validation against other programs](validation.md) compares the app with
GMAT and other established programs. Read the [disclaimer](disclaimer.md)
before you use a result for a real mission.

## Find your way in the window

| You want to | Go to | Keys |
|---|---|---|
| Open a template or a file | **Home** | `Ctrl+1` |
| Change the mission | **Scenario** | `Ctrl+2` |
| See plots and the 3D View | **Results** | `Ctrl+4` |
| See passes and eclipses on a time line | **Timeline** | `Ctrl+6` |
| Find any command, page or setting | The search box at the top | `Ctrl+K` |
| Read the manual | **Help** | `F1` |

You can ignore the other areas until you need them. **Orbit**,
**Attitude**, **Power**, **Comms**, **Thermal** and **Software** hold the
detailed analyses of one subject each.

## If you are stuck

| Problem | Look here |
|---|---|
| **Run** is off or a run stops | The **Problems** panel (`Ctrl+J`), then [Troubleshooting](troubleshooting.md) |
| A word is not clear | [Glossary](glossary.md) |
| You do not know how to do a task | [How-to guides](user-manual/README.md) |
| A number looks wrong | [Show how it was calculated](user-manual/trace-a-number.md) |
| A general question | [FAQ](faq.md) |
| None of these helps | [Ask a question](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose) on GitHub |

---

**Next:** [Space basics](space-basics.md) ·
[Getting started](getting-started.md) ·
[Documentation index](README.md)
