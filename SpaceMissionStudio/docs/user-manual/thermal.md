# Thermal analysis

Give a spacecraft a thermal model on its 3D model, and solve it on a
run. Then study it, read its temperatures and export them.

| Template | What it shows |
|---|---|
| 33 | The basics, on a 150 kg microsatellite with a meshed bus, arrays and radiator |
| 34 | Flexible solar arrays (meshed) and a thermal Monte Carlo |
| 48 | A detailed 39-node model of an imaging satellite, its panels, radiators and arrays meshed |

The method and its sources are in
[docs/models/thermal.md](../models/thermal.md).

The analysis is for spacecraft of about 100 kg and more, around the
Earth or Mars. It runs after a run, on what the run recorded: the orbit,
the attitude and the eclipses. It does not change the run.

## Build a thermal model from your 3D model

**Before you start:** the spacecraft needs a 3D model
([3D model](3d-model.md)), with a mass on each part. If possible, give
each part its material.

1. Open the spacecraft's **Thermal model** page in the scenario tree
   (**Scenario › Spacecraft ›** the name **› Thermal model**). Or click
   **Thermal** on the navigation rail, then **Model** in its list, and
   pick the spacecraft. Both show the same editor: an edit in one is in
   the other. In the command palette (`Ctrl+K`), type `thermal` and
   choose **Thermal › Edit thermal model of** the name.
   In **Orbit only** mode, the page says that thermal needs the
   attitude. Click **Switch to Full attitude** (Undo goes back).
2. Tick the group **Thermal model**.
3. Click **Generate from the 3D model**. The dialog
   **Generate the thermal model from the 3D model** opens. Its preview
   on the right shows the mesh, each node in its own colour.

   ![The Generate dialog for template 33: the element size, the contact coefficient and the parts table on the left, the meshed preview on the right, and "13 nodes, 4054 elements, 18 contact conductors" under it](../images/thermal_generate_dialog.png)
4. Change what you need. The preview follows about a third of a second
   after each change:

   | Choice | What it does |
   |---|---|
   | **Element size** | **Auto**: a size for about 4000 elements in all (5 cm on a 150 kg microsatellite). Clear **Auto** to type a size in m |
   | **Contact coefficient** | **Bare bolted joint** (136 W/(m²·K)), **Joint with a filler** (2640 W/(m²·K)), or **Typed** |
   | **Contact conductor where two parts touch**, **Mount each enclosed part on its holder** | Clear them to add these conductors yourself |
   | **Include** | Clear it to leave a part out. The preview draws it grey |
   | **Node** | Give two parts the same name to put them in one node |
   | **Element [m]**, **Shell t [m]**, **Shell k [W/(m·K)]** | The part's own mesh. Blank: the model's size, the thickness from the part's mass, the material's conductivity |
   | **Material**, **Coating** | The node's material (its specific heat) and a coating for all faces of the part |

5. Click **Generate** when the summary under the preview gives the
   count of nodes and elements. The model is always meshed. The
   choices are not saved: they go into the tables.
   You should see the tables filled in:

   | Item | What the app makes |
   |---|---|
   | A node for each part | With the mass of the part and the specific heat of its material (that of aluminium 6061-T6 when it names none). The node's **Element [m]** holds a size suggested for about 4000 elements in all (5 cm on a 150 kg microsatellite), so each part is cut into elements with a temperature of their own ([Mesh a node](#mesh-a-node)) |
   | A face entry for each part | With the optics of its material, where the library has them |
   | A contact conductor | Where two parts touch, over the exact touching area, at the coefficient of a bare bolted joint (136 W/(m^2 K)). A part inside another one (out of the surface model) is mounted over its largest face |
   | A node for each flexible solar array | Named `solar array <name>`, with solar cells on its `cells` face and black paint on its `back` |

6. Connect each array node to the bus yourself: add a conductor of kind
   `value` with the conductance of the hinge.
   The app leaves out a model part drawn for an array, with
   **Counts toward the spacecraft's mass** off. So the array does not
   count twice.
7. On the tab **Faces**, give the faces their optics:
   - a row with a part and no face covers all the faces of the part;
   - a row with a face (`+z`, `side 1`) overrides it for that face;
   - pick a **Coating** from the library, or type an absorptance and an
     emissivity. The library has white paint, black paint, silvered
     Teflon, solar cells and MLI outer layers;
   - for a blanket, give **MLI e\*** (0.01 to 0.05 is usual) with the
     coating of the outer layer;
   - mark the radiator faces in the column **Radiator**.

   A thin panel has a face on each side, each with its own optics.
