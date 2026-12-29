# Build a 3D model of your spacecraft

Give a spacecraft its mass, center of mass and moments of inertia. The
model also gives the flat plates (facets) that drag and sunlight push
on, and the look of the spacecraft in the 3D views.

You can build the model from simple shapes, import it from a CAD or
modelling tool as an `.obj` file, or do both.

| Template | What it shows |
|---|---|
| 28, "Octagonal bus from a 3D model" | A worked example |
| 43, "3D model: cylinders, spheres and an imported mesh" | Cylinders, spheres and a camera imported from a synthetic `.obj` file in millimetres (`scenarios/meshes/43_synthetic_camera.obj`, at `../meshes/` from the template) |

![The 3D model editor with template 28: an octagonal bus in blankets, with two solar arrays and a dish](../images/model_editor.png)

## Contents

- [Open the editor](#open-the-editor)
  - [Edit the model in the main window](#edit-the-model-in-the-main-window)
- [Build from shapes](#build-from-shapes)
- [Place a part](#place-a-part)
- [Groups of parts](#groups-of-parts)
- [Joints: hinges that turn parts](#joints-hinges-that-turn-parts)
- [Import a mesh file](#import-a-mesh-file)
- [Mass, center of mass and inertia](#mass-center-of-mass-and-inertia)
- [Mass report](#mass-report)
- [Measure and check](#measure-and-check)
- [Surfaces: drag and solar pressure](#surfaces-drag-and-solar-pressure)
- [What the model changes](#what-the-model-changes)
- [From the command line](#from-the-command-line)
- [Equipment, stowed configuration, materials and the analyses](#equipment-stowed-configuration-materials-and-the-analyses)

## Open the editor

1. Click **3D Model** at the top of the **Scenario** area, or
   **Tools › 3D Model...**.
   You can also open the spacecraft's **3D model** page in the scenario
   tree, and click **Build a 3D model...** (or
   **Open 3D model editor...** when it has a model).
2. If the scenario has more than one spacecraft, choose the spacecraft.
   You should see the 3D model editor in a window of its own.

| Part of the editor | What it shows |
|---|---|
| Top | The mass, the center of mass and the number of facets, what **OK** applies to the spacecraft, and the switches **Apply the mass properties** and **Apply the facets** |
| Left | The list of parts |
| Middle | The settings of the selected part |
| Right | The model in 3D. Drag to turn it, scroll to zoom. The red, green and blue lines are the body axes x, y and z at point B. The black diamond is the center of mass |

You can move the editor, make it small or put it on another screen, and
work in the main window while it is open. Each spacecraft has one
editor. When you open it again, the app brings it to the front.

| Button | What it does |
|---|---|
| **OK** | Stores the model and applies it to the spacecraft as it is then. A rename or another edit made in the main window in the meantime stays. **Edit › Undo** cancels it |
| **Cancel**, or close the window | Asks first when you changed something |

**File › New scenario**, **File › Open...** and **File › Quit** also ask
first while an editor holds changes.

### Edit the model in the main window

You can also edit the model in the main window, without a window of its
own.

1. Click **Model** on the navigation rail, or use **Go › Go to Spacecraft
   model** (Ctrl+Shift+1).
2. If the scenario has more than one spacecraft, choose the spacecraft
   at the top.
   You should see the parts, the selected part and the 3D view.

The list at the left has **Parts** and one page for each tab of the
editor (**Mass properties** to **Use**). On a tab's page, the 3D view
stays above the tab.

| Button | What it does |
|---|---|
| **Apply to** *spacecraft* | Does what **OK** does in the window |
| **Discard changes** | Goes back to the model as the scenario has it. It asks first when you changed something |
| **Open in own window** | Moves the editor, with your changes, to a window of its own |

It is the same editor as the window, so each spacecraft still has one
editor. If the editor of a spacecraft is open in a window, the page
tells you so. Click **Move it here** to bring it, with your changes, into
the main window. **3D Model...** then shows the page.

While the focus is in the editor, **Ctrl+Z**, **Ctrl+Y**, **Ctrl+N**,
**Ctrl+D** and **Delete** do what they do in the window. Elsewhere in the
main window they do the main window's commands.

## Build from shapes

1. Click **Add** and choose a shape:

   | Shape | Sizes |
   |---|---|
   | Box | Length x, y, z |
   | Prism | Width across flats and height. **Sides** 8 makes an octagon, 6 a hexagon |
   | Cylinder | Diameter, height |
   | Cone | Base diameter, height (base at -z, tip at +z) |
   | Sphere | Diameter |
   | Panel | Width (x), length (y), thickness (z): a solar panel or a radiator |

2. Set its **Position** (its centre, from B) and **Rotation** (roll,
   pitch, yaw, applied yaw first).
3. Set its **Mass**.
4. Set how the mass is spread. Use **Solid (through the volume)**, or
   **Shell (over the surface)** for a panel or a dish.
5. Clear **Counts toward the spacecraft's mass** for a part that you
   draw for a flexible solar array.
   That mass belongs to the settings of the array.

| Button or check box | What it does |
|---|---|
| **Duplicate** | Copies the selected part, for example a second panel. Then change its position |
| **Delete** | Removes the selected part |
| **Shown** | Clear it to hide a part from the views. The part keeps its mass and facets |

## Place a part

The row **Place** in the settings of a part writes its position and
rotation for you. Each button is one step that **Undo** takes back.

| Button | What it does |
|---|---|
| **Place against...** | Choose the other part, its face, the face of this part and a gap. The part turns as little as it must to face the other part, then moves so that the two faces meet, the gap apart. **In the face's plane** keeps it centred on the face, or where it is now |
| **−90°**, **+90°** | Turn the part a quarter turn about the body axis chosen beside them (Ctrl+[ and Ctrl+]) |
| **Point an axis...** | Turn the part so that one of its own axes points along a body axis |
| **Mirror copy** | Add a mirrored copy across the plane x = 0, y = 0 or z = 0. Its name has +y and −y swapped (for the y plane), and it keeps the face settings of the part |

The faces are those of the box around each part, in its own axes.
For example, to put a solar panel 0.1 m from the +y flat of a bus:

1. Select the panel and click **Place against...**.
2. Choose the bus and its face **+y**.
3. Choose the face **−y** of the panel and a gap of 0.1 m.

## Groups of parts

A group holds parts that move as one, for example a solar wing and its
hinge. A group has a position and a rotation of its own. The parts in it
are placed in the frame of the group. When you move or turn the group,
all its parts move with it. A group can be in another group.

1. In the list of parts, select the parts. Ctrl+click adds one part,
   Shift+click adds a range.
2. Open the **Groups** tab and click **New group**.
   The parts stay where they are, and the list shows "in" and the name
   of the group.
3. Select the group in the tab. Set its name, the group it is in, its
   position and its rotation.

| Control | What it does |
|---|---|
| **Group** (settings of a part) | Puts the part in a group, or in none. The part stays where it is. Its position and rotation then show the values in the frame of the group |
| **Remove group** (Groups tab) | Takes the group apart. Its parts and groups stay where they are |
| **Mirror copy** (Groups tab) | Adds a mirrored copy of the group, with all its parts, across the plane x = 0, y = 0 or z = 0. The names have +y and −y swapped (for the y plane) |
| **Filter parts** (above the list) | Shows only the parts whose name, shape or group holds the text |
| Selected parts button (beside the filter) | Changes all the selected parts in one step: put them in a group, show or hide them, count their mass or not, make their faces facets or not, or set their material |

The buttons of the row **Place** work in the body axes for a part in a
group too. A mirror copy of a part in a group stays in that group.
A stowed pose of a part in a group is in the frame of the group.

A model without groups is saved as before, so older versions of the app
can still open it.

## Joints: hinges that turn parts

A joint is a hinge. It turns the parts and groups it carries about a
line. A solar panel turns about its root hinge, an antenna about its
boom. The parts are placed as usual: that is the joint at 0°.

1. In the list of parts, select the parts that turn.
2. Open the **Joints** tab and click **New joint**.
   The hinge point starts at the position of the first part.
3. Set the **Hinge point** and the **Hinge direction** in the body frame.
   Or take them from a solar array with **Solar array**. Its root hinge
   folds the panel. Its drive axis turns it to the Sun. The joint then
   names the array, and **Results › 3D View** turns the parts it carries
   with the array's drive. Without a joint, the view turns the parts that
   lie where the array is.
4. Set the **Limits** and the **Deployed angle**.
5. When the parts fold for launch, tick **Moves for launch** and set the
   **Stowed angle**.

| Control | What it does |
|---|---|
| **Use the selected parts** | The joint carries the parts selected in the list |
| **Groups** | The groups the joint carries, with all their parts and groups |
| **Deployed angle** | The angle of the deployed model. Its facets, its mass properties and the run use it. At 0° nothing moves |
| **Stowed angle** | The angle of the stowed configuration: the **Stowed** view and the launcher check use it. A part with a stowed pose of its own keeps that pose |
| **Deploy** slider | Shows every joint between its stowed angle (0 %) and its deployed angle (100 %) in the 3D view only. It changes nothing in the model |
| **Remove joint** | Removes the joint. Its parts go back to where they are placed |

A solar array with a two-axis drive can have a joint for each axis. The
parts that only the joint along the drive axis carries, such as a boom,
turn with the drive but do not tip.

Angles are positive about the hinge direction (right hand). A joint can
sit on another joint, such as a panel hinge on a yoke. One joint must
then carry all the parts of the other. The inner joint turns first.

To see an arm or a boom move in **Results › 3D View**, give the joint the
name of the hinged or sliding segment. See
[Arms and booms](../models/arms-and-booms.md#in-the-3d-view).

When you rename a part or a group, its joints follow. When you delete
the last part of a joint, the joint goes too. The handles and the
**Place** row move a part where it is placed, at joint angle 0.

A model with joints needs schema version 17 or later, which older
versions of the app cannot open.

## Look at the model

The view at the right shows the model in the body frame, with the body
axes at B and the centre of mass. Drag to turn it and scroll to zoom.
Hold the pointer on a part to see its name. Click a part to select it in
the list.

| Button or key | What it does |
|---|---|
| **+X**, **−X**, **+Y**, **−Y**, **+Z**, **−Z** (keys 1 to 6) | Looks from that body axis towards the model. **+Z** and **−Z** keep +y up, the others +z |
| **Iso** (key 7) | Looks from +x, +y, +z (the view at the start) |
| **Fit** (key F) | Shows the full model again, from the same direction |
| **Display › Orthographic** | Parallel lines stay parallel: use it to check alignment and gaps |
| **Display › Wireframe** | Shows the edges of each part over faint faces, so you can see parts inside other parts |
| **Display › Facet normals** | Shows an arrow out of each facet that drag and sunlight push on. An arrow that points into the spacecraft shows a part that faces the wrong way |
| **Tools › Part labels** (key L) | Shows the name of each part above it |
| **Tools › Grid** (key G) | Shows lines in the body x-y plane through B. The spacing (1, 2 or 5 times a power of ten) shows at a corner |
| **Tools › Section › Cut across x, y or z** | Cuts all parts at a plane across that body axis, and outlines the cut. **Section at** under the buttons moves the plane. **Keep the other side** shows the other half. **No section** shows the full model again. The section changes only the view: the facets, the mass and the results stay those of the full model |
| **Tools › Move and turn handles** (key H) | Shows arrows and rings on the selected part. Click an arrow to move the part along that body axis by **Move step**. Click the **+** or **−** dot on a ring to turn the part about that body axis by **Turn step**. Each click is one step that **Undo** reverses |
| **Tools › Larger view** (key M) | The view takes the full window. Do it again to show the parts list, the form and the tabs again |

The keys work after you click in the view. A hidden part that you select
shows as a dashed box. The handles show only on the deployed model: while
the **Stowed** tab shows the stowed model, they do not show.

A new part starts at 0 kg. Its row in the parts list shows **needs a
mass** until you give it a mass or untick **Counts toward the
spacecraft's mass**.

## Import a mesh file

The editor reads Wavefront `.obj`, STL (`.stl`, binary or text) and
glTF 2.0 (`.gltf` or `.glb`) files. It reads the shell elements of
Nastran bulk data files (`.bdf` or `.nas`). It also reads STEP files (`.step`
or `.stp`) when the optional STEP reader is installed (see
[STEP files](#step-files)).

1. Click **Import mesh...** and choose the file.
   Each part of the file becomes a part of the model:

   | File | One part for each | Colour |
   |---|---|---|
   | `.obj` | object or group | from its `.mtl` file |
   | `.stl` | `solid` (a binary file is one part) | grey |
   | `.gltf`, `.glb` | node with a mesh, placed as in the file | from its material |
   | `.step`, `.stp` | product of the assembly, placed as in the file | from the file |
   | `.bdf`, `.nas` | shell property (`PID`), named by its HyperMesh or Femap comment | grey |

2. Set the **Units**: metres, millimetres, centimetres or inches.
   An `.obj`, STL or Nastran file does not store a unit.
   A glTF or STEP file is always read in metres.
3. Set the **Up axis**: **Z up (as the body frame)**, or
   **Y up (most modelling tools)**.
   An `.obj` or STL file does not store which way is up.
   A glTF file is always Y up, and the editor turns it to Z up.
4. To keep the scenario and its model together, tick
   **Copy the file into the scenario's folder (models/)**.
   This needs a saved scenario.
5. Give each imported part its mass.
   Each imported part starts with a mass of 0.

You can move, turn, scale, hide or delete imported parts, and add shapes
next to them. The triangles stay as imported.

A detailed file, such as a CAD export with hundreds of thousands of
triangles, takes a few seconds to read. The editor reads it in the
background and shows **Reading** with the file's name above the tabs.
You can keep working, or click **Cancel** to add nothing. While a
detailed model is worked out or drawn after an edit, the same place
shows **Updating the model…**. The values shown until then are the ones
from before the edit. **OK** always uses the latest values.

A mesh path relative to the scenario's folder goes with the scenario:
**File › Save as...** into another folder copies the file there
([Save into another folder](../../USER_MANUAL.md#save-into-another-folder)).

A **Solid** mass needs a closed surface. An open surface, such as a
single sheet, works only as a **Shell**, and the editor tells you so.

### STEP files

A STEP file holds the exact shapes of a CAD model. The editor turns its
solids into triangles with the optional STEP reader, cascadio. The
installers do not include it, because it is large (about 30 MB). To
install it into the Python that runs the app, type:

```
pip install "spacemissionstudio[step]"
```

Without it, the import of a STEP file stops and shows this command.
You can also export the model from the CAD tool as glTF, STL or `.obj`.

The STEP reader gives the model in metres, whatever unit the file uses.
Choose the up axis as for an `.obj` file. Curved faces become small flat
facets, at most about 9° apart, so a cylinder has 42 sides. Each time
the scenario opens, the editor reads the STEP file again in the
background.

### Nastran files

A Nastran bulk data file brings a structural finite element mesh, so the
thermal model can use the same mesh. The editor reads the `GRID` points
and the shell elements `CTRIA3`, `CQUAD4`, `CTRIA6` and `CQUAD8`. Each
quadrilateral becomes two triangles. Small field, large field and free
field cards are all read.

The editor names solid and beam elements as left out, because only shells
make the surface. It refuses a `GRID` in a coordinate system other than
the basic one, and an `INCLUDE`. Export the model as one file in the basic
system. To keep the elements as they are in the thermal model, give the
node the element type **Imported** on the Mesh tab
([Thermal model](thermal.md)).

To build the model from a concurrent-engineering model of IDM-CIC, click
**Import IDM-CIC model...** instead
([Import a spacecraft from IDM-CIC](idm-cic.md)).

## Mass, center of mass and inertia

The tab **Mass properties** has three sources:

| Source | What it uses |
|---|---|
| **Computed from the parts** | The masses, sizes and places of the parts give the total mass, the center of mass and the inertia about it |
| **Typed in** | The mass, the center of mass (from B) and the inertia about the center of mass that you type. **Start from the computed values** fills the fields with the values of the parts |
| **Imported from a file** | **Import file...** reads a JSON or CSV file, for example a mass report from a CAD tool in this format |

The scenario keeps the path and the SHA-256 of an imported file. A later
change of the file is a pre-run warning (`import.source_changed`). An
example of the CSV format:

```
quantity,value
mass_kg,152.4
com_x_m,0.012
com_y_m,-0.004
com_z_m,0.31
Ixx,18.2
Iyy,21.5
Izz,14.9
Ixy,-0.3
Ixz,0.1
Iyz,0.2
inertia_about,center_of_mass
products_of_inertia,tensor
```

| Key | Meaning |
|---|---|
| Units | kg, m and kg m^2, in body axes |
| `inertia_about` | `center_of_mass`, or `origin` for values about B. The app moves them to the center of mass |
| `products_of_inertia` | How the off-diagonal values are signed: `tensor` (Ixy = -∫xy dm) or `integral` (+∫xy dm, as some CAD tools give them) |

The JSON form has the same keys. The ICD gives the full format
(`compliance/docs/ICD.md`, 5.3.11).

**Result** shows the mass, the center of mass, the inertia and the
principal moments with their axes.

## Mass report

The tab **Mass report** is for a mass properties review.

| Part of the tab | What it shows |
|---|---|
| Total | The mass and center of mass of the parts and equipment that count, the volume of the counted parts and the area of all parts |
| **Inertia about** | The inertia about the center of mass, about body point B, or about a point that you type (x, y, z from B) |
| Table | One row for each part and each equipment item with a mass: mass, share of the total, center of mass, volume, area and material. Click a heading to sort. Select rows and press Ctrl+C to copy them. A part that does not count toward the mass is grey |
| Warning | The parts that count toward the mass but have 0 kg |

Volumes and areas of shapes are exact (a cylinder is not its drawn
polygon). An imported mesh that is not closed has no volume.

To give parts a mass:

- **From density**, beside the mass of a part: the density of its
  material times its volume. The part must be solid and have a
  material with a density.
- **Spread a mass by volume...**: type a total mass and tick the parts.
  Each gets a share in proportion to its volume, for example the groups
  of an imported CAD model. **Undo** takes it back.

To hand the numbers on:

- **Export report...** writes JSON (the total and every row, and the
  inertia about the point you chose) or CSV (the total). Both open again
  with **Mass properties › Import file...**.
- **Export table...** writes the rows as a CSV table for a spreadsheet.

## Measure and check

The tab **Measure and check** has three parts:

| Part of the tab | What it does |
|---|---|
| **Shortest distance** | Choose **From part** and **To part**. It shows the distance between their surfaces, the distance along x, y and z, and the closest point on each. The 3D view draws it as a dashed line. Very detailed parts are measured between their vertices, and the tab says "Approximate" |
| **Bounding box** | The size, center and corners of the selected part, or of the whole model when no part is selected |
| **Checks** | Parts that overlap (their surfaces cross, or one reaches into the other); a part inside another whose faces are still facets (untick **Its outer faces are facets** for an inner part such as a tank); an imported mesh wound inside out, whose facet normals point inward |

The checks only warn. Some models overlap parts on purpose, for example
a baffle that sits in its star tracker.

## Surfaces: drag and solar pressure

The outer faces of each part become facets, with the drag and reflection
coefficients of the part.

- Clear a face that touches another part, for example the face of a box
  on the bus. Then it does not count as exposed.
- Curved shapes give one facet for each segment, with the true area.
- An imported mesh gives one facet for each flat plane. Its faces are
  grouped by the axis of the part that they face most: **+x** to **-z**.
  You clear them and give them properties by these groups, as for a box.
- The tab **Surfaces** shows the number of facets and the area seen from
  each axis.
- In the simulation, the parts shade each other only when you tick
  **Shadow the facets with the 3D model** on the **Mass and drag** page.
  Then each facet pushes only with the part of it that the other parts
  leave open to the Sun or to the flow
  ([Facet shadowing](#facet-shadowing)).

### Facet shadowing

Before the run, rays from points on each facet go toward 400 directions
spread over the sphere. They give the lit part of each facet from each
direction. During the run, the part lit from the current Sun direction
cuts the facet's area for the solar pressure. The part lit from the
direction of the flow cuts it for the drag. The results add
`<sc>.facet_shadowing.sun_shaded_fraction` and
`<sc>.facet_shadowing.flow_shaded_fraction`: the part of the area turned
toward the Sun or the flow that other parts shade.

- Each facet must have the name of its face, `part: face`, as the facets
  that the model gives have. A facet with another name is never shaded,
  and the run warns (`run.facet_shadowing_unmatched`).
- The force is worked out once in each dynamics step and held over it.
- Light that one part reflects onto another is left out.
- Moving parts stay where they are in the deployed state, as the facets
  themselves do.

## What the model changes

When you click **OK**, the values of the model go into the spacecraft. A
message names what the app wrote:

- the **dry mass**: the mass of the model, plus that of the flexible
  solar arrays;
- the **center of mass**;
- the **inertia**, with the products of inertia;
- the **surface facets**, in full-attitude scenarios.

The tab **Use** tells what the next run takes from them in this
scenario:

| Simulation mode | What the run uses |
|---|---|
| **Orbit only** | Only the dry mass (for drag and solar pressure) |
| **Full attitude** | The mass properties drive the attitude dynamics. The facets give the drag and solar-pressure forces and torques |

After a run, an edit to the model marks the results as out of date, as
each edit does. While the model gives these fields, the app shows them
locked. The switches at the top of the editor, **Apply the mass
properties** and **Apply the facets**, switch each one off. The line
beside them says what **OK** will apply.

The center of mass matters. Facets, thrusters and sensors are placed
from B, so a center of mass away from B gives drag, sunlight and thrust a
torque.

The model and the values of the spacecraft can become different, for
example after an edit of the file. Then the **3D model** page and the
warnings of the **Scenario** area tell you so. **Apply the model** on the
**3D model** page puts them back in line, and so does **OK** in the
editor. An IDM-CIC import can put B at the centre of gravity of the
model, and move all of the spacecraft with it
([The origin of the body frame](idm-cic.md#the-origin-of-the-body-frame)).

Elsewhere in the app:

- The **Problems** panel lists a model that the app cannot build, or
  whose values are out of date. Double-click it to open the model editor
  of that spacecraft.
- **Scenario › Overview** shows a "3D model, N parts" badge for each
  spacecraft with a model, and the offset of the center of mass. Click
  the badge to open the model editor.

To save the model as a file, click **Export mesh...**. Choose
Wavefront `.obj` (with its `.mtl`), glTF binary `.glb` or glTF `.gltf`.
A glTF file is turned so that the body's +z is glTF's +y.

Choose **glTF for STK, with joints and attach points** to make a model
that Ansys STK can move. Each joint becomes an articulation that turns
its parts about the hinge (STK's "Angle"), starting at the deployed
angle. Each mounted item from the equipment list becomes an attach
point whose +z looks along its boresight, so that STK sensors can sit
on it. A joint linked to a solar array marks its parts as a solar panel
group, with the panel efficiency from the power budget. Other viewers
show this file as a plain glTF model.

## From the command line

| Command | What it does |
|---|---|
| `spacemissionstudio model scenario.json` | Reports each model |
| `... --apply` | Writes its values into the file |
| `... --export-obj FILE` | Saves it as `.obj` |
| `... --export-gltf FILE` | Saves it as glTF (`.glb` or `.gltf`) |
| `... --export-stk-gltf FILE` | Saves it as glTF for STK, with joints and attach points |

See [Use the command line](command-line.md#3d-models).

## Equipment, stowed configuration, materials and the analyses

The model can also hold:

- the mounted equipment of the spacecraft, with boresights, fields of
  view and exclusion angles;
- a stowed configuration;
- materials and maturity categories;
- a launcher envelope.

With them, the app checks the design and analyses a run
([Analyses built on the 3D model](model-analyses.md)).

The model is also the base of the thermal model of the spacecraft. In
the group **Thermal model** on the **3D model** page, click
**Generate from the 3D model**. The app makes a node for each part, its
faces and the contacts between parts
([Thermal analysis](thermal.md#build-a-thermal-model-from-your-3d-model)).

The analyses of a run are chosen in the group **Model analyses** on the
**3D model** page of the spacecraft.

### The tabs of the 3D model editor

| Tab | What it holds |
|---|---|
| **Mass properties**, **Mass report**, **Measure and check**, **Surfaces** | See [Mass, center of mass and inertia](#mass-center-of-mass-and-inertia), [Mass report](#mass-report), [Measure and check](#measure-and-check) and [Surfaces](#surfaces-drag-and-solar-pressure) |
| **Equipment** | What is mounted on the model. **Add** puts an item of the model on it: a camera, a nozzle, solar cells, a radiator, a unit with a mass. Give it a part to move with, a position and a boresight in the frame of that part, a field of view, the Sun, Earth and Moon exclusion angles, a plume half-angle for a nozzle, a mass, a thrust, a maturity and a subsystem |
| **Stowed** | The pose of the selected part folded for launch: tick **This part moves for launch (it has a stowed pose)**, then set its position and rotation. The tab also switches the view between the deployed and the stowed configuration. Equipment on a part moves with it |
| **Groups** | The groups of parts, each with its parts, and the name, group, position and rotation of the selected group. See [Groups of parts](#groups-of-parts) |
| **Joints** | The hinges of the model, each with what it carries, its hinge line, its limits and its deployed and stowed angles, and the **Deploy** slider. See [Joints](#joints-hinges-that-turn-parts) |
| **Materials** | The own materials of the model, with their values and their sources. The values include the conductivity and the optics at the end of life, with the mission age they are reached at. When you rename one, the app renames it in the parts and faces that use it. You cannot delete a material in use |
| **Budget and launcher** | The mass budget (the margin policy, a system margin in place of the margin of the policy, the mass limit and its source), and the launcher envelope that the stowed configuration must fit: a cylinder, a box or a profile of heights and radii, its separation plane and axis, and its mass and centre-of-mass limits with their source |

About the **Equipment** tab:

- The tab also lists the sensors, actuators and RF antenna of the
  spacecraft. **Mount on the model** gives one a place. A position or
  boresight that you do not tick comes from the definition of the
  device. Examples are the position and direction of a thruster, and the
  normal of a sun sensor.
  You still edit the device itself in its own form.
- An IDM-CIC import adds a thruster whose plume is drawn as a cone here,
  as a nozzle named after its equipment
  ([Devices found in the model](idm-cic.md#devices-found-in-the-model)).
- The view draws each field of view as a translucent cone along its
  boresight, and each plume as an amber cone behind its nozzle. The item
  selected in the tab is drawn stronger.

The part form also gives each part:

- a **material**: a sourced material of the library, or one of the model;
- a **maturity** category and a **subsystem**, for the mass budget;
- under **Per face**, a material and reflection coefficients for one
  face, in place of those of the part (blank keeps those of the part).
  The column **Optics (BOL→EOL)** shows the solar absorptance α and the
  emissivity ε that the thermal analysis takes from that material. For a
  material with optics at the end of life it shows both ends and the
  years. Thermal uses the same material for the face, so you set the
  optics of a face in one place.

When you rename a part, the app renames it everywhere it is named
(mounts, stowed poses, face properties). You cannot delete a part that
carries equipment until you move the equipment.

---

**Next:** [Attitude and hardware](attitude-and-hardware.md) ·
[How-to guides](README.md)
