# Thermal model

This page tells how SpaceMissionStudio computes the temperatures of a
spacecraft after a run, and from which sources.

- **User's guide:** [docs/user-manual/thermal.md](../user-manual/thermal.md).
- **Design:** [thermal-design.md](../developer/thermal-design.md).
- **Decisions** (T-nn below): [thermal-decisions.md](../developer/thermal-decisions.md).
- **Verification record:**
  [compliance/validation/thermal-vv.md](../../compliance/validation/thermal-vv.md).

The analysis runs after a run, on what the run recorded (T-01).

- It never changes the run, and it never changes how Basilisk computes
  anything.
- It uses Basilisk's `albedo` module through its public API, stand-alone.
- Everything else is SpaceMissionStudio's own code.

## The model

A lumped-parameter network: each node is isothermal and has a heat
capacity. By default, a node is one part of the 3D model (T-04). A node
can gather several parts. For node i:

```
C_i dT_i/dt = sum over its faces [ alpha_f (q_s + q_a) + eps_f q_ir ] A_f
            - sum over its faces eps_f sigma A_f T_i^4
            + sum_j G_ij (T_j - T_i)            conductors and heat pipes
            + sum_j sigma (eA)_ij (T_j^4 - T_i^4)  radiative links
            + Q_dissipated,i + Q_heater,i
```

- **Capacitance** `C_i`: given, or the mass times the specific heat.
  - The mass is the mass of the parts (from the 3D model).
  - The specific heat is the node's, its material's (library or the
    model's own), or the specific heat of aluminium 6061-T6 from NASA DAS
    3.0 (T-05). The record of each node says which.
  - A node can have a **specific-heat table** of temperature instead
    (`specific_heat_table`, `[[degC, J/(kg K)], ...]`, linear between
    rows, held beyond the ends). The solver then integrates its enthalpy
    `H(T) = m * integral of cp dT`. Thus the stored heat stays exact as cp
    changes (T-35).
- **Faces** are the outer faces of the 3D model. Curved faces are in
  their segments, which keep the true curved area.
  - A face that touches another part does not radiate over the touching
    area (T-25).
  - Internal parts (out of the surface model) have no faces.
- **Flexible solar arrays** (the spacecraft's `solar_arrays`, Basilisk's
  hinged panels in the run) are parts of their own, `solar array <name>`.
  - Each is a flat panel of span x width, with a `cells` face, a `back`
    face and the mass of the array.
  - Their faces turn about the hinge by the angle that the run recorded
    (T-37).
  - The generator leaves out a model part drawn for an array
    (`counts_toward_mass` off), so that the array is not counted twice.
- **Optics** per face: a coating or material from the library
  (`config/materials.py`; Henninger, NASA RP-1121, 1984, for the
  coatings), or a given absorptance and emissivity. A thin panel has a
  face per side, each with its own optics.
- **MLI** on a face: a massless outer layer of optics (alpha_o, eps_o)
  over a blanket of effective emittance e*. In balance, the face behaves
  as `k alpha_o`, `k eps_o` with `k = e* / (eps_o + e*)` (T-09).
- **Radiators**: faces marked `radiator`. The results give their area,
  and their emitted, absorbed and net rejected heat, orbit-averaged.
- **Conductors**, one of these kinds:
  - a given conductance (`value`);
  - `k A / L` from the conductivity of a material (`material`). The
    conductivity is a value given, or a **conductivity table** of
    temperature. The table is read at the mean of the two nodes at the
    start of each step;
  - a contact area times a coefficient (`contact`).

  The app stores the inputs, and the calculator says how it computed.
  - The app finds a contact between two parts of the model from the
    meshes, with its exact overlap area (T-25, T-26).
  - Unless given, the contact gets the coefficient of a bare bolted
    aluminium joint, 136 W/(m^2 K), from NASA GSFC's measurement (TFAWS
    2019, NTRS 20190030287).
  - An internal part sits in the part around it, mounted over its largest
    face.
- **Heat pipes**: a high conductance while the hotter end of the pipe is
  within its operating range. A small conductance outside it (frozen or
  dried out). The state is taken at the start of each step (T-08).
- **Radiative links**: a given effective area between two nodes
  (emittance, area and view factor together) (T-10).
