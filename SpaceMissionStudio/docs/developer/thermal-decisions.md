# Spacecraft thermal analysis: decision log

This log holds every non-trivial choice made while the thermal analysis
was built. Each choice has its alternatives and the reason, in place of a
question to the owner. Design:
[thermal-design.md](thermal-design.md); progress:
[thermal-progress.md](thermal-progress.md).

## T-01 Post-processing on a finished run (2026-11-16)

**Chosen:** the thermal solve runs after the run, on its recorded states:
Run › Thermal, `spacemissionstudio thermal`, `api.thermal`, one engine.
**Alternatives:** a Basilisk module in the loop (a C++ or Python
`SysModel`).

**Why:** temperatures do not feed back into orbit or
attitude, so nothing is lost; cases, sweeps and Monte Carlo then cost a
network solve, not a Basilisk run; it follows End of Life and the model
analyses. As the brief proposed.

## T-02 The thermal section references the 3D model; optics stored there, model materials as fallback (2026-11-16)

**Chosen:** a `thermal` section per spacecraft (`SpacecraftConfig.thermal`)
with its own `version` (1). Optical properties are stored in its `faces`
entries, keyed by (part, face) or by part. When an entry gives neither
values nor a coating, the face's or part's material in the model is used
(the existing `model.face_properties` and `ModelPartConfig.material`).
**Alternatives:** optics on the model's parts and faces (geometry would
carry thermal concepts, and a case override would edit the model); a
separate thermal geometry (refused by the brief).

**Why:** the owner's
preference; cases override faces without touching the model; reusing the
model's materials gives a model that names them optics for free.
`CURRENT_SCHEMA_VERSION` stays 4 (the section is optional and new); the
section's own version lets it change without moving the scenario's.

## T-03 Part and face identifiers: no change needed (2026-11-16)

**Found:** parts are identified by their unique name and faces by
(part, face name). The shape and its facet count fix the face names
(model analyses D-02). Renames go through `references.rename_part`.
Imported meshes' `plane k` faces change with the mesh.

**Chosen:** keep
the identifiers. The thermal model references a mesh part as a whole
(all its planes in one node, one set of optics). The model's face
properties already do this.

**Alternatives:** stable ids per face (uuids) with
a migration.

**Why:** primitive face names are already stable; a uuid
per mesh plane would not survive re-importing the mesh either.

## T-04 One node per part by default; thin panels one node (2026-11-16)

**Chosen:** "Generate from model" makes one node per part with mass;
parts in the surface model are external (their faces, less
`excluded_faces`), the others internal; a panel's two sides are two
faces of one node. Parts with no mass and no outer faces are left out.
The model's equipment point masses are not made nodes: they carry no
geometry, and their mass is usually inside a part's already; the user
adds a node for one when it matters. The user merges, splits (moving
faces to another node) and renames.

**Why:** the brief.

## T-05 Default specific heat (2026-11-16)

**Chosen:** a node's specific heat is its own. Else it is the value of
its parts' material (the library's DAS 3.0 value). Else it is aluminium
6061-T6's from the library. The node's description reports the default.

**Why:** sourced,
and the structure of this size class is mostly aluminium.

## T-06 Fluxes per facet, incident, with a place for shading (2026-11-16)

**Chosen:** incident solar, albedo and IR flux per facet and time, before
absorption; a shading factor per facet and time multiplies the solar (and
albedo) term there.

**Why:** curved parts and meshes get their true
distribution; a coating change does not recompute fluxes; self-shadowing
can be added without rework.

## T-07 BDF2 with Newton (2026-11-16)

**Chosen:** second-order backward differentiation (variable step; the
first step backward Euler, and continued across orbits of the periodic
start), Newton on the full network, dense Jacobian; step independent of
the recording; a step check comparing the step with half the step.
**Alternatives:** backward Euler (tried first: first order, 0.28 K off
on a 20 s step in the step-check test against 0.12 K now);
Crank-Nicolson (second order, but not L-stable: rings on stiff heat
pipes and heater switching); explicit RK (step limited by the smallest
capacitance); scipy's BDF (new dependency).