8. Where a property changes with temperature, give a table:
   - a node's specific heat: double-click its **cp(T)** cell;
   - a `material` conductor's conductivity: select the conductor and
     click **Add a k(T) table...** (or **Edit k(T)...**) under the
     table.

   The table editor opens under the table, with a row for each
   temperature and a plot of the table. Each valid table goes into the
   model at once; the editor says what is wrong until the table is valid
   (at least two rows, temperatures increasing, values above zero).
   **Done** closes it. The app interpolates linearly between the rows,
   and holds the end values beyond the ends. On the JSON page the tables
   are `specific_heat_table` (`[[degC, J/(kg K)], ...]`) and
   `conductivity_table` (`[[degC, W/(m K)], ...]`).
9. On the tab **Couplings**, under **Conductors**, replace the contacts
   that are not bolted joints. Choose the **Kind** in the table. Then
   select the row: the form under it shows the inputs of that kind.

   | Kind | What it takes |
   |---|---|
   | `value` | A conductance in W/K (standoffs, isolating washers) |
   | `material` | A material or a conductivity, a length and a section: the app computes `k A / L` |
   | `contact` | An area and a coefficient |
10. Add what the model cannot know:

   | Tab | Table | What to give |
   |---|---|---|
   | **Heat loads** | **Dissipation** | The heat of each unit: a power in W, or the name of a power-budget load to follow (`bus`, `comms`, `transmitter`, `instrument:<name>`), or `wheel:<name>`: the heat that the motor of a reaction wheel with a motor-thermal model gives its mount during the run |
   | **Heat loads** | **Dissipation** › **Profile** | The power over time, as factors on it: a **table** of `time:factor` pairs from the run's start (with **Repeat [s]**), **eclipse** (`sunlight=1, eclipse=0`), **modes** of the flown plan (`target=2, other=1`) or ground **contacts** (`contact=1, other=0`). Blank: constant |
   | **Heat loads** | **Heaters** | The node, the power, and the on and off temperatures of the thermostat |
   | **Heat loads** | **Heaters** › control columns | **Thermostat node** (another node), **Backup [°C]** (a thermostat in series that opens above its off value), **Failure** (stuck closed or stuck open, for a failure case), **Duty [-]** (the share of the power delivered), **By mode [°C]** (`target=10/15`: set points per pointing mode of the flown plan). Blank: one thermostat on the heater's node |
   | **Heat loads** | **Thermal sensors** | A thermal sensor of the spacecraft and the node that it reads. **Summary** then compares the node with the sensor's own reading in the run |
   | **Couplings** | **Heat pipes** | The two nodes, the conductance in W/K and the operating range |
   | **Couplings** | **Radiative links** | An effective area between two nodes, when two inner surfaces see each other |
   | **Nodes** | Each node | Its **Operating [°C]** and **Survival [°C]** ranges: double-click the cell and give the lowest and the highest temperature; clear the box for no range |