- **Dissipation**: a constant power, or a load of the power budget by
  name (`bus`, `comms`, `transmitter`, `instrument:<name>`) (T-11).
- **Heaters**: thermostatic, on below `on_c` and off above `off_c`. The
  results give their duty, energy and orbit-average power.
  - Sizing finds the least constant power that holds the node at `on_c`
    over the periodic orbit.
  - The method is regula falsi on periodic solves, warm-started (T-12,
    T-30).
- **Limits**: the operating and survival ranges of each node. A span
  outside them becomes a **Timeline** event (`thermal limit`) and a
  finding.

### Meshed nodes (TM-01 to TM-07)

A node with a `mesh` is cut into elements: `element_size_m`, and
optionally `thickness_m` and `conductivity_w_m_k`. Each element is a
node of the network, named `<node> #k`. A node without one stays lumped.

- **Elements**: each face of the node's parts is cut into pieces about
  `element_size_m` along each edge. A box's face becomes a grid, a
  cylinder's side rings and sectors; a sphere or an imported mesh is cut
  by its nearest face. A thin panel's element has both sides. A face that
  a face entry gives to a meshed node is cut too. The elements are not
  stored in the file: they are cut again from the 3D model each solve.
- **Element type and face sizes** (section version 6, MW-02/MW-03).
  `element_type` `"triangle"` splits each element into triangles from
  its first corner. It cuts each triangle of a sphere or an imported
  mesh into `n x n` triangles, `n = ceil(longest edge / size)`.
  `face_sizes_m` gives faces their own size, keyed `"part:face"` (a face
  or a face group such as `sides`) or `"part"`. Where two faces of a
  part are cut to different sizes, elements are joined along the length
  their edges share (`G = k t L / d` with that `L`).
- **Capacity**: the node's, shared by its parts' mass, then by element
  area within a part (thin shells).
- **Conduction inside the node**: between two elements that share an
  edge, `G = k t L / d`.
  - `L` is the shared edge and `d` the path between the centres. Across
    a box's edge, `d` is the straight distance over `sin(phi/2)` of the
    fold angle.
  - `t` is the given thickness, or the parts' mass over density and
    area.
  - `k` is the given conductivity, the material's, or aluminium
    6061-T6's, 167 W/(m K) (ASM Handbook; T-05's source has none). Two nodes that share a part (the panels of
  one box) conduct only through the conductors given, as in a lumped
  model.
- **Couplings onto elements**: a contact conductor on the touching
  element pairs by their overlap area; any other conductor, heat pipe or
  radiative link on the elements of each end nearest the other end
  (within the larger element size), by area. Dissipations and heaters are
  spread by area; a thermostat reads the capacity-weighted mean.
- **Results**: each named node's mean temperature, its coldest and
  hottest element, and the exact heat flows between named nodes. The
  shell's own links between two nodes show as `conductor mesh <part>`.
  Limits are checked against the coldest and the hottest element. The
  element temperatures (`ElementField`) are kept for the 3D contour and
  the element CSV files.

## The environment on every face

The app computes these values per face, at the recorded times of the run,
from the position, attitude and eclipse of the run:

- **Sunlight**: `q_s = S (1 AU / r)^2 illumination max(0, n . s)`, with
  the Sun distance and the eclipse factor of the run. The case gives `S`
  at 1 AU.
- **Albedo**: Basilisk's `albedo` module, stand-alone, one instrument per
  face normal (90 degree half-angle).
  - It uses the CERES (Earth) or TES (Mars) albedo map, on the planet's
    orientation that the run recorded.
  - When the case gives a coefficient, it uses Basilisk's constant-albedo
    model.
  - Basilisk's own solar flux (1361 W/m^2 at 1 AU) is rescaled to the
    flux of the case.
- **Planetary infrared**: `q_ir = OLR F`. `F` is the view factor from a
  flat plate to a sphere (Gilmore, *Spacecraft Thermal Control
  Handbook*, vol. 1, ch. 2).
  - Let `h = r / R_ir`, and let `lam` be the angle between the normal of
    the plate and the nadir.
  - `F = cos(lam) / h^2` while the whole disk is in view. `F` is 0 when
    the planet is behind the plate. Between the two, `F` is the partial
    closed form.
  - `R_ir` is the Earth's equatorial radius plus 30 km: the top of the
    atmosphere that the OLR of the NASA guideline refers to. Mars uses
    its radius.
