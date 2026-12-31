# See it in 3D

Look at the last run in 3D, or at a run while it runs, on
**Results › 3D View**.

The view is part of the app. You install nothing, the app downloads
nothing and sends nothing.

![Results › 3D View with template 35: the camera Follow above the satellite, over Egypt, with the ground that the satellite's own camera sees and the target in it](../images/mission_view.png)

## Look at a run

1. Run a scenario (`Ctrl+R`).
2. Click **Results** on the navigation rail, then the tab **3D View**.
   You should see the Earth, each spacecraft with its path, and the
   ground stations.
3. Click **Play** (`Space`) to play the run.
   The speed beside it is simulated time per second. It starts at the
   speed that plays the full run in about 30 s.
4. To go to a time, drag the slider.
   The slider and the time cursor move together. Click a plot or the
   **Timeline**, and the view follows. Pause or drag here, and the
   cursor of the plots follows.
5. Choose a camera in the camera list (or press `[` and `]`):

   | View | The camera |
   |---|---|
   | **Whole orbit** | The full orbit. The spacecraft are drawn larger than they are; the note tells by how much |
   | **Follow** (a spacecraft) | Around the spacecraft, at its true size |
   | **Earth-fixed** | Turns with the Earth |
   | **Sun-centred (planets)** | The Sun, the planets from Mercury to Jupiter with their orbits, and the run at its central body. The positions come from published mean orbits, good to a fraction of a degree from 1800 to 2050 |
   | **From** (a spacecraft) | Along a body axis or an instrument, with its field of view |

6. To turn the view, drag. To zoom, scroll. To pan, drag with the right
   button. To reset, double-click or press `Home`.

| Key or control | Does |
|---|---|
| **Globe** (`G`), **Map** (`M`), **Both** (`B`) | Shows the globe, the [2D map](#the-2d-map) or both side by side. Also **View › 3D View**. The app keeps your choice |
| `V` | Shows or hides the orbit and attitude values |
| `Shift+V` | Opens or closes both sections of the values |
| **Show** | Shows or hides each item, and sets **Reduced quality**. The app keeps your choice |
| The colours list | **Model colours**, or **Temperature:** and a case after **Run › Thermal** solved the run |
| **Open in own window** (`Ctrl+Shift+D`) | Moves the view to a window of its own |

## What the view shows

| Item | What you see |
|---|---|
| The Earth | NASA's Blue Marble (July 2004), turning, lit by the Sun, with the rim of its atmosphere, under NASA's star map. When you zoom in, it gets sharper, down to 0.6 km for each pixel at the equator. The blue of the sea shows how deep it is |
| The Moon | At its position |
| Each spacecraft | Its [3D model](3d-model.md), or a 1 m cube without one, turned by the attitude of the run |
| For each spacecraft | Its path and trail, its body axes, arrows to the Sun, to nadir and along the velocity, the fields of view of its instruments and the plumes of its thrusters. **Show › Sun sensor fields of view** adds those of its Sun sensors, which are off at first because they are wide |
| On-board estimates | With navigation error, a faint outline of the spacecraft at the attitude its flight software believes. With a Sun estimate or navigation error, a thinner Sun arrow where the flight software thinks the Sun is. **Show › On-board estimates** hides them |
| Each ground station | A glyph and a name, a line to each spacecraft that it sees, and a ring on the surface: what it sees above its minimum elevation at the altitude of the spacecraft. The ring is brighter while the spacecraft is in view |
| The ground track | In a lighter colour than the orbit, the same as on the [2D map](#the-2d-map). Solid where flown, dashed where still to fly. On by default |
| Each target of **Scenario › Operations** | A ring: empty, green with a cross while a camera sees it, with a dot when a camera has seen it. Also on the 2D map, where you can click a place to get its picture times and to make it a target ([Targets on the map](../../USER_MANUAL.md#targets-on-the-map)) |
| Each camera | The outline of the ground that it sees now, with a faint cone from the spacecraft, and the ground that it has covered so far. Also on the 2D map. The camera is an item of the kind **camera** on the [3D model](3d-model.md), and the run needs an attitude. How it is worked out, and its limits: [What the cameras see](../../USER_MANUAL.md#what-the-cameras-see) |
| The panel | The UTC time and the speed |
| Orbit values, Attitude values, System values | The numbers of one spacecraft: see [Read the orbit and the attitude](#read-the-orbit-and-the-attitude) |

**Reduced quality** comes on by itself without a graphics card, or when
the frames are slow. The Earth is then about half as sharp, and uses a
quarter of the graphics memory. When you set it yourself, the app keeps your
choice.

## Read the orbit and the attitude

1. Follow a spacecraft in the camera list, or choose one in **Show ›
   Values of**.
   You should see a card at the top left with six values at most. They
   are the ones that fit your scenario, such as the altitude, the pointing
   error or the battery. The numbers change with the frame.
2. To see the osculating elements, click **Orbit** on the card. To see
   the quaternion and the body rate, click **Attitude**. To see the
   battery, the data and the burns, click **Systems**. The open section
   shows all digits.
3. To open or close all sections, press `Shift+V`.
4. To measure the attitude from other axes, choose them in **Show ›
   Attitude relative to**.
5. To take all numbers of the frame along, click **Show › Copy values**.
6. To hide or show the card, press `V`.

The card shows most values while the run goes on. The attitude mode, the
wheels and the navigation errors appear once the run has finished. In an
installation from the source without the C++ parts, the body rate and the
system values also wait for the end of the run. The card names the
frames. The quaternion has its scalar part last, as
q4. The definitions and the sources are in
[Orbit and attitude values](../../USER_MANUAL.md#orbit-and-attitude-values).

## Show the temperatures

1. Solve the run on **Run › Thermal**
   ([Thermal analysis](thermal.md#see-the-temperatures-as-the-run-plays-back)).
2. In the colours list, choose **Temperature:** and the case.
   Each part shows the temperature of its thermal node at the time
   shown, with a colour bar in °C.

## Export frames

1. Choose the camera in the camera list.
2. Click **Show › Export frames…**.
3. Set **From** and **To** in seconds from the start, the number of
   **Frames** and the **Folder**. Click **Export**.
   The app writes the frames as numbered PNG files, such as
   `my-scenario_0001.png`. A frame is what the view draws, without the
   labels and the panel.

To make a video, join the files with a tool of your choice. The app
makes no video itself. For stills in a report, the command
`spacemissionstudio snapshot` writes the view at given times
([Command line](command-line.md#analyse)).

## Open the view in its own window

1. Click **Open in own window**, the last button of the row, or press
   `Ctrl+Shift+D`.
   You should see the same view in a window of its own, with its run,
   camera and playback. A live run continues there.
2. To bring it back, press `Ctrl+Shift+D` in that window, click
   **Bring back**, or close the window.

See [Open a view in its own window](../../USER_MANUAL.md#open-a-view-in-its-own-window).

## The 2D map

The map shows the same run at the same time as the globe. It is NASA's
Blue Marble, flat (equirectangular: longitude across, latitude up).

| Item | What you see |
|---|---|
| Each spacecraft | Its ground track, in the same colour as on the globe: solid where flown, dashed where still to fly. A dot in the colour of the orbit, with a light and a dark ring, shows where it is now. The legend shows both colours for each spacecraft |
| Each ground station | Its glyph and name, and a line to each spacecraft that it sees |
| The visibility circle | For each spacecraft, at its altitude now: where the spacecraft is above the minimum elevation of the station. The circle is green and thicker while the spacecraft is in view |
| The night side | Shaded |
| The grid | A line each 30° |

The latitudes are geocentric (from the centre of the Earth), as on the
globe. They are at most about 0.19° from the geodetic latitude of a map
or a GPS.

- **Show** on the bar of the map shows or hides each item. The items
  are the tracks, the stations, day and night, the grid and the labels. The app keeps
  your choice.
- The map follows **Play**, the slider and the time cursor. It is drawn
  live during a run.
- To show the map in a window of its own, click **Open in own window**
  on its bar. Or click **View › Own Windows › Open map in own window**.
  The window has its own **Play** (`Space`) and the time, and
  **Go live** (`End`). When you bring it back, it shows beside the globe.

## Watch a run while it runs

1. Click **Run** on the navigation rail, then the tab **Run**.
2. Tick **Show in 3D View while running**.
   The app keeps this setting.
3. Choose the **Pace**: **As fast as possible**, or **1× real time** to
   **1000× real time** to watch the run.
   You can change the pace during the run.
4. Click **Run** (`Ctrl+R`).
   You should see **Results › 3D View** with a **LIVE** badge. The
   spacecraft and their paths and ground tracks grow as the app computes
   them. The map is live too.
5. To look back, pause (`Space`), drag the slider or move the time
   cursor. The run continues.
6. To go back to the newest state, click **Go live** (`End`).

At the end of the run, or after **Cancel run**, the result of the run
replaces the live drawing in the same view.

The live view works for normal runs, Mission Sequences and runs longer
than 100 days. It does not work in SIL. To watch a run does not change
its results.

## Limits

- A spacecraft without an attitude in the run (a translation-only run)
  is drawn aligned with the inertial axes. The note tells so. If its 3D
  model has solar arrays on drives, it is drawn facing the central body,
  with the arrays turned to the Sun. The run did not calculate these
  directions.
- The Earth turns as in the run's Earth-fixed frame, computed with
  ERFA: ITRF93 with the Earth orientation files, IAU_EARTH without them.
  The Sun is ERFA's. The globe turns about the J2000 pole, about
  0.17° from the Earth's pole in 2030; the ground track, the map and the
  stations' line of sight use the full rotation. The Moon comes from the
  low-precision formula of the Astronomical Almanac. The view shows
  where things are, but it is not for measurements. The plots and the
  exports hold the numbers of the run.
- After a run, the 3D View keeps up to 1,500 frames, spread over the
  run.
- Live, it shows the state of each spacecraft about 200 times an orbit,
  at most once each dynamics step. Between two states the spacecraft
  does not move.

**More detail:** User Manual chapter 10,
[The 3D view and the map](../../USER_MANUAL.md#10-the-3d-view-and-the-map).

---

**Next:** [Read the results](read-the-results.md) ·
[Flight software and SIL](flight-software-and-sil.md)