**Why:** A-stable for any
step, second order, numpy only; the step check shows when the step is
too long. The energy balance is the heat stored against the
trapezoidal integral of the net heat in. Its residual is the
integration's, reported with every solve. In the test it is 2.9e-4 of
the throughput on a 30 s step, and smaller with a smaller step.

## T-08 Heat pipes switch on the start-of-step state (2026-11-16)

**Chosen:** a heat pipe conducts `G_on` while its hotter end is within
its operating range, else `G_off`. The temperatures at the start of each
step set the state.

**Why:** keeps Newton smooth; the error is one
step at a switch, which the step check measures. Documented as an
approximation of a heat pipe's transport limit and freeze/dry-out.

## T-09 MLI as an effective emittance through a massless outer layer (2026-11-16)

**Chosen:** a face with MLI keeps its outer layer's optics (alpha_o,
eps_o) and the effective emittance e*; eliminating the massless layer
scales the face's optics by `e*/(eps_o + e*)`.

**Alternatives:** an
extra node per blanket (a capacitance the user does not know); e* in
place of the emissivity alone (ignores the sunlight the blanket absorbs).
**Why:** exact for a massless blanket, no extra node, and it keeps the
sunlit blanket's heating.

## T-10 Radiative links are user-given effective areas (2026-11-16)

**Chosen:** `sigma * eA * (T_i^4 - T_j^4)` with `eA` given by the user.
**Why:** view factors between parts are out of scope (no ray tracing).

## T-11 Dissipation from the power budget names a load (2026-11-16)

**Found:** the power budget has a constant bus load, the comms load, the
transmitter's power and each instrument's power; no per-unit modes or
series.

**Chosen:** a dissipation is a constant power or names one of
those loads (`bus`, `comms`, `transmitter`, `instrument:<name>`), whose
configured power is used.

**Why:** that is what the power budget knows.

## T-12 Heaters on start-of-step state; sizing by bisection (2026-11-16)

**Chosen:** thermostats with hysteresis (on below `on_c`, off above
`off_c`), state from the start of the step. Sizing: the least constant
power that keeps the node at or above `on_c` over the periodic orbit of
the case. Bisection (to 0.1 W) on periodic solves finds it.

**Why:**
direct, and it matches what a designer carries into the power budget.

## T-13 One override mechanism: paths into the thermal section (2026-11-16)

**Chosen:** overrides are `{path: value}` with paths in
`scenario.resolve_value_path`'s form, rooted at the spacecraft's thermal
section (`nodes[battery].capacitance_j_k`, `faces[bus:+x].absorptance`,
`environment.solar_flux_w_m2`). Cases, sweeps, sensitivity and Monte
Carlo all use it.

**Why:** reuses the existing path syntax; one place to
validate.

## T-16 What the run records for a thermal spacecraft (2026-11-16)

**Chosen:** a spacecraft with a `thermal` section makes the run record
the central body's and the Sun's positions and the central body's
orientation (`J20002Pfix`). The model analyses do the same for theirs.
The thermal solve refuses a run without attitude (`attitude_sigma_BN`).
Its message says to set an FSW mode or full attitude.

**Why:** the fluxes
need them; recording nothing more for other scenarios keeps every
existing template's output unchanged.

## T-17 Central bodies: Earth and Mars (2026-11-16)

**Chosen:** Earth (CERES albedo map, NASA guideline albedo and OLR) and
Mars (TES map; OLR from radiative balance); any other central body is
refused by validation.

**Alternatives:** direct sunlight only for other
bodies.

**Why:** a result without albedo and IR would look complete and
not be; refusing is clearer.

## T-18 SATMO could not be reached (2026-11-16)

arxiv.org is outside the development environment's network (the proxy
refuses it; a fetch through another path failed to resolve the host).
**Chosen:** rely on the analytical checks and on Basilisk's SensorThermal
and albedo modules as references; the record says so.

**Why:** the
brief's fallback.

## T-19 The TU Delft tool has no licence (2026-11-16)

The repository (github.com/FrankMeijering/ThermalAnalysis) has no LICENSE
file and no licence in its metadata, so its code is all rights reserved.
**Chosen:** nothing read from or copied out of its code; only published
equations (Gilmore, the NASA guideline) are used. Its thesis's finding
that solar absorptivity is the most sensitive parameter is used only as
a sanity check of the sensitivity ranking. (The brief asks for ISC
compatibility; SpaceMissionStudio is EUPL-1.2 since 2.7.0. Nothing is
copied, so neither applies.)