- **Flexible arrays**: their sunlight and planetary infrared follow the
  turned normal at each recorded time.
  - Their albedo is taken at the initial normal: Basilisk's albedo module
    runs one time per fixed normal. At the few degrees that a flexible
    array deflects, the difference is second order.
  - A run without the hinge record keeps the initial deflection, with a
    warning.
- Earth and Mars only. The app refuses any other central body (T-17).

**Shading between parts is not modelled by default.** A face that
another part can shade gets its full sunlight.

- A ray-cast screen finds those faces.
- The analysis gives a warning that names each face and the parts that
  can shade it.
- The warning is in the **Problems** panel, on the **Run › Thermal** tab
  and in every record.

### Ray-traced radiation (opt-in)

`thermal.radiation` (section version 4, thermal review R8, decisions
TW-10 to TW-13) turns on two ray-traced terms. Both are off by default,
so a model without them gives the results of version 3.

- **Shading** (`shading`): the direct sunlight on face `k` at time `t`
  is multiplied by its lit fraction `L_k(t)`:
  `L_k(t) = sum_p w_p max(0, n_p . s) v_p / sum_p w_p max(0, n_p . s)`.
  The sum is over `shading_samples` points `p` on the face, with area
  weight `w_p` and normal `n_p`. `v_p = 1` when a ray from the point
  toward the Sun `s` meets no part. Sun directions in the body frame
  within 1° share one cast; in eclipse nothing is cast. The shading warning is not given
  when shading is on.
- **Exchange** (`exchange`): the view factor `F_kl` from face `k` to face
  `l` is the share of the rays from `k` that first meet `l`.
  - Face `k` casts `view_factor_rays` cosine-distributed rays, with a
    fixed seed, so a model solves the same every time. A ray's end goes
    to the face of the nearest sample point of the part it meets. The
    rest, `F_k,space`, goes to space.
  - With `rho = 1 - eps`, the Gebhart factors (Gebhart, *Heat Transfer*,
    1971) are `B = (I - F diag(rho))^-1 [F diag(eps), F_space]`. Each row
    sums to 1.
  - Face `k` radiates `eps_k A_k B_k,space sigma T^4` to space. Two nodes
    get a radiative link `eA_ij = (G_ij + G_ji) / 2`, with
    `G_ij = sum eps_k A_k B_kl` over faces `k` of node `i` and `l` of
    node `j`.

`tests/test_thermal_radiation.py` checks two cases by hand. The first is
the view factor of two opposed 1 m squares 1 m apart. The catalogue
gives 0.19982 (Howell, *A Catalog of Radiation Heat Transfer
Configuration Factors*, C-11). The second is the Gebhart shares of two
grey faces.

These are not traced:

- the flexible arrays, which are not in the ray-cast scene;
- albedo and planetary infrared, which are not shaded;
- inner faces: the typed radiative links stay for them;
- a face in no node: a ray that meets it is lost to space, as that
  face's own heat is.

## Cases

A case is a preset and overrides. The presets come from this source,
for the inclination band of the orbit: below 30, 30 to 60, above 60
degrees (T-27).

- B. J. Anderson, C. G. Justus, G. W. Batts, *Guidelines for the
  Selection of Near-Earth Thermal Environment Parameters for Spacecraft
  Design*, NASA/TM-2001-211221, 2001.

| Preset | Solar constant | Albedo | OLR |
|---|---|---|---|
| nominal | 1367 W/m^2 | the albedo map | the band's mean (246, 234, 211 W/m^2) |
| hot | 1414 W/m^2 | the hot combined pair at 90-minute averaging, plus the orbit-average correction for the run's mean beta (Table 4.2.1-1) | its pair |
| cold | 1322 W/m^2 | the cold combined pair at 90-minute averaging, plus the correction | its pair |

- **Mars** keeps its own environment: the sunlight at its distance, the
  TES map, and an OLR from its radiative balance, stated as an estimate
  (T-28).
- **The optics are beginning of life.** The library has no sourced
  end-of-life values for the duration of a mission.
  - For three coatings, it has the values that Henninger measured after
    ultraviolet exposure (`..._uv_<n>esh`, T-38).
  - A case can override the optics of any face.