11. Check the values the solver will use, before you solve. They are in
   the read-only columns of the tables, in grey:

   | Tab | Column | What it is |
   |---|---|---|
   | **Nodes** | **C used [J/K]** | The heat capacity: given, or mass × specific heat (of the node, its material, its parts' materials, or aluminium 6061-T6). A cp(T) node shows it at 20 °C |
   | **Faces** | **α used**, **ε used** | The optics on the faces of the entry, MLI included: typed, from the coating, or from the material of the 3D model. A range where the faces differ |
   | **Couplings** | **G used [W/K]** | The conductance of the conductor. A k(T) conductor shows it at the first temperature of the table; the solve reads the table at the mean temperature of the two nodes |

   Hold the pointer over a value to see where it comes from. A cell with
   "—" has no value; hold the pointer over it to see why (a part not in
   the 3D model, an input missing, a cell that does not read yet).
12. Read the **Problems** panel.
   It lists the faces in no node or without optics. It lists the nodes
   without capacity or without a path to space. It also lists the faces
   that another part can shade ([Shading](#shading)).

The scenario file holds the same section as the spacecraft's `thermal`.
The JSON page edits it, with completion and help. On the command line,
`spacemissionstudio thermal scenario.json --generate out.json` writes the
scenario with a generated model.

## Mesh a node

A lumped node has one temperature for all its parts. A meshed node is
cut into elements of about the size you give. Each element has its own
temperature, so the 3D view shows how the temperature spreads over a
panel.

1. On the tab **Nodes**, type a size in the node's **Element [m]**.
   For a 1 m spacecraft, 0.05 to 0.2 m is usual. Leave it blank to keep
   the node lumped.
2. Give the wall's conducting thickness in **Shell t [m]**, if you know
   it. For a honeycomb panel, add its two face sheets. Blank: the parts'
   mass over their material's density and their area.
3. Give **Shell k [W/(m·K)]** if the wall is not the part's material.
   Blank: the material's, or aluminium 6061-T6's (167 W/(m·K)).

What the app does with a meshed node:

| Item | How it lands on the elements |
|---|---|
| Heat capacity | Shared by the parts' mass, then by element area |
| Conduction inside the node | Between neighbouring elements, `k t L / d` (edge length `L`, centre distance `d`, folded across a box's edges) |
| Two nodes sharing a part (the panels of one box) | Only the conductors you typed, as in a lumped model |
| Contact conductor | On the element pairs that touch, by their shared area |
| Other conductors, heat pipes, radiative links | On the elements of each end nearest the other end, by area |
| Dissipation and heaters | Spread by area; a thermostat reads the node's mean temperature |
| Limits | Checked against the coldest and the hottest element |

The results still list one row per node: its mean, its coldest and its
hottest element. For each case, **Save** also writes two files:

- `thermal_<case>_elements.csv`: each element's node, part, face, area
  and centre;
- `thermal_<case>_element_temperature.csv`: each element's temperature
  over time.

A meshed solve takes longer: template 33's four cases take about 30 s
instead of 4 s. Ray-traced exchange is not available on a meshed model
yet; ray-traced shading is, element by element.

A thermal model with a mesh saves as version 5 of the section. Versions
of SpaceMissionStudio before 2.29.0 do not open it.

## Choose the cases

With no cases, you get three: **nominal**, **hot** and **cold**. They
take the solar constant (1367, 1414, 1322 W/m^2). They take the albedo
and planetary infrared of the NASA guideline (NASA/TM-2001-211221) for
the inclination band of the orbit. Hot and cold use its combined pairs at
90-minute averaging, corrected for the beta angle of the run.

On the tab **Cases**, a case has a name, a preset and overrides. Select
a case: its overrides show under the table, one row each. Pick the
**Parameter** by its name (as the Studies tab names it), and give the
**Value in this case**; **Model's value** shows what the model has. Use
**Other parameter, by its path** for a parameter that is not in the
list. The editor reads the value by the parameter's type (a number, yes
or no, text) and says which row is wrong; the case keeps its last valid
overrides until then.

An override is any value of the thermal model, by its path. On the JSON
page the safe-mode case of template 33 is:

```json
{"name": "cold safe mode", "preset": "cold",
 "overrides": {"dissipations[avionics].source": "", "dissipations[avionics].power_w": 15.0}}
```

A path names each record by its name: `faces[bus:+x].absorptance`,
`nodes[battery].capacitance_j_k`, `heaters[battery heater A].on_c`,
`environment.albedo`.

### Name a value that sets several fields

Under **Parameters** on the tab **Cases**, a parameter has a name, a
value, a unit and the fields that it **Sets**. A parameter
`radiator_eps` that sets `faces[radiator:+x].emissivity` and
`faces[radiator:-x].emissivity` gives both faces one emissivity. A case,
a sweep or a goal seek changes it by its path,
`parameters[radiator_eps].value`. The Studies list offers the named
parameters first, and leaves out the fields that they set.

On the tab **Faces**, **Area ×** scales the radiating area of a face.
Use it for a radiator that is larger or smaller than the 3D model. It
is 1 by default.

Parameters and an area scale make the file use thermal section version
9. SpaceMissionStudio 2.31.0 and earlier cannot open such a file.

### Share materials and end-of-life optics in a library

**Material library...**, above the tabs, opens the project's own
materials. A library is one file (`.materials.json`) that several
scenarios can share. Each material has its optics at the beginning of
life (**α BOL**, **ε BOL**). It can have them at the end of life too
(**α EOL**, **ε EOL**), with the mission age at which they are reached
(**EOL reached at**). It can also have a conductivity, a specific heat, a
density and the other fields of a model's material, and a source.

1. Click **Add material** and type its values and where they come from.
2. Click **Save as...** and choose the file.
3. Click **Use in this spacecraft**.
   The 3D model gets a copy of each material of the file. The Material
   and Coating cells offer them.

A run reads only the copies, never the file. When another scenario
changes the file, the window says which materials differ. **Use in this
spacecraft** again brings the copies up to date. **Unlink** keeps the
copies as the model's own materials.

On the tab **Solver**, **Mission age** sets the age the optics are taken
at. Each material with end-of-life optics moves linearly from its
beginning-of-life values toward them, and keeps its end-of-life values
after their age. Blank is the beginning of life. A case sets it with the
override `environment.age_years`, for example a hot case at end of life:

```json
{"name": "hot EOL", "preset": "hot", "overrides": {"environment.age_years": 7}}
```

The notes of the case say how far each material has moved. A mission age
makes the file use thermal section version 10. SpaceMissionStudio 2.31.0
and earlier cannot open such a file.

### Fly a case at its own epoch, beta angle or attitude

The orbit and the epoch of the run set the beta angle, the angle of the
Sun to the orbit plane. The run also sets the attitude. A case can fly
its own instead. Set one of these on the tab **Cases**:

| Column | What the case flies |
|---|---|
| **Epoch (UTC)** | The orbit at this epoch, for example `2030-06-21T12:00:00` |
| **Beta** | `highest`: the epoch of the highest \|beta\| in the year after the run's epoch (the longest sunlight, often the hot case). `lowest`: the epoch of the lowest \|beta\| (the longest eclipse, often the cold case) |
| **Beta target [°]** | The epoch in that year whose beta angle is nearest this value |
| **Attitude** | This attitude mode: `inertial3D`, `hillPoint` (nadir), `velocityPoint` or `sunSafePoint`. Blank: the run's |

Give at most one of the three epoch columns. The attitude goes with any
of them, or alone.

For such a case, **Solve** first flies the spacecraft alone with
Basilisk, at that epoch and in that attitude. The pass is one and a half
to two orbits long. Solve then solves the case on that pass.

The node of the orbit moves by its J2 drift from the run's epoch, so a Sun-synchronous orbit keeps its local time.
The pass leaves out the other spacecraft, the Mission Sequence and the
operations plan. Each pass takes a few seconds; two cases with the same
epoch and attitude share one. Only Earth orbits can fly a case.

On the tab **Notes**, **Where each case flies** gives each case's epoch,
**The run** or **Own pass**, the attitude and the beta range.
**Over the run** also gives the beta angle over the year after the
run's epoch. A hot or cold case that flies the run gets a note when the
year's highest (or lowest) |beta| is more than 10° away.

On the JSON page:

```json
{"name": "hot, highest beta", "preset": "hot", "beta_extreme": "highest"}
```

A thermal model with such a case saves as version 3 of the section.
Versions of SpaceMissionStudio before 2.29.0 do not open it.

## Solve and read the results

The **Thermal** area on the navigation rail holds the whole job in one
list:

| Page | What it is for |
|---|---|
| **Overview** | Each spacecraft's thermal model: nodes, mesh, cases |
| **Model** | The thermal model editor of the spacecraft picked |
| **Cases** | The cases, the Monte Carlo, the margins and the solver settings |
| **Solve** | Solve the last run and follow the solve |
| **Results** | The temperatures, findings, plots and the 3D model |
| **Studies** | Sweeps, goal seek, correlation, sensitivity and Monte Carlo |

A strip over the pages shows the four steps: **Model**, **Run**,
**Solve** and **Results**. Each step shows its state by an icon and a
word. Click a step to open its page. The button on the right does the
next step, for example **Run and solve**.

1. Click **Run and solve** on the strip. Or run the scenario and
   click **Solve**.
   A spacecraft with a thermal model records what the analysis needs.
2. **Run › Thermal** and **Results › Thermal** show the same page as
   **Thermal › Solve** and **Results**. It moves to the area you open,
   with its results and settings.
3. Choose the **Spacecraft** and click **Solve**.
   To solve only some cases, untick the others in **All cases** beside
   **Solve** first. Sizing the heaters takes most of the time: clear
   **Size the heaters** to skip it.
   You should see the Solve monitor while it solves
   ([Follow a solve](#follow-a-solve)). Then you see the results and the
   number of cases solved.
4. Read the findings: limit violations, the shading warning, a start that
   did not converge, a step that is too long.
   The chip beside the status line counts them. **Show in Problems**
   opens the **Problems** panel (`Ctrl+J`), which lists them.
5. Choose the **Case** and the **Node** above the tabs.
   Each tab shows them.

| Tab | What it shows |
|---|---|
| **Temperatures** | Each node, or the node picked with its operating band (green) and survival band (amber), each named in the legend |
| **Heat flows** | The heat flows of the node by kind (pick a node first), over the table **Orbit-average heat flows** of each node (positive into the node). A kind that is zero for each node of the case is hidden. The context menu of the table header shows it again |
| **Summary** | **Worst case per node** first: the coldest and the hottest temperature of each node over every case, with the case that gives each, the margins to the operating range and the **Status** ([Margins for a review](#margins-for-a-review)). Then **Summary per case**: the minimum, maximum and mean of each node in each case, its operating range, its margins to that range, and its **Status**: **Within limits**, **Below operating**, **Above operating**, **Below survival**, **Above survival** or **No limits**, each with an icon. The pointer on a status gives the operating and survival ranges |
| **Heaters and radiators** | The duty, energy, orbit-average and sized power of the heaters, and the heat that the radiators reject |
| **3D model** | The parts in the colour of their temperatures ([Colour the 3D model by temperature](#colour-the-3d-model-by-temperature)) |
| **Studies** | Sweeps, goal seek, correlation, sensitivity and Monte Carlo ([Study the case](#study-the-case-sweeps-goal-seek-correlation-sensitivity-monte-carlo)) |
| **Notes** | The table **Solution per case**: how each case started, the orbits that it needed to repeat itself, the residual and throughput of the energy balance, and how much half the time step changes the temperatures. Also the beta angle over the run, and the notes: the source of the environment of each case, and the values that a case overrides. A note for several cases shows once, with their names |

**Sized power** is the smallest constant heater power that holds the
node at its "on" temperature over the orbit. Use it in the power budget.

### Follow a solve

While it solves, the page shows the Solve monitor:

| Part | What it shows |
|---|---|
| The top row | The case and what it is doing now ("Case 2 of 4, hot: periodic start, orbit 5"), a bar, the time elapsed and, once a case is solved, about how long is left. **Cancel** stops the solve at its next step and keeps the cases already solved |
| **Cases** | Each case: **Queued**, **Running**, **Solved**, **Failed** or **Cancelled**, the orbits its periodic start took, what was left to go on the last orbit [K], the heater-sizing steps and its time |
| **Orbit-periodic start** | What is left to go after each orbit, a line per case on a log scale, and the tolerance as a dashed line. A line that stays flat above the tolerance is a start that does not converge |
| **Log** | Each step with its time: the geometry, each case's network, each orbit, each heater-sizing step, the time-step check. **Copy log** copies it, **Export log...** writes it as a text file |

Each case shows in the tabs as soon as it is solved: click **Show
results** to read it while the others solve. A case that cannot be
solved is marked **Failed**, with the reason; the other cases are still
solved. The status bar shows the solve too, so you can work in another
area meanwhile. A message tells you when it is done.

After the solve, **Solve log** beside the status line shows the monitor
again, until the next solve.

A node outside its range shows on the **Timeline** as a `thermal limit`
event (the check box **Thermal limits**).

To show the **Thermal** page in a window of its own, press
`Ctrl+Shift+D`. Or click **Open in own window**, the last button of the
top row. To bring it back, press `Ctrl+Shift+D` there, click
**Bring back** or close the window
([Open a view in its own window](../../USER_MANUAL.md#open-a-view-in-its-own-window)).

The app keeps the last eight solves of the session, one per run and
spacecraft. A new run does not lose the solve of the run before it.
Click **Kept solves** on the strip and pick one to show it again, with
its run. The kept solves go when you open another scenario.

A solve on a saved run is also stored in the run's folder, in
`thermal/`. In a later session, **Kept solves** lists it as stored with
the run. Pick it to show it again, built from the stored temperatures
without a new solve. The status line says "Stored with the run" and
when it was solved. It also says "Out of date" when another version of
the app solved it, or another scenario than the run's. Press **Solve**
for current temperatures.

### Margins for a review

A computed temperature has an uncertainty. ECSS-E-ST-31C asks for an
uncertainty margin on the computed range before you compare it with the
limits (about 10 K before a thermal balance test). Set the margins on
the tab **Solver** of the thermal model, under **Margins**:

| Field | What it does |
|---|---|
| **Uncertainty [K]** | Added to the hottest and taken from the coldest temperature. The result is the **predicted** range. The margins and the **Status** use it. 0 (the default) uses the computed temperatures |
| **Acceptance [K]** | Widens the operating range on each side to the acceptance range, the test temperatures of an acceptance test. Blank: not shown |
| **Qualification [K]** | Widens the acceptance range on each side to the qualification range. It needs **Acceptance [K]**. Blank: not shown |

With margins, **Worst case per node** also shows the **Predicted [°C]**
range and the test ranges. A node that keeps its limits as computed, but
not with the uncertainty margin, gets a finding in the **Problems**
panel. The temperatures do not change. The JSON page has the same
values as `thermal.margins`:

```json
"margins": {"uncertainty_k": 10.0, "acceptance_k": 5.0, "qualification_k": 5.0}
```

A thermal model with margins saves as version 2 of the section. Versions
of SpaceMissionStudio before 2.29.0 do not open it. A model without
margins stays version 1.

### When the checks find a problem

| Finding | What to do |
|---|---|
| Halving the time step changes the temperatures by more than 0.5 K | Set a shorter **Time step [s]** on the tab **Solver**. Template 33 uses 5 s: a light panel at eclipse exit needs it |
| The orbit-periodic start did not converge | Increase **Max orbits**. If a heater cycles over many orbits on a large structure, the spacecraft has no orbit-periodic state. Put the unit on isolators, as the battery of template 33 is, or solve from fixed temperatures (**Start** `fixed`) |

### Shading

By default the model does not shade one part with another. A face that a
deployed array or an antenna can shade gets its full sunlight, so it is
warmer than it is in reality. The warning of the analysis names those
faces and the parts. To account for it, turn on ray-traced shading
([Ray-traced radiation](#ray-traced-radiation)). You can also override
the absorptance of a face in a case.

### Ray-traced radiation

The options on the tab **Solver**, under **Ray-traced radiation**, trace
rays on the 3D model. All are off by default, because they change the
results and the solve takes longer.

| Option | What it does |
|---|---|
| **Shading** | Each face gets only the sunlight that no other part blocks. Rays leave **Shading rays** points on the face toward the Sun, for each Sun direction of the pass (directions within 1° share one cast). The shading warning goes away |
| **Exchange** | Finds the view factors between the outer faces, with **View-factor rays** rays from each face, and solves the grey exchange between them. A face radiates to space only through what it sees of space. Nodes whose faces see one another get a radiative link `view a-b` |
| **Planet shading** | Each face gets only the albedo and planetary infrared from the part of the planet that no other part hides. Rays leave the face toward points spread over the planet's disc, for each nadir direction of the pass (directions within 2° share one cast) |
| **Arrays** | Puts the flexible solar arrays without a drive in the traced scene, as thin panels at their initial deflection. With **Shading**, **Planet shading** or **Exchange** they shade, are shaded and exchange heat. A Sun-tracking array stays out unless **Driven arrays** is on |
| **Driven arrays** | With **Arrays**, puts the Sun-tracking arrays in the traced scene too, at the drive angle and hinge angle the run recorded at each time. Times whose angles are within 1° (2° for the planet) share one scene. The exchange takes the view factors of poses 30° apart, averaged by the time spent at each |
| **Inner ε** | The emissivity of the inner walls of the parts that hold others. Each part inside a bus exchanges heat with its wall, and through the wall with the other parts inside. Nodes get a radiative link `inner a-b`. Empty: none |

On the tab **Notes**, each case says which faces lose sunlight (and how
much at most), and how many links the exchange added. The record
`thermal.json` gives, per case, the shaded faces and each node's share
of its emission that reaches space.

- Only the outer faces of the 3D model are traced. What lies inside the
  bus has typed radiative links, or **Inner ε**. A case note names the
  nodes that have both a typed link and a traced or inner one. Check
  that the typed link does not count the radiation twice.
- **Inner ε** takes the parts inside as convex, seeing only the wall.
  The wall has the holder's area. A part inside takes its 3D-model
  material's emissivity, else the wall's, and a case note says so.
- Without **Arrays**, flexible solar arrays are not traced. They do not
  shade, are not shaded and radiate to space as before.
- A traced array's panel takes the place of the 3D parts drawn for it.
  These are the parts that a joint naming the array carries, and the
  parts that count toward no mass and overlap the panel.
- A driven array's own faces always follow the drive for their sunlight
  and infrared, with or without **Driven arrays**. The option adds what
  the turning array does to the other parts and what they do to it.
- With **Driven arrays**, the radiative links of the exchange are the
  mean over the pass. They do not change from one time to the next.
- The view factors use a fixed random seed, so a model solves the same
  each time. More rays give less noise and a slower solve: template 33
  takes about 2 s more with the defaults.

On the JSON page:

```json
"radiation": {"shading": true, "exchange": true}
```

A thermal model with radiation turned on saves as version 4 of the
section. Versions of SpaceMissionStudio before 2.29.0 do not open it.
**Planet shading**, **Arrays** and **Inner ε** make it version 11, and
only when they are on. **Driven arrays** makes it version 12.

## Colour the 3D model by temperature

1. Open the tab **3D model** of the **Thermal** page.
   Each element of a meshed node takes the colour of its own
   temperature; each face of a lumped node, its node's.
   The legend gives the bands in °C.
   The caption names the case and the time.
2. Choose **Colour by**: **Hottest over the run**,
   **Coldest over the run**, **Mean over the run**, or **At a time**.
3. Move the time bar, or click **Play** (or press Space) to step through
   the case. The colours then show **At a time**. The time bar moves the
   time cursor of the plots, the **Timeline** and **Results › 3D View**,
   and follows it.
4. Set the contour:

   | Control | What it does |
   |---|---|
   | **Bands** | How many equal bands the legend has (6 to 20) |
   | **Auto range** | On: the bands span the case's coldest to hottest element over the whole run, so a colour means the same temperature at every time and on **Results › 3D View**. Off: type the lowest and the highest limit; colder elements get a `<` band and hotter ones a `>` band |
   | **Palette** | **Plasma** (reads in grey and for colour-blind eyes) or **Rainbow** |
   | **Element edges** | Draw each element's outline |
   | **Hottest and coldest** | Label the hottest and the coldest element now (with **At a time**), or the highest and lowest value of the quantity shown |

5. Click **Export picture…** to save the view as a PNG, with its
   provenance file.

![Run › Thermal › 3D model for template 33: the meshed bus and arrays coloured by their hottest temperature over the run, in 12 Plasma bands with the legend in °C on the left](../images/thermal_map.png)

Faces in no node are grey. A blanket, a panel's solar cells and the
tape of a radiator are not drawn, so you see the face under them. Hold the pointer over an element to read its
node, part, face and temperature. The hover text also gives its range
over the run and its margin to the operating limits of its node.

### Read the temperatures at a time

The readouts beside the view give the numbers at the time of the time
bar. **Readouts** shows or hides them.

| Part | What it shows |
|---|---|
| **At this time** | The time since the start of the run, **sunlit** or **eclipse**, the power of the heaters that are on [W], and the hottest and the coldest element with where they are |
| **Nodes** | Each node: its temperature now, its coldest and hottest over the run [°C], its margin to the nearer limit now [K] (negative: outside), its status in words with an icon (**within**, **below operating**, **above survival**, ...), its heaters **on** or **off**. A pin marks a node whose label is pinned |

To pin a node's label in the view, click one of its elements. You can
also double-click the node in the table, or select it and click
**Pin label**. The label gives the node's name, its temperature now,
its status and its heaters, and follows the time. Do the same again to
unpin it.

## See the temperatures as the run plays back

**Results › 3D View** can colour the spacecraft by the temperatures of
a case while it plays the run back.

1. Solve the run on **Run › Thermal**.
2. On **Results › 3D View**, open the colours list (beside the speed).
3. Choose **Temperature:** and the case.
   You can also click **Show on 3D View** on the tab **3D model** of the
   **Thermal** page. It opens the 3D View with the case shown there.
   From **Whole orbit**, where the spacecraft is a dot, the view changes
   to **Follow** the spacecraft at its true size.
4. Play the run, drag the slider, or click a plot or the **Timeline**.
   A meshed node shows each of its elements in its own colour; a lumped
   node colours its parts. Grey is a part in no node.
   The tab **3D model** sets the bands, the palette and the range.
   Thus a colour means the same temperature in both views.
5. Read the colour bar at the top right: the case and its range.
   Under it, the readouts give the numbers at the time shown
   ([Read the temperatures at a time](#read-the-temperatures-at-a-time)).
   **Readouts** on the colour bar shows or hides them.
6. To show the own colours of the model again, choose **Model colours**.

The list offers the cases only when the thermal result belongs to the
run that the 3D View shows. A run shown while it runs has no
temperatures: the thermal analysis runs after the run.

## Study the case: sweeps, goal seek, correlation, sensitivity, Monte Carlo

On the tab **Studies**, each study solves the case shown again, on the
same run. Basilisk does not run again, so a study takes seconds.

### Sweep

1. Choose the **Parameter** in the list.
   Each entry has its record and field, with its unit, for example
   "Face radiator: absorptance". The pointer on it gives its path in the
   thermal model (`faces[radiator].absorptance`).
2. For a parameter that is not in the list (`environment.albedo`),
   choose **Other parameter, by its path**. Type the path, as in the
   overrides of a case.
3. Type the **Values**, for example `0.1, 0.2, 0.3`.
4. Click **Sweep**.
   The table gives the minimum and the maximum of each node at each
   value.

The last study stays on the tab after the next **Solve**. Its line says
that it was made on an earlier solve; run it again to update it.
**Export table as CSV...**, beside the study buttons, writes it (with
its provenance; it is off until you run a study). **Save... ›
Everything to a folder...** puts it in `thermal.json` and in a CSV file.

### Goal seek

**Goal** finds the value of a parameter at which a node reaches a
temperature. For example: the radiator emissivity that holds the
battery at 30 degC at most in the hot case.

1. Choose the **Parameter** in the list, as for a sweep.
2. Choose the node, and its highest, lowest or mean temperature.
3. Type the target in degC.
4. Type the lowest and the highest value of the parameter to try.
   The target must lie between the temperatures at these two values.
   If not, the study stops and says so, with both temperatures.
5. Click **Seek**.
   The line above the table gives the value found and the temperature
   that it gives. The table gives each solve: the value tried and the
   temperature that it gave.

The search stops within 0.1 K of the target or after 16 solves.

### Compare with measured temperatures and fit

**Measured temperatures...** reads a CSV file from a thermal vacuum test
or from flight telemetry. The first column is `time_s` (seconds from the
start of the case's pass) or `time_utc`. Each other column is a node or
a thermal sensor, in degC, or in K with `[K]` after its name. A blank
cell is a missing sample.

```
time_s,battery,radiator [K]
0,18.2,251.3
600,18.9,
1200,19.4,249.8
```

1. Click **Compare**.
   The table gives the differences of each column in K, predicted less
   measured: mean, standard deviation, largest and RMS. The line above gives
   the RMS of all samples, and the columns and samples left out.
2. To fit, choose the **Parameter** above, as for a sweep.
3. Type the lowest and the highest value the fit may give it.
4. Click **Fit**.
   The table gives each solve with its RMS. The line gives the value
   proposed, and the RMS before and after. The thermal model does not
   change: type the value in the model if you accept it.

The fit stops after at most 40 solves. On the command line,
`--fit` can be given several times to fit several parameters at once.

### Sensitivity

1. Click **Sensitivity**.
   Each parameter moves 10 % up and down, one at a time. The parameters
   are the optics, conductances, heat pipes, dissipations and heater
   powers, the sunlight and the infrared.
2. Read the table.
   It ranks the parameters by the largest change that they cause. The
   parameters without a number (a dissipation that follows the power
   budget) show as left out.

### Monte Carlo

**Monte Carlo...** is off while the thermal model has no Monte Carlo
section. Its tooltip tells so.

1. Open the tab **Cases** of the thermal model.
2. Under **Monte Carlo**, set the runs, the seed, the case and the
   dispersions.
   A dispersion has a path and a sigma. It is normal or uniform, and
   absolute or relative to the value.
3. If you want a bound, set the **Confidence [-]** (between 0 and 1; no
   default).
4. Click **Monte Carlo...** and choose a folder.
   You should see the batch in the Monte Carlo view, by node.

| Part of the view | What it shows |
|---|---|
| Plots | The hottest and the coldest that a run reached, and the curve of each run with the mean and its band. The band is the mean plus and minus 3 standard deviations of the runs, which is not a probability bound. The **envelope** gives the percentiles of the runs at each time (P1, P5, P50, P95 and P99 by default) |
| **Statistics**, **Sensitivity** | The lowest and the highest temperature of each node over the runs, and which drawn value goes with them |
| **Runs** | The drawn values of each run. A run whose draw the model refused shows as "failed" |
| **Node limits** | For each node with an operating or survival range: the runs evaluated (N), the runs that leave it at a step (k), the rate k/N and, with a confidence, the exact upper bound on the rate. A failed run counts as outside each range |

The same seed gives the same runs.

The Monte Carlo of template 34 varies the absorptance of the radiator,
the heat pipe and the isolators of the battery. In 4 of its 20 runs, the
battery goes past its 30 degC limit. The tab **Node limits** shows them
as 4 of 20 outside the operating range of the battery.

On the command line:

```
spacemissionstudio thermal scenario.json --case hot --sweep "faces[radiator].absorptance=0.1,0.2,0.3"
spacemissionstudio thermal scenario.json --sensitivity --relative 0.2
spacemissionstudio thermal scenario.json --monte-carlo mc_folder/
spacemissionstudio thermal scenario.json --case hot --seek "faces[radiator].emissivity=0.2,0.9" --goal "battery:max=30"
spacemissionstudio thermal scenario.json --case hot --measured tvac.csv --fit "faces[radiator].emissivity=0.3,0.95"
```

With `--monte-carlo`, the command also prints the node limits table.

From Python: `api.thermal_sweep`, `api.thermal_sensitivity` and
`api.thermal_monte_carlo` ([The Python API](../api.md)).

## Save and export

Click **Save...** in the top row. Its menu has each export of the page:

| Item | What it writes |
|---|---|
| **Everything to a folder...** | `thermal.json` (the record: the inputs, the results of each case, the findings, the provenance), the tables and each series as CSV, and the plots as SVG and PNG. Each file has a `.provenance.json` beside it. **Exports › All exports** lists it |
| **Temperature plot as SVG...**, **Temperature plot as PNG...** | The temperature plot of the case and node shown, at 900 x 420 on white |
| **Thermal network for other tools...** | The network of the case shown, as another thermal tool reads it: `_nodes.csv` (capacitance, internal heat, radiation to space as ε·A, initial temperature, ranges), `_conductors.csv` (`GL` in W/K, `GR` as ε·A·F in m², a `GR` to `SPACE` per node), `_loads.csv` (the absorbed and internal heat over time), an ESATAN-style deck (`.d`) and a SINDA-style deck (`.sinda`). The decks are a starting point: check them in that tool |

The tables include `thermal_worst_case.csv`, the worst case per node
with the margins.

On the command line:

```
spacemissionstudio thermal scenario.json --case cold --out thermal.json --tables thermal/
```

`--network DIR` writes the same network files for each case solved.

To bring nodes and conductors from another tool, click **Import nodes
and couplings...** beside **Generate from the 3D model** in the
editor. Choose a nodes file, a conductors file or both, in the columns
of the export.

A node needs `node` and `capacitance_j_k`. A conductor
needs `node_a`, `node_b` and `value`, with `type` `GL` or `GR`.

A node
with the name of a node in the model keeps its parts and takes the
file's capacitance and ranges. A new name adds a node. A conductor with
the name of one in the model replaces it. The faces give the radiation
to space, so a `GR` to `SPACE` is not imported.

From Python: `api.thermal(scenario, result)` returns the analysis, and
`api.thermal_model(scenario)` makes the section
([The Python API](../api.md)).

## Limits of the model

- A meshed node's elements are thin shells: no temperature difference
  through a wall's thickness. A lumped node has one temperature.
- Ray-traced exchange is for lumped models only.
- No shading between parts unless ray-traced shading is on; a
  Sun-tracking array is traced only with **Driven arrays**, and its
  exchange is averaged over the pass.
- Diffuse grey optics.
- No fluid loops, phase-change materials or coolers.
- The heater power does not come from the battery.
- The cells do not take electrical power out of the sunlight.
- Earth and Mars only.
- The optics of the library are beginning-of-life values, apart from
  three coatings measured after ultraviolet exposure. The library has no
  conductivities.

See [limitations](../reference/limitations.md#thermal-analysis).

---

**Next:** [3D model](3d-model.md) ·
[Analyses built on the 3D model](model-analyses.md) ·
[How-to guides](README.md)