## T-23 The bus presets have no 3D model (2026-11-16)

**Chosen:** the generator of the new template builds a 3D model of the
150 kg bus. The model has a bus box, two deployed arrays, a radiator
panel, an internal battery and avionics. The presets are unchanged.

**Why:** changing
the presets would change templates 23 and 26 and their golden files.

## T-24 Library additions only with a source (2026-11-16)

**Chosen:** new library fields (conductivity, end-of-life optics,
honeycomb) are filled only where a source is in hand; others stay empty
and the analysis says so.

**Why:** the library's rule and the brief's.

## T-25 Contacts from the meshes; internal parts mounted over their largest face (2026-11-16)

**Chosen:** two parts touch where their outer triangles face each other
(normals within about 1.8 deg of opposite) within 2 mm of one plane; the
touching area is the exact overlap of those triangles (polygon clipping),
and it is taken off both faces' radiating area. A part out of the surface
model sits in the smallest surface part around its centre and is mounted
over its largest flat face.

**Alternatives:** contacts from bounding
boxes (wrong for cylinders and rotated parts); asking the user for every
mounting area.

**Why:** exact for the model as drawn; an internal unit is
usually bolted on its base, and the user can change the area.

## T-26 Default contact coefficient: a measured bare bolted joint (2026-11-16)

