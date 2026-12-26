# Import a spacecraft from IDM-CIC

Make the [3D model](3d-model.md) of a spacecraft from a
concurrent-engineering model of IDM-CIC, with its mass properties.
Bring in the sensors, actuators and power budget that the model gives.
Then import later versions of the model and keep your own changes.

SpaceMissionStudio reads IDM-CIC models (IDM-CIC is © CNES) with its own
reader, written from the published description of the format. It does
not use, include or download CNES software. It is not affiliated with or
endorsed by CNES. It only reads `.idm` files: it never writes them.

## What is imported

An IDM-CIC model (`.idm`) holds a system made of **elements** (a bus, a
payload module, an adapter). Each element has equipment placed in
coordinate systems. The model also has saved **configurations** (launch,
operations), and each piece of equipment has its shapes and mass. The
import makes the 3D model of the spacecraft from one configuration:

| In the IDM-CIC model | In the 3D model |
|---|---|
| A shape of an equipment (box, cylinder, cone, sphere, revolution solids and surfaces, extruded triangles and quadrangles, a tank, Boolean unions and differences) | A part, placed in the body frame, with the mass of the shape (the total, or per square or cubic metre times the area or volume) |
| An equipment with a typed-in mass, not computed from its shapes | A point mass at its centre of gravity. The shapes come as parts without mass, to see them |
| A tank and its filling in the configuration | The tank wall as a part, and its propellant (filling x capacity) as a hidden solid part in it |
| The articulations (hinges, slides) and the optional equipment of the configuration | The parts where that configuration puts them. Optional equipment only when the configuration enables it |
| A second configuration, for example the launch one | The stowed poses of the parts that are elsewhere in it. The launcher check uses them |
| Mass margins and maturity levels | Listed in the import summary, not applied: the model gets nominal masses |

**The body frame** is the frame of one element, which you choose. By
default it is the heaviest element that the others hang on. The import
takes the elements mounted on it, directly or through others. It leaves
out an element that is not mounted on it, and the summary tells why.
Examples are a ground jig, or an "orbit" element that only shows the
spacecraft.

The import can also add:

