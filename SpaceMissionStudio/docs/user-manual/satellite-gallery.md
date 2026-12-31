# Use the satellite gallery

Every satellite of the example missions is in one gallery, with its
picture. Start a new spacecraft as one of them, or put another one in
place of a spacecraft that you have.

![The satellite gallery with the pictures on the left and the chosen satellite on the right](../images/satellite_gallery.png)

These satellites are generic designs made for this app. They are not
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
   - or choose a kind, for example **Communications**.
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
folder `meshes` beside the scenario.

**Next:** [3D model](3d-model.md) ·
[Attitude and hardware](attitude-and-hardware.md)