Overrides set any parameter by its path in the thermal section, for
example `faces[bus:+x].absorptance`, `nodes[battery].capacitance_j_k`,
`dissipations[avionics].power_w` or `environment.albedo` (T-13).

**The worst-case beta angle** (thermal review R6, decisions TW-06 to
TW-09). The orbit and the epoch of the run set the angle of the Sun to
the orbit plane; the result gives the beta range of the run and, for an
Earth orbit, over the year after its epoch. A case can fly its own:

- `epoch_utc`: the orbit at that epoch;
- `beta_extreme` `highest` or `lowest`: the epoch of the year's highest
  or lowest |beta| (the longest sunlight, or the longest eclipse);
- `beta_target_deg`: the epoch whose beta is nearest the target;
- `attitude`: an FSW mode without a target (`inertial3D`, `hillPoint`,
  `velocityPoint`, `sunSafePoint`).

Such a case is solved on a pass of its own (`thermal.case_runs`).
Basilisk flies the spacecraft alone, as in the run, for 1.5 to 2 orbits
(not longer than the run).

The orbit starts from the spacecraft's
initial elements: its classical elements, or those of the run's first
state. The node and the argument of periapsis move by their J2 secular
rates (Vallado, eq. 9-41) from the run's epoch to the case's. The
anomaly is kept.

The beta search samples the year every 6 hours, with
the node's drift and the low-precision Sun of the Astronomical Almanac
(about 0.01 degrees). It then refines every 10 minutes around the best
sample. It agrees with the pass's own beta to about 0.5 degrees. The pass leaves out the
other spacecraft, the Mission Sequence, the operations plan, the Monte
Carlo and the formation controllers. Earth only.

A hot or cold preset case that flies the run can get a note. The note
comes when the year's highest (or lowest) |beta| is more than 10
degrees from the run's.

## Solver

BDF2 with Newton's method on the whole network (T-07). A meshed network
(TM-03) keeps its links as lists. It solves each Newton step by
preconditioned conjugate gradients, to a relative residual of 1e-11.
The radiative links enter by their secant conductance
`sigma eA (Ti^2 + Tj^2)(Ti + Tj)`, so that the system stays symmetric. A lumped network
is solved as before, densely, with the same numbers.

- BDF2 is second-order backward differences, with a variable step. Its
  first step is backward Euler.
- It is A-stable for the stiff `T^4` and heat-pipe terms.
- The step (`time_step_s`, default 30 s) does not depend on the recording
  interval.
- Loads are linear between recorded samples. The solver also steps on
  each eclipse entry and exit, so no load jumps inside a step (T-29).

The solver checks its result:

- **Step check:** the same solve with half the step. The result gives the
  largest change of any node, and a finding above 0.5 K.
- **Energy balance:** the heat stored, `sum C dT`, against the
  trapezoidal integral of the net heat in over the window. The result
  gives the residual in J, and as a fraction of the heat that came in.

**Start** (`solver.start`):

- `periodic` (default): from the steady state on the orbit-averaged
  loads, the solver repeats orbits until the first orbit of the run
  repeats itself.
  - The criterion is what is left to go: the last change divided by
    `1 - rho`, with `rho` the ratio by which the change shrinks per
    orbit. It must be below `tolerance_k` (0.01 K), in at most
    `max_orbits` (50).
  - A slow mode is extrapolated.
  - Nodes that a thermostat holds cycle at their own pace. Their
    neighbours judge them (T-34).
  - A meshed model is judged by its named nodes' capacity-weighted mean
    temperatures, not element by element. An element beside a
    thermostat-held unit follows the unit's pace (TM-03).
  - The result does not depend on a start temperature.
- `steady`: the steady state on the orbit-averaged loads.
- `fixed`: every node from its `initial_c` (or one value).

## Studies

Three studies solve a case again with parameters changed by path, on the
same fluxes. Nothing runs again in Basilisk (T-36).

- **Sweep**: the case at each value of one parameter.
- **Sensitivity**, one at a time: each parameter up and down by a
  fraction of its value (10 % by default; optics kept within [0, 1]).
  - The result is the change of the minimum, maximum and mean of every
    node between the two, per step and per unit.
  - The result is ranked by the largest change.
  - By default, it changes the optics of every face entry, the
    conductances, heat pipes, constant dissipations, heater powers, the
    sunlight and the infrared.