- sensors and actuators, from their names
  ([Devices found in the model](#devices-found-in-the-model));
- the bus load and solar panel of the power budget, from the power modes
  and solar arrays of the model ([Power from the model](#power-from-the-model)).

The import does not take:

- the performance of batteries and solar cells, and the specific impulse
  of a thruster. The thrust of a thruster and the capacity of a battery
  can come from the properties of your team
  ([Values from your team's properties](#values-from-your-teams-properties));
- the dissipation of the power modes, and thermal data;
- scenarios (trajectories and attitudes);
- the pictures and documents attached to the model;
- surface coefficients. The file has none, so the facets stay off unless
  you ask for them, with the default coefficients.

The import also leaves out the shapes without mass on layers that
IDM-CIC hides by default (fields of view, keep-out zones). The
field-of-view cone of a device still gives its axis
([Devices found in the model](#devices-found-in-the-model)).

## Import a model

**Before you start:** save the scenario as your own file. A built-in
template does not work: its folder is not yours to write to. The import
writes the shapes that are not primitives of the model as meshes to
`models/<spacecraft>_idm.obj` beside the scenario file. If you started
from a template, click **File › Save as...** in the main window (the
editor can stay open), and import again.

1. Open the 3D model editor: click **Tools › 3D Model...**, or
   **3D Model** at the top of the **Scenario** area.
2. Click **Import IDM-CIC model...**.
   You should see the dialog **Import IDM-CIC model**.
3. Click **Browse...** and choose the `.idm` file.
4. Set the options:

   | Field | What it sets |
   |---|---|
   | **Configuration** | The configuration to import, or **Default values** (each articulation, filling and optional equipment at its default) |
   | **Stowed configuration** | Optional: a second configuration whose poses become the stowed configuration |
   | **Body element** | The element whose frame is the body frame |
   | **Build drag and solar pressure facets from the imported shapes** | Facets from the imported boxes, cylinders, cones and spheres |
   | **Origin of the body frame** | See [The origin of the body frame](#the-origin-of-the-body-frame) |

5. Read what the import will do.
   The dialog shows the elements imported and left out, and the number of
   parts and point masses. It also shows the mass and each approximation.
6. If necessary, set the tabs **Devices found**, **Properties** and
   **Power** (sections below).
7. Click **Import**.
   The import puts the model in the editor. It tells what it added,
   updated and kept as edited.
8. Click **OK** in the 3D model editor.
   The model, the devices and the power values go into the spacecraft.

![The import dialog: the model file, the configuration, the stowed configuration, the body element, the facets and the origin of the body frame, what the import will do, and the Devices found tab (here scrolled to "Thruster 2", which goes to the 3D model from its plume cone), and the Properties and Power tabs](../images/idm_import.png)

On the command line:

```console
$ spacemissionstudio idm-info demosat.idm
$ spacemissionstudio idm-import demosat.idm scenario.json --spacecraft sat-1 \
      --configuration OPS --stowed-configuration LCH
```

| Command | What it does |
|---|---|
| `idm-info` | Lists the elements, configurations and approximations, and the devices, system modes, solar array panels and properties found. It writes nothing |
| `idm-import` | Writes the model, saves the scenario through the change history, and prints the same summary as the dialog |

Both take `--configuration` and `--body-element`. `idm-import` also
takes `--stowed-configuration`, `--apply-facets`, `--origin element|cog`
and `--out`, and the options of the sections below (`--devices`,
`--bus-load`, `--solar-panels`, `--battery`, `--property-map`).

## The origin of the body frame

| Origin | What it gives |
|---|---|
| **The body element's frame (as in IDM-CIC)** (default) | The origin of the body element, as in IDM-CIC. Each position (parts, sensors, actuators, panels) reads as it does there |
| **The centre of gravity** | The origin at the centre of gravity of the model as imported |

With the default, the centre of gravity is usually somewhere else. The
summary tells where, for example "the centre of gravity is [0.35,
-0.013, -0.006] m from it". The simulation is correct in both cases. It
takes the centre of gravity from the origin (**Center of mass** on the
**Mass and drag** page). So drag, solar pressure and thrust push about the
true centre of gravity.

With **The centre of gravity**:

1. The import computes the centre of gravity of the model as imported,
   to the micrometre. The propellant is included, as the configuration
   fills the tanks.
2. It moves **each** position of the spacecraft with the origin. So the
   positions stay where they are on the spacecraft:
   - the parts, point masses, stowed poses and launcher plane of the
     model;
   - the sensors, actuators, thrusters, wheels, RF antenna, facets, fuel
     tank and solar array hinges, also those that you entered by hand.

   A position in the own frame of a part moves with the part.
3. The centre of mass is then zero. The summary lists what moved, and by
   how much.

The app keeps the choice. The next import of the model (a newer version,
for example) puts the origin at the centre of gravity again, wherever it
is now. It moves all positions by the difference. To put everything back
where IDM-CIC has it, choose **The body element's frame (as in IDM-CIC)**
again.

## Devices found in the model

An IDM-CIC model tells the name of each equipment, its subsystem, its
mass and where it is. It does not tell how the equipment performs. The
import reads the names, in English or French (it ignores accents). The
tab **Devices found** lists each equipment whose name names a device:

| Found | Names such as | Added? |
|---|---|---|
| Star tracker | Star tracker, Senseur stellaire | Yes (the head only, not its electronics) |
| Gyro / IMU | Gyro, IMU, Gyromètre | Yes |
| Sun sensor | Sun sensor, SAS, Senseur solaire | Yes |
| Magnetometer | Magnetometer, Magnétomètre | Yes |
| Reaction wheel | Reaction wheel, Inertia wheel, Roue | With a catalog product |
| Magnetorquer | Magnetorquer, Magneto torquer, Magnétocoupleur | With a catalog product |
| Thruster | Thruster, Propulseur | To the 3D model, when a plume cone shows its direction |
| Solar array | Solar panel, Panneau solaire | Listed only |
| Battery | Battery, Batterie | Listed only |

A part of a device is not a device. Examples are the electronics of a
star tracker, the support of a wheel and the mechanism of a solar array. The equipment of
the structure, thermal and harness subsystems is not a device.

The table has these columns for each device:

| Column | What it sets |
|---|---|
| **Add** | Whether the import adds it to the sensors or actuators of the spacecraft, at its place in the model |
| **Axis** | The boresight, spin axis or dipole axis of the device |
| **Catalog product** | A product from the device catalog of SpaceMissionStudio. If the name of the equipment includes the name of a product ("Star tracker head ST200"), the app chooses that product. The device takes its published values |

**Axis.** The device is already turned as its equipment is placed in the
model: a wheel of a pyramid keeps its tilt. The axis tells which
direction of the equipment matters.

- The app chooses **from the model** when the shapes of the equipment
  show the axis. A field-of-view cone gives the boresight of a sensor
  (from its tip to its wide end). It also gives its field of view, drawn
  in the 3D view. A cylinder gives the spin axis of a wheel or the rod axis of a
  magnetorquer. The tooltip names the shape and gives the vector.
- When the shapes show no axis (a gyro drawn as a box), the axis is +z
  of the frame of the equipment. IDM-CIC builds cylinders and cones
  along that axis.
- You can choose any axis of that frame instead.

**Nothing is estimated.**

- A star tracker, gyro, sun sensor or magnetometer without a product
  runs with the Basilisk defaults for its kind. The pre-run checks tell
  so for each one (`import.device_defaults`). Set its values, choose a
  product, or map a property that gives them.
- The import adds a reaction wheel or a magnetorquer only with a
  product, or with properties that give its torque and inertia, or its
  dipole. Basilisk cannot build one without them, and the file has no
  field for them
  ([Values from your team's properties](#values-from-your-teams-properties)).
- The import lists solar arrays and batteries, but does not add them.
  The power budget takes one panel area and one battery for the full
  spacecraft. The panels of the solar arrays and the capacity property
  of the batteries can set them ([Power from the model](#power-from-the-model)).

### Thrusters

A thruster goes to the **Equipment** of the 3D model, not to the
actuators. The actuators are the attitude-control thrusters that the
simulation fires. On the 3D model, the design checks use the thruster:
plume impingement and the thrust authority matrix
([Analyses built on the 3D model](model-analyses.md)).

A team often draws the plume of a thruster as a cone on the
field-of-view layer. From that cone the import reads:

| Value | From the cone |
|---|---|
| Where it is | Where the plume starts: the tip of the cone |
| Which way it pushes | Against the plume, from the wide end of the cone to its tip |
| The plume half-angle | Half the angle of the cone |
| Its thrust | From the catalog product, or from a mapped thrust property of your team. Without either, the thruster has no thrust, and the authority matrix counts it per newton |

The thruster gets the name of its equipment with "nozzle" added
("Thruster 2 nozzle"). It has no mass: the import already counts the mass
of the equipment at its place.

The import does not add a thruster whose shapes show no plume cone,
unless you tick it. Then it pushes along the axis that you choose, from
its centre of mass, with no plume half-angle. A spacecraft without a 3D
model cannot take a thruster.

### When the import adds the devices

The import adds the devices when you click **OK** in the 3D model
editor.

- The import does not add a device that the spacecraft cannot take as it
  is, for example a magnetorquer without magnetic momentum management.
  The message after **OK** tells why.
- An orbit-only scenario simulates no sensors or actuators. The import
  lists them, but does not add them.
- A newer version of the model adds the devices that are new in it. A
  device that an earlier import added stays as it is, with your edits.
- The scenario records each added device: its values, the product or
  "Basilisk's defaults", and the IDM-CIC unit that it came from.

On the command line, `idm-import --devices` adds the devices that the
dialog adds by default. `idm-info` lists the devices found.

## Power from the model

In IDM-CIC, an equipment can have **power modes** (Off, On, Standby),
each with a power. The system has **system modes** (Survival, Downlink).
A system mode puts each equipment in one of its power modes, through an
element mode or directly, or gives it a custom power. Each system mode
has a duty cycle: the part of the lifetime spent in it.

For each system mode, the import adds up the power of the imported
equipment in it, and shows the totals in the summary. Powers are in
watts.

- The summary also shows the duty-cycle average when the duty cycles add
  up to one. Else a part of the lifetime is not placed, and there is no
  average.
- An equipment with power modes that a system mode does not put in any
  mode counts as 0 W there. The import record tells how many there were.

On the tab **Power**, tick what you want to set:

| Check box | What it sets |
|---|---|
| **Set the bus load from** a system mode (or the duty-cycle average) | The constant bus load of the power budget becomes that total. Choose the mode that matters for the run: the mode that it spends the most time in, or the worst case. To change the mode during the run, see [Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run) |
| **Set the panel area and normal** | From the solar arrays found by name. The area is the largest flat face of each panel (a thin box or a flat surface; the other flat shapes of the panel are its layers), added up for the panels along one normal line. The normal is that line in the body frame. The file does not tell which side has the cells, so you choose it (+ or -). The import leaves out the panels along other lines, and the summary tells how many lines there were |
| **Set the battery capacity from the batteries' capacity property** | The sum of the capacity property of the batteries, after you map it on the tab **Properties** ([Values from your team's properties](#values-from-your-teams-properties)) |

The import sets nothing that you do not tick.

- If the spacecraft has no power budget, the panels make one. It gets
  the panel efficiency and the battery of the spacecraft editor (the
  capacity from the file, if you set it). The file does not give them,
  and the pre-run checks tell so until you set them on the
  **Power** page (`import.power_defaults`).
- A bus load alone needs a power budget to go in.
- The import sets the values when you click **OK** in the 3D model
  editor. An orbit-only scenario simulates no power budget, so the
  import sets nothing.

The scenario records what the import set and how: the system mode and
its number of equipment, the panels and the side that you chose.
**Scenario › Overview** shows a value that you changed after the import,
as for the other imported values.

On the command line, `idm-import --bus-load MODE` (the name of a system
mode, or `average`), `--solar-panels +` or `-` and `--battery` do the
same. `idm-info` lists the system modes with their totals, and the
panels.

`idm-import --budgets` also keeps the modes themselves, in the `budgets`
section of the spacecraft ([Equipment list and power budget](budgets.md)):

- one equipment item for each imported unit that uses power, with the
  power modes that its system modes use;
- one system mode for each system mode, with its duty cycle.

A system mode leaves out a unit that it does not cover, so the power of
that unit there is unknown (not 0 W). The file gives no converter
efficiency, distribution loss or margin, so they are placeholders ("TBD")
until you set them. `spacemissionstudio budgets` then prints the power
budget of each mode. The bus load is set as before.

## Values from your team's properties

A team often keeps performance values in its IDM-CIC model as
**properties** of the equipment, its own or from its templates. Examples
are "Max torque" on a reaction wheel, "Capacity" on a battery and "Field
of view" on a sun sensor. Their names are those of the team, and most of
their values have no unit ("12" can be mN·m or N·m). So the import reads
none of them by itself.

1. Open the tab **Properties**.
   It lists each property name on the equipment of the devices. Each row
   gives the type, the devices that carry it and its values.
2. For each property that you want, choose **Use as**: the value that it
   gives.
3. Choose its **Unit**: the unit of its values.

| Use as | Units | On the command line |
|---|---|---|
| Reaction wheel: maximum torque | N·m, mN·m | `reaction_wheel.u_max` |
| Reaction wheel: inertia about the spin axis | kg·m², g·cm² | `reaction_wheel.Js` |
| Reaction wheel: maximum speed | RPM, rad/s | `reaction_wheel.Omega_max` |
| Reaction wheel: maximum momentum | N·m·s, mN·m·s | `reaction_wheel.maxMomentum` |
| Magnetorquer: maximum dipole | A·m² | `magnetic_torque_rod.max_dipole_a_m2` |
| Star tracker: attitude noise (1-sigma) | arcsec, deg, rad | `star_tracker.noise_arcsec` |
| Gyro / IMU: rate noise (1-sigma) | rad/s, deg/s, deg/h | `imu.gyro_noise_rad_s` |
| Sun sensor: full field of view | deg, rad | `coarse_sun_sensor.fov_deg` |
| Thruster: thrust | N, mN | `thruster.MaxThrust` |
| Battery: capacity | W·h, kW·h | `battery.capacity_wh` |

The app offers a unit only when the type of the property has the
dimension of the value. An example is an angle for a field of view, in
degrees (the unit of the format for angles). A property of another type
(a speed typed as a distance occurs) or without a type has no unit: you
choose it.

- A device takes the mapped values, in place of those of its catalog
  product.
- A reaction wheel or magnetorquer can come in without a product when
  its properties give each value that it needs. These are the torque and
  inertia, or the torque, maximum speed and momentum, or a dipole. The
  app then ticks it for you.
- A wheel takes its inertia or its maximum momentum, not both. Map one,
  and it replaces the other value of a product.
- A property that you map but that is empty on an equipment gives
  nothing. Its row tells so.
- The import record tells, for each device, which values came from which
  property, in which unit.

The app keeps the mapping with the import. So it reads a newer version
of the model in the same way, and the dialog shows the mapping next time.

On the command line, give each mapping as
`--property-map 'NAME=KIND.PARAM[UNIT]'`, with `KIND.PARAM` from the
table above. Write the unit with `*` and `^` (`mN*m`, `kg*m^2`), for
example `--property-map 'Max torque=reaction_wheel.u_max[mN*m]'`. Repeat
the option for each property. Without the option, the import uses the
mapping of the last import of the spacecraft. `--property-map none`
removes it. `idm-info` lists the properties found and the values that
they can give.

## What is approximated

The summary lists each approximation, by reason, with the parts that it
concerns:

| Item | Approximation |
|---|---|
| Boolean operations | A union adds a body, and a difference removes one. This is exact when united bodies do not overlap and removed bodies are in the rest. Other operations (intersections, section planes) put the mass of the shape at a point |
| STEP and Collada models, pipes, labels and paths | They have no geometry here. Their mass becomes a point mass at the origin of the shape |
| Lines and arcs (wires) | Points. With no mass, the import leaves them out |
| Curved shapes | Triangle meshes whose circles keep their true area. So cylinders and cones have their exact volume. Spheres and tori are within about 0.3 % |
| Rounded edges and the stretch factor of a shape | Not modelled |
| A typed-in inertia matrix | Reported, not applied: the file does not state its reference point and axes |

The [design note](../developer/idm-cic-integration.md) gives the
conventions of the reader (rotation order, shape origins). They were set
against example models. If a part is at a place that you do not expect,
report it with the shape type.

## Import a newer version

Import the newer file in the same way, into the same spacecraft. Each
imported part and point mass keeps the identifier (the `fullId`) of the
object that it came from. So the import finds them, also if you renamed
them:

| Case | What the import does |
|---|---|
| A value that the file set last time, not changed by you | Updates it |
| A value that you changed after the last import | Keeps it. The summary lists it as **kept as edited** |
| A new object | Adds it |
| An object that the file no longer has | Keeps it, and does not delete it. The summary lists it, and **Scenario › Overview** warns about it (`import.source_item_gone`) until you remove it or keep it as your own |
| Values that you added yourself (materials, maturity, face properties) | Never changes them |

## Where the values came from

The scenario records the import:

- the path of the file and its SHA-256, and the model version;
- the configurations and the body element used;
- each imported value, under the identifier of its object.

**Scenario › Overview** warns when the file changed after the import
(`import.source_changed`), or is not there any more
(`import.source_missing`). The provenance of each run lists the import.

---

**Next:** [3D model](3d-model.md) ·
[How-to guides](README.md)
