# Analyses built on the 3D model

This page tells what SpaceMissionStudio computes from a spacecraft's 3D
model and its mounted equipment, how, and from which sources.

- **Sources:** this page or `config/materials.py` cites every value. A
  value that could not be sourced is not used.
  [Decision D-12](../developer/model-analyses-decisions.md) lists those
  values.
- **Design:** [model-analyses-design.md](../developer/model-analyses-design.md).
- **Basilisk is not changed.** The analyses read what the run computed,
  or compute from the model on their own. Basilisk computes drag, solar
  radiation pressure (SRP) and the rest as always. Drag and SRP have no
  self-shadowing, unless the spacecraft has facet shadowing
  ([Facet shadowing](../user-manual/3d-model.md#facet-shadowing)).

## Ray casting

Every geometric analysis casts rays against the parts of the model
(`model3d/raycast.py`):

- exact intersections for boxes, panels, prisms, cylinders, cones and
  spheres, in the frame of each part;
- imported meshes as triangles (Möller–Trumbore) in a bounding-volume
  hierarchy;
- a cone (a field of view, a plume) sampled uniformly in solid angle on a
  Fibonacci spiral;
- a face sampled uniformly over its true surface;
- the blocked or shaded fraction `f`, with its binomial standard error
  `sqrt(f (1 - f) / N)`. `N` is the number of samples
  (`model_analyses.samples`, default 256).

If the app cannot build a part of the model (an unreadable mesh file, a
missing group), it does not analyse the model. The analysis stops and
names the part. Without this stop, the part would be missing from every
view, shadow and fragment, with no message.

## Design checks (no run)

| Check | What it computes | Finding |
|---|---|---|
| Field of view | The fraction of each mounted sensor's, camera's and antenna's cone the model's parts block, deployed and stowed | `design.fov_obstructed` |
| Thrusters | Each thruster's force and torque at full thrust about the centre of mass at the beginning of life (fuel tank full) and the end (empty), and the 6 x N matrix's rank | none |
| Plume | The fraction of a cone of the user's half-angle along minus the thrust that meets parts: geometry only | `design.plume_impingement` |
| Mass budget | Each part's and unit's growth allowance from AIAA S-120-2006 by maturity and subsystem (decision D-13), an optional system margin, the propellant, against a user mass limit | `design.mass_over_limit` |
| Launcher | The stowed configuration's largest distance outside a cylinder, box or profile envelope, and the mass and centre of mass against its limits | `design.envelope_protrusion`, `design.launcher_limit` |

The app does not check stiffness and fundamental frequencies. They need
a structural model.

### How each design check figure was computed

`analyses.design_checks.design_checks` gives each figure of the Design
checks page its trace (`DesignReport.traces`). The checks make each
trace from the values that they compute with.

- **Blocked share of a cone** (a field of view or a plume):
  `B = 100 n_b / n`. `n_b` is the number of rays that meet a part, `n`
  the number of rays cast. The part that holds the item is left out.
- **Its standard error:** `sigma = 100 sqrt(b (1 - b) / n)`, with
  `b = B / 100`.
- **A part's share:** `B_k = 100 n_k / n`, with `n_k` the rays that meet
  that part first.
- **Centre of mass:** with a full fuel tank,
  `c_bol = (m_dry c_dry + m_p r_tank) / (m_dry + m_p)`; without
  propellant, `c = c_dry`.
- **A thruster's torque at full thrust:** `tau = F (r - c) x t`, at the
  beginning and the end of life.
- **The movement of its torque arm:** `d = 1000 |a_eol - a_bol|`, in
  millimetres.
- **The rank of the force and torque matrix:** the number of singular
  values over the tolerance of `numpy.linalg.matrix_rank`.
- **A part outside the launcher envelope:** `d = 1000 (x - x_lim)`, with
  `x` the coordinate of the part's farthest vertex and `x_lim` the
  envelope's limit there.
- **The faceting error:** `e = 1000 r (1 - cos(pi / n))`, with `r` the
  radius of the largest curved part and `n = 128` sides.
- **The launcher's mass and centre of mass:** `m = m_stowed + m_p`,
  `h = (c - o) . u` and `rho = |(c - o) - u h|`, with `o` the origin of
  the separation plane and `u` the envelope's axis.

Each input names its field of the spacecraft, a constant or the trace of
another figure. The mass budget's figures have their own traces (next
section). `tests/test_design_checks.py` computes each figure again from
its trace.

### How each mass budget figure was computed

`analyses.mass_budget.mass_budget` gives each figure its trace
(`MassBudget.traces`). The budget makes each trace from the values that
it computes with.

- **Growth allowance of a line, in percent:** the policy's allowance for
  the line's maturity category and column. An electronics unit takes the
  column of its mass bracket. A subsystem that is not a column takes the
  largest value of the row. A line without a category has 0 %.
- **Growth allowance of a line, in kilograms:** `m_g = m * p / 100`.
- **Basic dry mass, growth allowance, propellant:** the sum of the lines
  or of the tanks. A line of unknown mass is not in the sum. The trace
  names it in a note.
- **System margin:** `m_sm = (m_b + m_g) * p_sys / 100`.
- **Launch mass:** `m_L = m_b + m_g + m_sm + m_p`.
- **Headroom:** `H = m_lim - m_L`, with a launch mass limit only.

Each input names its field of the spacecraft (for example
`model.parts[<name>].mass_kg`) or the trace of another figure.
`tests/test_budgets_mass_and_findings.py` computes each figure again
from its trace.

### How each pointing budget figure was computed

`engine.pointing_budget.pointing_budget` gives each known figure of
the pointing error budget its trace (`PointingBudget.traces`). The
traces are in arcsec, as the page shows them. For each requirement:

- **A contributor's share:** the selection table's share for its
  behaviour and the index. A periodic contributor takes the window
  rule, with `r = t / T`:
  - in the mean index, `s = min(1, 1 / (pi r))`;
  - in the relative index, the largest distance from the window mean;
  - in the drift and reproducibility indices, `s = 2 min(1, 1 / (pi r))`.
- **A term's mean and standard deviation:** `m = s * mu` and
  `sigma = s * w * f`, with `f` from the distribution.
- **An axis's mean:** the sum of the terms' means.
- **An axis's standard deviation:** the root-sum-square of the
  independent terms and of each correlated group's sum.
- **The factor of the probability:** two-sided normal about one axis,
  `k = sqrt(-2 ln(1 - P))` about the line of sight.
- **The mean and the deviation:** of the axis, or across the line of
  sight `m = sqrt(m_a^2 + m_b^2)` and `sigma = max(sigma_a, sigma_b)`.
- **The value, the margin, the status:** `v = m + k * sigma`,
  `M = L - v`, met when `M >= 0`.

A figure that is TBD has no trace: the budget's notes say why.
`tests/test_pointing_budget.py` computes each figure again from its
trace. The concepts are those of the ECSS control performance
standard, in this project's own words and arithmetic.

## Disturbance torques (in the run)

With `model_analyses.disturbance_torques` set, the run records these
torques at each step for the spacecraft (decisions D-07, D-19):

- the aerodynamic and SRP torques that Basilisk's effectors computed,
  moved to the centre of mass;
- the gravity gradient, `3 mu / R^5 r x (I r)`;
- the residual dipole, `m x B`, with the World Magnetic Model (WMM), or
  around Mercury and Jupiter with the dipole field of the planet.

The budget gives, for each source (`analyses/disturbances.py`):

- the largest and the mean magnitude;
- the orbit average;
- the momentum (the integrated torque) and the largest momentum in one
  orbit;
- the analytical worst cases.

Wheels and magnetorquers that are smaller than the need are findings
(`design.wheel_capacity`, `design.dipole_capacity`). There is no margin
(decision D-18).

### Actuator sizing

The budget also sizes the wheels and the torque rods (42 review I42-04,
`DisturbanceBudget.sizing`). The split is the classic one. Over the
whole orbits of the run (or the run, when it is shorter than an orbit):

- the **secular torque** is the mean torque,
  `T_sec = (H(t_1) - H(t_0)) / (t_1 - t_0)`;
- the **cyclic momentum** is the rest,
  `H_cyc(t) = H(t) - H(t_0) - T_sec (t - t_0)`. Its amplitude per axis is
  `(max H_cyc - min H_cyc) / 2`, the swing about the wheel's mean.

The wheels must hold the cyclic amplitude times one plus a margin. You
set the margin on the page (default 0 %). What the wheels hold beyond
that fills with the secular torque. The time between dumps is
`(H_w - H_need) / |T_sec|` per axis. It is 0 when the wheels cannot hold
the cyclic momentum.

The torque rods must cancel the secular torque at the weakest field of
the run: at least `|T_sec| / B_min`. This is a lower bound, with the
field always perpendicular to the dipole.

The sizing adds no finding. The record (`model_analyses.json`) gives it
under `disturbances.sizing`, at a margin of 0.

## After the run

| Analysis | Series | Method |
|---|---|---|
| Sensor blinding | `<sc>.blinding.<item>`, `<sc>.blinding.all_star_trackers` | The boresight within the exclusion angle plus the body's angular radius of the Sun (when lit), the central body (plus `earth_atmosphere_km`) or the Moon (when tracked) |
| Antenna obstruction | `<station>.access_to_<sc>.antenna_obstructed` | During each pass, a ray from the antenna to the station against the model |
| Array shading | `<sc>.shading.<item>`, `<sc>.shading.power` | The solar-cell face's light from the Sun, shaded by other parts (0 in umbra, where no ray is cast); its power with the power budget's efficiency |
| Exposure | `<sc>.exposure.ao_flux`, `<sc>.exposure.sun_factor` | Atomic-oxygen flux `n_O v cos(alpha)` with `n_O = rho / m_O` (an upper bound, D-08); equivalent sun hours |
| Brightness | `<site>.brightness_of_<sc>.visual_magnitude` | Diffuse (Lambert) reflection of the lit facets toward a dark site, `m_sun = -26.74` |

### How each model analysis figure was computed

`analyses.run_analyses.report` gives each figure of Results › Model
Analyses its trace (`RunReport.traces`). Each input names the series of
the run that it was read from, with its column and, for one sample,
its index.

- **Largest torque or momentum:** the magnitude of the largest sample,
  `x_max = |x_k|`, with the sample's components as inputs.
- **Mean torque:** `T_mean = J / T`, with `J` the integral of the
  magnitude over the run (trapezoidal rule) and `T` the run length.
- **Orbit average:** `tau_avg = J / (t_1 - t_0)` over the last whole
  orbit, or over the run when it is shorter.
- **Analytical worst cases:** `T_gg = 3 mu / (2 r^3) (I_max - I_min)`,
  `T_srp = P A (1 + q) L`, `T_aero = F L` and `T_m = m B`, with the
  values of the section above. `P` is 1361 W/m^2 over the speed of
  light. A run with facets pushes with 1368 W/m^2, 0.5 % more
  ([constants](constants.md), audit SIM-14).
- **Momentum needed about an axis:** `H_req = |H(t_k) - H(t_0)|`, the
  largest over any whole orbit, with `H` the running integral of the
  total torque; over the run when it is shorter than an orbit.
- **Momentum the wheels hold:** `H_w = sum h_j |g_j . e|`.
- **Secular torque about an axis:** `T_sec = (H(t_1) - H(t_0)) / (t_1 - t_0)`
  over the whole orbits, or over the run.
- **Cyclic momentum about an axis:** `H_cyc = (H_hi - H_lo) / 2`, the
  largest and the smallest of `H(t) - H(t_0) - T_sec (t - t_0)`.
- **Torque-rod dipole:** `m_sec = |T_sec| / B_min`.
- **Blinding, obstruction, passes and visibility:** the share of the
  samples on, `p = 100 n_on / n`, and the time on, `T = T_on / 60`.
  `T_on` is the sum of the sample intervals while on. The last sample
  counts no time.
- **Shading:** the mean, `100 S / n`, and the largest sample, in percent.
- **Exposure:** the fluence and the sun hours are integrals of their
  series; the erosion depth is `d = F Y 1e4`.
- **Brightest magnitude:** the smallest sample.

`tests/test_run_analyses.py` computes each figure again from its trace
and from the series that the trace names.

## Parameters

| Parameter | Default | Unit | Controls | Source |
|---|---|---|---|---|
| `observer_sun_depression_deg` | 0 | deg | A site counts as dark while the Sun is at least this far below its horizon | Geometric sunset by definition (D-17) |