**Chosen:** 136 W/(m^2*K), from a NASA GSFC measurement. The
measurement is 5.63 W/C for an 8 in x 8 in electronics-box baseplate.
It was bolted dry (8 #8 bolts, 40 in-lb) to a cold plate in vacuum. Source: Steinfeld and Martins;
"Interface Conductance Under a Real Electronics Box"; TFAWS 2019, NTRS
20190030287. With 0.020 in of NuSil 2946 filler, the same test gave
108.97 W/C (about 2640 W/(m^2*K)). It is offered as the filled-joint
value.
**Alternatives:** an unsourced handbook range.

**Why:** a measured value
for the kind of joint this size class has, cited; it is deliberately the
conservative (dry) case.

## T-27 Hot and cold presets: the guideline's combined pairs at 90 minutes, orbit-averaged (2026-11-16)

**Chosen:** hot and cold take NASA/TM-2001-211221's "combined" albedo and
OLR pair (the extreme of their sum) for 90-minute averaging. They use
the orbit's inclination band, with the solar constant 1414 or 1322 W/m^2.
Nominal takes 1367 W/m^2, the CERES map and the band's mean OLR. The
guideline's albedo is at a solar zenith angle of 0; Table 4.2.1-1's
orbit-average correction for the run's mean |beta| is added. Albedo in
the hot and cold cases is a constant coefficient (Basilisk's average
model) at that value.

**Alternatives:** the "maximum albedo" or "maximum
OLR" columns (extreme for one kind of surface, not for a whole
spacecraft); shorter averaging (the time constant of a solar cell, not of
a 100 kg spacecraft's units).

**Why:** 90 minutes is the order of the
thermal time constants of this size class's units and of an orbit; the
combined pair is the guideline's choice when both albedo and OLR heat
the hardware. The user overrides any value per case.

## T-28 Mars presets keep the planet's own environment (2026-11-16)

**Chosen:** for Mars, the hot and cold presets do not change the
environment (TES map, infrared from radiative balance); their notes say
so.

**Why:** no sourced engineering extremes for Mars are in hand; the
Sun distance of the run already gives Mars's large seasonal variation.

## T-29 The solver steps on eclipse transitions (2026-11-16)

**Found:** on template 32 the step check showed 1.7 K. Sunlight jumps at
eclipse entry and exit between two recorded samples, inside a solver
step. Any integrator loses its order there.

**Chosen:** the recorded
times on either side of a jump in the absorbed loads are added to the
solver's grid (`Loads.breaks_s`). Thus the loads are linear within
every step. The step check fell to 0.19 K.

**Alternatives:** a smaller default
step (three times the cost everywhere for an error at two instants per
orbit).

## T-30 Heater sizing by warm-started regula falsi (2026-11-16)

**Chosen:** the coldest temperature less the setpoint grows smoothly
with the power. Thus the Illinois variant of regula falsi finds the root
after bracketing. Each trial's orbit-periodic start is warm-started from
the previous trial's orbit. It stops within 0.1 W or 1 mK above the
setpoint.

**Why:** bisection with a cold start took 9.2 s per heater and
case on template 32; this takes 2.7 s with the same result (846.4 W).

## T-31 Plots as SVG written by the app (2026-11-16)

**Chosen:** `thermal/plots.py` writes the temperature and heat-flow plots
as plain SVG text. Run › Thermal shows that SVG (`QSvgWidget`).
Save SVG writes it, and Save PNG renders it with Qt's SVG renderer. Thus
the screen and both exports are the same picture.
`spacemissionstudio thermal --tables` writes the SVGs too. Lines keep each stride's minimum and
maximum when a series has more than 1,500 samples, so no peak is lost.

**Why:** the Results plots are Plotly in a web view. Their PNG and SVG
export needs the page loaded and an asynchronous render. A command line
run and a test cannot rely on that. matplotlib is not a dependency.
**Alternatives:** Plotly figures in a web view (no export without the
page); matplotlib (a new dependency for two plots).
**Amended by T-40 (2026-11-17):** the screen and the files show the same
content, but the screen copy has the view's size and the theme's look.

## T-32 The thermal editor as tables (2026-11-16)

**Chosen:** the spacecraft editor's 3D model tab gets a checkable Thermal
model group. It has one table for each kind of record (nodes, faces,
conductors, heat pipes, radiative links, dissipation, heaters, cases).
It has one-row tables for the environment and the solver. All come from
one `RecordTable` that reads each column by its kind (number, optional
number, names, range, JSON).

Floats are written as their shortest exact text, so an
unchanged table gives back the section exactly. Generate from the 3D
model replaces the nodes, faces and conductors and keeps the rest; the
Conductance button computes the selected conductor (replaced on
2026-12-15 by the G used column and a form per conductor kind:
`docs/DECISIONS.md` TE-1 to TE-9). **Run › Thermal**
is a tab of the Run area, beside End of Life, Budget and Design Checks.
(Budget later moved to the Budgets area as **Budgets › Propellant**.) A
background thread solves it on demand, as for End of Life.

**Why:** the section
has eleven kinds of records with up to twelve fields; a form per record
would be large for little gain, and the JSON view edits the same
section.

**Alternatives:** a form per record (more code, slower to fill
for 20 nodes); JSON only (no help for the conductor calculator and
generation).

## T-33 Basilisk's sensorThermal: a regression, not the model (2026-11-16)

**Found:** Basilisk 2.12.0's `sensorThermal`
(`src/simulation/thermal/sensorThermal/sensorThermal.cpp`) models one
plate with explicit Euler. It uses a fixed solar constant of 1366 W/m^2
at any Sun distance, and `boltzmannConst = 5.76051e-8`. That is 1.6 %
above the Stefan-Boltzmann constant (5.670374419e-8 W/(m^2 K^4), CODATA
2018).

**Chosen:** the thermal model keeps its own network and the correct
constant. A regression (`tests/test_thermal_vv.py`) drives
`sensorThermal` through its public API, and gives its own constants to
this tool's solver. Thus only the integration differs (0.072 K at 1 s,
0.018 K at 0.25 s). Nothing in Basilisk is changed or wrapped.

Draft upstream issue (not filed):

> **sensorThermal: radiation constant is 5.76051e-8 instead of
> 5.670374e-8 W/(m^2 K^4)**
>
> `SensorThermal::SensorThermal()` sets `boltzmannConst = 5.76051e-8`
> (sensorThermal.cpp, line 24). The Stefan-Boltzmann constant is
> 5.670374419e-8 W/(m^2 K^4) (CODATA 2018). The emitted power is 1.6 %
> too high, and an equilibrium temperature is about 0.4 % (1 to 1.5 K)
> too low. Suggested fix: use the exact value, ideally from
> `astroConstants.h`. Also worth a note in the module documentation: the
> solar constant `S = 1366` W/m^2 is not scaled with the Sun distance, so
> the module assumes 1 AU.

