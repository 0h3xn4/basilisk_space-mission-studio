# Use the satellite gallery

Every satellite of the example missions is in one gallery, with its
picture. Start a new spacecraft as one of them, or put another one in
place of a spacecraft that you have. You can also
[save your own satellites](#save-your-own-satellite) there, and use them
in every scenario.

![The satellite gallery with the pictures on the left and the chosen satellite on the right](../images/satellite_gallery.png)

The satellites of the app are generic designs made for this app. They are not
copies of real satellites or products, and they come without any
warranty. The page [Sources](../sources.md#satellites-of-the-templates)
says where the sizes of their units come from.

## Add a satellite

1. In the scenario tree, click **Spacecraft**.
2. Click **Choose a satellite...**.
   The same command is **Tools › Scenario › New spacecraft from the
   satellite gallery...**.
3. Find a satellite:
   - type a part of its name, an instrument or a mass in the filter, for
     example *radar* or *150 kg*;
   - or choose a kind, for example **Communications**. The kind **Your
     own satellites** shows the ones that you saved.
4. Click its picture. The right side shows its size, its mass and what it
   has on board.
5. If the satellite has versions, choose one in the list under its
   description.
6. Look at **What the scenario needs for it**, if it is there. Leave the
   ticks on to have the scenario set for you (see
   [below](#what-the-scenario-needs)).
7. Click **Add spacecraft**. The page of the new spacecraft opens.
8. Set its orbit. Each satellite comes in the same circular
   Sun-synchronous orbit at 500 km.

You get the 3D model with its mass, center of mass, inertia and surfaces
for drag and sunlight. You also get all that the satellite has on board
in its mission, and you can edit all of it:

- the moving solar arrays, and the joints of arms and booms;
- the wheels, torque rods, thrusters and sensors;
- the power, the radio and the data storage;
- the thermal model and the equipment list.

These things belong to a mission and not to a satellite, so they stay out:

- the orbit, the maneuvers, station keeping and formations;
- the ground station that it points at;
- the settings of the ground link and of NASA cFS.

Some missions simulate the orbit only. Their satellites have a 3D model
and a mass, but no wheels, sensors or power. The gallery says so.

## What the scenario needs

A blank scenario is in *Orbit only* and has only the gravity of the
Earth. Many satellites need more to work. The gallery compares the
scenario with the satellite and offers:

| Tick | Why |
|---|---|
| **Simulate the attitude too** | *Orbit only* has no wheels, sensors, power or moving arrays. The tick changes **Simulation mode** to *Full attitude*. It is on at first only in a scenario without spacecraft, because it also changes how the others are simulated |
| **Add the Sun to the gravity model** | Solar cells, array drives, sun sensors and the push of sunlight need the position of the Sun. All spacecraft then feel its gravity |
| **Use a dynamics step of ...** | Moving arrays, arms and controllers were set for the step of their mission. A longer step can make them unstable. A run then takes longer. The results stay as far apart as they were |

Without a tick, the scenario stays as it is, and the gallery says what
does not fit.

## Save your own satellite

Save a spacecraft one time, and use it in each new scenario.

1. In the scenario tree, click **Spacecraft** and select the spacecraft
   in the list.
2. Click **Save to gallery...**. The same button is on the **3D model**
   page of the spacecraft. The same command is **Tools › Scenario › Save
   spacecraft to the satellite gallery...**.

   ![The window Save to the gallery, with the 3D view on the left and the name, the kind and the description on the right](../images/satellite_save.png)

3. Turn the satellite with the mouse. The picture in the gallery shows it
   from this side.
4. Type a name of at most 60 characters. Choose a kind, and type a
   description if you want one.
5. Click **Save**.

Your satellites come first in the gallery, in all scenarios. Add one, or
put it in place of another, as you do with the satellites of the app.
Your scenario does not change when you save.

| Saved | Not saved |
|---|---|
| The 3D model and its imported files | The orbit, the maneuvers, station keeping and formations |
| The mass, the center of mass, the inertia and the surfaces | The payloads of the scenario |
| The moving arrays, and the arm and boom joints | A pointing mode that needs a ground station or another spacecraft |
| The wheels, torque rods, thrusters and sensors | The settings of the ground link and of NASA cFS |
| The pointing mode, its gains and the navigation | The ground stations, and the links to other spacecraft |
| The power, the radio and the data storage | |
| The thermal model and the equipment list | |
| The dynamics step of the scenario, which the gallery then offers | |

The app checks the spacecraft before it saves. If a value is wrong, or a
3D file is missing, it says so and saves nothing.

### Change or delete a saved satellite

- **The satellite itself:** add it to a scenario, change it, and click
  **Save to gallery...** again. The window offers its name. The button is
  then **Replace**, and the new satellite takes the place of the old one.
- **Its name, kind or description:** select it in the gallery and click
  **Name and description...**.
- **Delete it:** select it in the gallery and click **Delete...**. You
  cannot undo this.

A scenario that you saved has its own copy of the satellite. Thus it
stays as it is after each of these.

### Where your satellites are

Each satellite has a folder in `~/.spacemissionstudio/satellites`. On
Windows, read `%USERPROFILE%` for `~`. An update of the app keeps them.
Include the folder in your backup.

To use a satellite on another computer, save a scenario that has it. Open
that scenario on the other computer and click **Save to gallery...**
there. If the satellite has imported 3D files, send the scenario as a
[project file](project-file.md), which has them too.

If the app cannot read a saved satellite, the gallery names it with the
reason and shows the others.

You are responsible for the designs and the files that you save. The app
sends them nowhere, and it does not check if their values are correct for
a real satellite.

## Put another satellite in place of yours

1. In the scenario tree, open the **3D model** page of the spacecraft.
2. Click **Choose another satellite...**.
3. Choose a satellite as above.
4. Choose how much changes:

   | Choice | What the new satellite brings |
   |---|---|
   | **Only its body** | The 3D model, the mass, center of mass and inertia, the surfaces, the moving arrays, the arm and boom joints. If both have a power system, also the area of the fixed solar cells. Your devices stay |
   | **Its body and everything on board** | Its wheels, sensors, power, radio, data storage, thermal model and equipment list too. What it does not have stays as it is |

5. Read **What changes**. It lists each value now and after.
6. Click **Use this satellite**.

The name, the orbit, the pointing mode and the maneuvers stay. **Undo**
(`Ctrl+Z`) brings the old satellite back in one step.

After a swap, look at these:

- **The attitude gains.** With **Only its body** your gains stay, but the
  inertia is another one. Set the gains again if the bandwidth matters.
- **The places of your devices.** They stay where they were. A device
  mounted on a part that is gone keeps its own position and direction.
- **The thermal model.** The old one names the parts of the old
  satellite. The new satellite brings its own if it has one that fits
  your devices. If not, the spacecraft has none.

## In the scenario file

Nothing in the file is special to the gallery. The satellite is saved in
the fields of the spacecraft, and `presets` records its name and the
numbers that it gave ([Computed and preset values](../models/value-marks.md#spacecraft-made-from-a-preset)).
If the satellite has an imported mesh, a save copies the mesh into the
folder `meshes` beside the scenario. The save also copies the files that
the mesh reads, for example the `.mtl` file with its colors.

**Next:** [3D model](3d-model.md) ·
[Attitude and hardware](attitude-and-hardware.md)