- **Thermal Monte Carlo**: the `monte_carlo` of the section (`runs`,
  `seed`, `case`, `dispersions`: a path, a sigma, `normal` or `uniform`,
  absolute or relative).
  - One generator, seeded one time, draws every run in a fixed order. Thus
    the same seed gives the same runs.
  - A draw outside the range of a parameter is clipped (optics to [0, 1],
    the rest to 0 and up). A draw that the model refuses is a failed run.
  - The app saves the batch in the Monte Carlo summary format with
    `kind: thermal`. It opens in **Results › Monte Carlo**, by node.

## Results

Per case:

- the temperature of every node, with its operating and survival ranges;
- the heat flows into every node, as series and orbit averages:
  - by kind: sunlight, albedo, infrared, emitted, conduction, heat pipes,
    radiation, dissipation, heater;
  - by item;
- the summary: minimum, maximum, mean, margins (with the uncertainty
  margin, when set);
- heaters: duty, energy, orbit-average and sized power;
- radiators;
- limit violations, as **Timeline** events;
- the step check, the energy balance and how the start converged.

Over every case, the **worst case per node** (`thermal.margins`, thermal
review R5):

- the coldest and the hottest temperature, and the case that gives each
  (over all cases, decision TW-02);
- the predicted range: that range widened on each side by the
  uncertainty margin `thermal.margins.uncertainty_k` (ECSS-E-ST-31C;
  0 by default, which keeps the computed range);
- the margins of the predicted range to the operating range, and its
  status against the survival, then the operating limits;
- the acceptance range (operating range ± `acceptance_k`) and the
  qualification range (acceptance range ± `qualification_k`), when set.

A node within its limits as computed, but not with the uncertainty
margin, gets the finding `thermal.margin`. The margins change no
temperature.

Exports, each with a provenance sidecar (T-31):

- a JSON record with provenance (`kind: thermal_analysis`);
- the tables and every series, as CSV (with `thermal_worst_case.csv`);
- the last sweep or sensitivity table, from the GUI, in the record
  (`studies`) and as CSV;
- the plots, as SVG and PNG.

You can colour the 3D model by temperature (**Run › Thermal**). Each part
takes one value of its node: the hottest, the coldest, the mean, or the
value at a time that you choose. The scale is diverging. Parts without a
node are grey. Parts that only cover an outer face, such as a blanket,
are left out. They would hide the temperature of that face.

### How each summary value was computed

`thermal.results.summarise` gives each summary value of a case its
trace (`CaseResult.traces`). Per node:

- **Lowest and highest temperature:** the sample of the solve where the
  extreme is, with its time.
- **Mean temperature:** the sum of the samples divided by their number.
- **Cold and hot margins:** `T_min - T_op,min` and `T_op,max - T_max`;
  with an uncertainty margin `U`, `T_min - U - T_op,min` and
  `T_op,max - T_max - U`.
- **Limits:** the first that holds of: below survival, above survival,
  below operating, above operating; else within. With `U`, the range
  `[T_min - U, T_max + U]` is checked.
- **Orbit-average heat flows:** `Q = J / T_w`, the flow integrated over
  the last full orbit (trapezoid rule) divided by its length.

Per heater, the duty `d = t_on / T_run`, the energy
`E = t_on * P / 3600`, the orbit-average power and the sized power.
Per radiator, the heat emitted, absorbed and rejected. A limit or a
heater's power names its field of `thermal`.
`tests/test_thermal_analysis.py` computes each value again from its
trace.

## Not modelled

- ray-traced radiation between parts and shading, unless
  `thermal.radiation` turns them on; shading of albedo and planetary
  infrared;
- specular and spectral radiation;
- fluid loops;
- temperature differences through a wall's thickness (a meshed element
  is a thin shell); ray-traced exchange on a meshed model;
- phase change materials and thermoelectric coolers;
- heater power fed back to the battery;
- the electrical power that solar cells take out of the sunlight that
  they absorb;
- arrays turned by a drive (only flexible hinges turn);
- shading by or of the flexible arrays;
- STEP-TAS exchange.

See [limitations](../reference/limitations.md#thermal-analysis).