## T-34 The orbit-periodic start: slow modes and thermostats (2026-11-16)

**Found:** template 33 is a 120 kg bus under MLI, with a time constant
of about 1.5 days. Repeated orbits from the steady state of the mean
loads did not converge in 50 orbits. The change for each orbit shrank by
only about 4 % an orbit. A change below the tolerance still left about
25 times as much to go.

With the battery bolted to that bus, its heater drove a cycle of many
orbits (heat the bus, switch off, cool for hours). There is no
orbit-periodic solution then. Anderson acceleration of the orbit map made
it worse (the thermostats make the map discontinuous).

**Chosen:**

1. Convergence is judged on the nodes that no thermostat holds: their
   start state and their orbit-mean temperature. A thermostat node
   cycles at its own pace, bounded by its setpoints, and is left out.
   All nodes are judged when every node has a heater.
2. The residual is what is left to go, not the last change. It is the
   change divided by `1 - rho`. Here rho is how much the orbit means'
   change shrinks for each orbit (from three orbits). At least three
   orbits are solved.
3. A slow mode is extrapolated when rho is steady over four orbits (two
   estimates within 5 %, 0.5 < rho < 0.999). The judged nodes then move
   on by the remaining geometric sum of the orbit-mean drift (at most
   50 K). The step is halved each time the drift turns back after a
   jump. Plain orbits with the BDF2 history then finish. Thus the
   converged orbit is the integration's own.

**Design note for users:** a battery with heaters on a large structure
should sit on isolators, as it usually does; template 33 shows it.

**Alternatives:**
Newton shooting with a finite-difference Jacobian (one orbit per node
per iteration, and unreliable across thermostat switching); a longer run
(days of orbits for every case and every heater-sizing trial).

## T-35 Temperature-dependent specific heat: BDF2 on the enthalpy (2026-11-16)

**Chosen:** a node may give `specific_heat_table` ([[degC, J/(kg K)],
...], linear between rows, held beyond its ends) with a mass instead of
a constant. The solver then writes BDF2 on the node's enthalpy,
`H(T) = m integral cp dT` (exact for the piecewise-linear table). Newton's
Jacobian has `dH/dT = C(T)`. Thus the heat stored is conserved and
nothing is lagged. The energy balance compares enthalpy changes.

A node
without a table keeps `C T`, so a model without tables solves exactly as
before. Conductivity tables (on `material` conductors) are evaluated at
the mean of the two nodes at the start of each step, as before.

**Why:**
lagging `C` would leave a first-order error in the stored heat that the
energy balance would show; the enthalpy form costs one table integral per
node and Newton iteration.

## T-36 Sweeps, sensitivity and the thermal Monte Carlo on one run (2026-11-16)

**Chosen:** all three solve a case of the prepared analysis (the run's
fluxes on every face, computed once) with extra overrides by path. This
is the same mechanism as a case's (T-13). Nothing is run again in
Basilisk (`thermal/sweeps.py`).

- A **sweep** solves the case at each value of one parameter.
- The **sensitivity** is one at a time: each parameter up and down by a
  fraction of its value (10 % by default; optics kept within [0, 1]).
  It gives the change of every node's minimum, maximum and mean between
  the two (a central difference), ranked by the largest. By default it
  varies every face entry's optics (a coating's library value when no
  number is given). It also varies conductances, heat pipes, constant
  dissipation, heater power, and the sunlight and infrared. A parameter with no number
  is listed as left out.
- The **thermal Monte Carlo** draws the `thermal.monte_carlo` section's
  dispersions (normal or uniform, absolute or relative to the value). It
  uses one seeded generator in a fixed order, so the same seed gives the
  same draws. A draw outside a parameter's range is clipped (optics to
  [0, 1], the rest to 0 and up). A draw that the model refuses counts as
  a failed run.

  The batch is saved in the Monte Carlo summary format
  (`engine.monte_carlo_results`, pickle-free) with `kind: thermal`: each
  node's temperature per run, the drawn values and the case. The Monte
  Carlo view then shows nodes instead of spacecraft. It shows the coldest
  and hottest that any run reached, and the 1-sigma of the runs' minima
  and maxima. It also shows the curves of each run with the mean and its
  3-sigma band, and the run table.

  **Why:** the brief asks for it in the existing view; the view's loader,
  table and plots needed only a second kind, and an orbit batch reads and
  shows exactly as before. **Alternatives:** dispersing thermal parameters
  in the scenario's Basilisk Monte Carlo (a full run per draw, for
  parameters the run does not depend on).

## T-37 Flexible solar arrays as nodes that turn with the run (2026-11-16)

**Chosen:** each flexible solar array (`SpacecraftConfig.solar_arrays`,
Basilisk's `hingedRigidBodyStateEffector` in the run) is a part of the
thermal geometry of its own, `"solar array <name>"`. It is a flat panel
of `span_m x width_m` with a `cells` face (normal `normal_b`) and a
`back` face. Its mass is the array's (`thermal/geometry.py`).

The run records each array's hinge angle
(`<sc>.solar_array.<name>.deflection`). The faces' normals turn about
the hinge line by it, positive toward the cell side, as
`engine.solar_arrays` sets Basilisk's hinge frame. Their direct sunlight
and planetary infrared follow the turned normal at every recorded time.

Their albedo is taken at the initial normal, because Basilisk's albedo
module is run once for each distinct fixed normal. At the deflections
that a flexible array reaches (a few degrees), the albedo's change is
second order. A run without the record (an older run) keeps the initial
deflection, with a warning.

The generator gives each array a node, the cells triple-junction cells
and the back black paint (library values, T-24). It leaves out a model
part with `counts_toward_mass` off. The 3D model uses such a part to
draw an array whose mass is the array's; else the array counts twice.
It joins the array to nothing. A hinge's conductance depends on the
hinge and its harness, and no single sourced value fits. Thus the note
asks the user for it.

**Why:** the brief asks for articulating arrays as nodes; the run already
records the angle, so the thermal model needs no new run and no change to
Basilisk. **Limits:** the arrays are not in the ray-cast scene, so they
neither shade the bus nor are shaded (T-06 holds for them too); the
electrical power the cells take out of the absorbed sunlight is not
subtracted (as for every solar-cell face).

## T-38 The library's Phase 2 additions, and what stays unsourced (2026-11-16)

**Chosen:** 26 more coatings from the source that the library already
cites, Henninger, NASA RP-1121. We read it from NASA's technical reports
server, each coating with its table (`config/materials.py`,
`docs/models/materials.md`). The coatings:

- black anodise and black velvet paints;
- white paints A-276, Z-202 and zinc orthotitanate;
- sulphuric and chromic anodising;
- machined stainless steel, electroless nickel;
- vapour-deposited gold and silver;
- a silver-backed second-surface mirror;
- silvered and aluminised Teflon of 2 and 10 mil;
- aluminised Kapton of 2 and 5 mil, Kapton with a silicon-oxide
  overcoating;
- aluminised Mylar and two tapes.

The report measured some coatings again after ultraviolet exposure:
A-276 after 1036 equivalent Sun hours, Z-202 after 1000, the Kapton
overcoating after 2400. Each such aged value is its own entry
(`..._uv_<n>esh`), named for exactly what was measured.

**Not sourced, and left out:**

- end-of-life optics for a mission's duration. They depend on the
  orbit's atomic oxygen, radiation and contamination, and RP-1121's UV
  values are not that;
- thermal conductivities. NIST's cryogenic property fits were the
  intended source. This environment cannot reach that site, and no other
  reachable source gave them;
- honeycomb-panel properties.

A conductor takes its conductance, a conductivity or a conductivity
table in the thermal model. A case overrides a face's optics. A model
material carries its own values with its own source.
**Why:** the brief asks for a sourced library and for anything without a
source to be logged; a number without a source would break the rule the
library has held since its start (model-analyses D-12).

## T-39 The Phase 2 template (2026-11-16)

**Chosen:** template 34, template 33's microsatellite with these
changes:

- its two arrays as flexible wings (Basilisk's hinged panels, first mode
  0.8 Hz), each a thermal node (T-37);
- a 10 mil silvered-Teflon radiator from the new library entries (T-38);
- 0.2 W/K across each hinge, the template's own assumption, stated in
  its file;
- a thermal Monte Carlo of the hot case (20 runs, seed 34) over the
  radiator's absorptance, the heat pipe and the battery's isolators
  (T-36).

The thermal step is 5 s. At 10 s, the light wings at eclipse exit moved
the step check to 0.6 K. `tests/test_template_claims.py` measures its
claims.

**Not in it:** a specific-heat or conductivity table, because no source
that this project could read gives one for its materials (T-38). The
tables are verified on analytic cases instead
(`tests/test_thermal_tables.py`).

**What it shows:** the hinge angle that the run records moves by
0.012 deg at most in the Sun-safe turn. It is recorded every 0.5 s step:
a sample at 30 s would alias the 0.8 Hz mode, and the scenario explainer
flags it. Thus the turning faces change the fluxes by a negligible
amount. The machinery is exercised end to end. The Monte Carlo finds
the battery above its 30 degC limit in 4 of 20 runs.

## T-40 The screen plot at the view's size and in the theme (2026-11-17)

Amends T-31 ("the screen and both exports are the same picture").

**Problem:** the owner found the Run › Thermal plot "broken, cramped and
skewed". `QSvgWidget` paints an SVG into its whole rectangle and ignores
the aspect ratio. The 900 x 420 picture in a 1400 x 380 px view scaled x
by 1.56 and y by 0.90. Thus the title and the legend were 1.7 times too
wide. The picture also kept a white background and DejaVu Sans in the dark
theme.

**Chosen:** two copies of one plot.
- **The files** (Save SVG, Save PNG, Save, `spacemissionstudio thermal
  --tables`): `thermal/plots.py` with its defaults. They are byte for
  byte the 2.11.0 text (900 x 420, white, DejaVu Sans, the Okabe-Ito
  colours).
  `tests/test_thermal_plot_style.py` pins the SHA-256 of three pictures.
- **The screen:** the same function with the view's size and a `style`
  (`gui/theme/svg_plot_style.py`). The style has:
  - `bg.surface`, the text tokens, the `border.subtle` grid and the
    `border.strong` frame;
  - Inter 12 px and a 15 px semibold title, JetBrains Mono for the tick
    numbers;
  - the categorical palette in order;
  - the operating band in `status.normal` and the survival band in
    `status.caution`, each band named in the legend.

  A worker makes the SVG and paints it into a `QImage` at the screen's
  pixel ratio. It runs in these cases: the case or the node changes; the
  view's size holds still for 250 ms after a resize; a hidden tab is
  shown at a new size; the theme changes. One request runs at a time; the
  newest wins.
- **The view** (`gui/svg_plot.py: SvgPlotView`) draws the picture in a
  rectangle of the picture's own aspect ratio, centred. Until the new
  picture arrives after a resize, the old one is drawn smaller or larger,
  never skewed. A view smaller than 480 x 240 px gets a 480 x 240 picture,
  drawn smaller, so the text stays readable. A view needs 160 px of
  height at least, so the window still fits a short screen. Since 2.22.0
  the least picture is 480 x 160 px, the view's least height. So a view in
  a layout gets a picture of its own height (`docs/DECISIONS.md`, "Run ›
  Thermal on Windows CI").

The content is the same in both copies: the cases, nodes, lines (with the
same decimation), bands, axis titles with units and legend.

**Why:** the picture fills the view with no stretch and no letterbox, and
the text has the theme's sizes at every window size. The GUI thread only
draws an image (the CLAUDE.md "Never freeze" rule). The files stay
comparable with every earlier export.

**Alternatives:**

- Keep the one 900 x 420 SVG and draw it with
  `QSvgRenderer.setAspectRatioMode(KeepAspectRatio)` (PySide6 6.7 or
  later; `pyproject.toml` allows 6.6). No skew, but small text and wide
  empty bands on a wide window, and still white in the dark theme.
- Plotly in a web view: T-31's reasons stand.
- Make and paint on the GUI thread. We measured template 33's "cold safe
  mode" case (1,297 samples, six nodes). The SVG takes 8 ms to make and
  10 ms to paint at 1188 x 347 px. Thus the two plots of a node take
  about 36 ms on this machine. That is close to the 50 ms limit, and more
  on a slower machine or with more nodes.

## T-41 Run › Thermal as tabs; findings in the Problems panel (2026-11-17)

**Chosen:** the page has, from the top:

- a row of controls (spacecraft, Size the heaters, Solve, Save...);
- one status line;
- a row with the case and node lists that every tab uses, and Save SVG /
  Save PNG of the temperature plot;
- the tabs: Temperatures, Heat flows (a node's flows by kind over the
  orbit-average table), Summary, Heaters and radiators, 3D model,
  Studies, Notes.

Before a solve the page is an empty state that says what to do. There is
no group box and no scroll area around the page; each table scrolls
itself.

The findings go to the Problems panel (`ThermalWidget.problem_rows`),
after the editor's and the plan's problems. A finding that the scenario
checks already list is not copied. The page keeps one line: "n findings"
in the caution tone, with "Show in Problems".

The 3D model tab makes its web view the first time it is shown, not when
a solve ends. Every control of 2.11.0 keeps its name and its place in
the widget, so the GUI tests reach them as before. One test now selects
the 3D model tab before it reads the web view (`docs/ui/TEST_CHANGES.md`).

**Why:** CLAUDE.md's design rules ("No boxes in boxes, no group-box
frames"; notes and findings in their place; a web view made lazily). The
2.11.0 page was one long column of nine frames in a scroll area; a plot
and its controls were seldom on the screen together. The thermal gap
analysis (phase 1, item 2) and the 2.12.0 design note section 1 propose
this layout.

**Alternatives:** a splitter with a node list on the left (the gap
analysis's first idea). It is more than this release needs, and the node
list already exists. Findings kept as a list on the page: a second place for
the same warnings.

## T-42 Temperatures on Results › 3D View follow the playback (2026-11-17)

**Chosen:** the 3D View's **Colours** list offers "Model colours" (the
default) and "Temperature: <case>". It offers a temperature for each case
of the thermal analysis shown on Run › Thermal. The analysis must be
solved on the run that the 3D View shows. With a case chosen, each part
of the solved spacecraft takes its thermal node's colour at the frame
shown. This works during playback, with the slider and with the shared
time cursor. A colour bar over the view's top
right corner gives the case, the coldest and the hottest temperature in
degC.
"Show on 3D View" on the Thermal page's 3D model tab opens it with the
case shown there.
- **"Live" means playback of the finished run.** The thermal solve is
  post-processing (T-01), so a run shown while it is computed has no
  temperatures, and the list offers none.
- **Display data only:** `engine/scene3d` keeps each triangle's part
  (`Craft.part_names`, `Craft.part_of_triangle`,
  `spacecraft_mesh_parts`). `spacecraft_mesh` returns what it returned.
  No file format, no engine result and no golden file changes.
- **Colour scale:** ColorBrewer's diverging RdBu, reversed (cold blue,
  hot red), as `theme/palettes.TEMPERATURE_STOPS`. These are the stops of
  Plotly's "RdBu_r", which the Thermal page's 3D model uses, so the two
  views agree (`tests/test_thermal_plot_style.py`). Each case has one
  fixed range: the coldest to the hottest temperature of the nodes drawn,
  over the whole case. Thus a colour means one temperature on every
  frame. A
  part in no node is grey (`NO_TEMPERATURE_COLOUR`, the 3D model's grey).
- **Off the GUI thread:** a worker interpolates each node onto the
  scene's frame times and maps it to the scale once
  (`mission_view_widget.temperature_frames`; template 33, 433 frames,
  six nodes: 0.3 ms and 31 kB of JSON). The page gets the table once (a
  node index for each triangle, three bytes for each node and frame). It
  writes the mesh's colour attribute itself on each frame
  (`MV.setTemperatures`, `MV.paintTemperatures`). Playback costs Python
  only the frame's index, as before.

**Why:** the owner asked to see the thermal simulation in the 3D viewer.
Per-part colours on the moving spacecraft show which parts heat and cool
with the sunlight and the eclipses. The 3D View has a colour per
triangle already, so no new renderer is needed.
**Alternatives:**

- colours for each triangle and frame sent from Python (1,500 frames
  times thousands of triangles: tens of megabytes of JSON);
- a separate 3D view on the Thermal page with its own time slider. It
  exists for a still picture, but it does not follow the run or the time
  cursor;
- on by default. It would change what the 3D View shows after every
  solve.
