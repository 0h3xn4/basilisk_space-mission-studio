# Environment data: the atmosphere, space weather, Earth orientation, TLEs

This page gives the rules that SpaceMissionStudio applies to the data of
the environment, and the checks that it does on the data.

**Code:**

- `spacemissionstudio/engine/spaceweather.py`;
- `engine/atmosphere_tables.py`, `engine/geodesy.py`;
- `engine/earth_orientation.py`, `engine/tle.py`;
- `engine/scenario_checks.py`, `engine/mean_elements.py`.

**Where each file comes from, and how to update it:**
[Reference data](../user-manual/reference-data.md) and
[Data and standards](../reference/data-and-standards.md).

## The atmosphere

A run with drag reads the density of one of four models. The scenario
chooses it: `space_weather.atmosphere_model` (**Scenario › Environment**,
**Atmosphere model**). Three are Basilisk's; Jacchia-Roberts is GMAT's,
ported. Each one uses the WGS-84 geodetic altitude. Basilisk's models
calculate it themselves, from the two radii that `engine/geodesy.py` gives
them (decision B213-13).

| Model | Name | Density from | Use it for |
|---|---|---|---|
| NRLMSISE-00 | `nrlmsise00` (default) | the day's real space weather (below), position and time | any orbit: lifetimes, station keeping |
| Exponential | `exponential` | 1.217 kg/m^3 at sea level, 8.5 km scale height | a quick check only: far too thin above about 150 km |
| Tabular | `tabular` | a published profile or a table of your own, by altitude only | entry and low-altitude analyses within the table, a fixed reference profile |
| Jacchia-Roberts | `jacchia_roberts` (schema 21) | the same space weather as NRLMSISE-00, position, time and the Sun | comparing with GMAT, STK or ODTK runs that fly it |
| Constant | `constant` | one density at every altitude and time (`space_weather.constant_density_kg_m3`) | a check by hand, teaching |

**Jacchia-Roberts** is GMAT's model, translated to Python
(`engine/jacchia_roberts.py`, Apache-2.0 like GMAT; decisions JR-1 to
JR-7). It is Jacchia's 1970 model with Roberts' analytic integration. The
exospheric temperature follows F10.7 of the day before, its 81-day mean
and Kp 6.7 hours earlier. The density is 0 above 2500 km. Kp comes from
the 3-hour Ap of the space-weather file.

On 36 cases from 80 to 2600 km
it gives GMAT's own compiled functions' density to 1e-12
(`tests/test_jacchia_roberts.py`). GMAT refuses a height below 100 km;
SMS uses the model's 90 to 100 km branch, so a decaying run goes on.

**Time of the density series:** the atmosphere runs before the
spacecraft in each step. So at a step it reads the spacecraft's state
of the step before. The run stamps the density series with the time of
that state, as it does the sunlight series
([Dynamics and run control](dynamics-run-control.md)). The drag force
does not change: it uses the density of the start of the step. Before
2.26.0 the series was one step late (decision SIM6-1). At a 30 s step
on an eccentric orbit, it was up to 10 % off the density at that time.

With dp87, rkf78 and rkf45 the atmosphere reads the state at mid-step,
and the drag uses that density. The series is then stamped half a step
earlier than its step (decisions MSE-1, MSE-2 and MSE-4).

**The tabular model** interpolates linearly in altitude in one of the
profiles that Basilisk ships (`supportData/AtmosphereData`). Basilisk's
`readAtmTable` reads the profile, and its `TabularAtmosphere` interpolates
it. The scenario names the profile in `space_weather.atmosphere_table`
(`engine/atmosphere_tables.py`):

| Table | Name | Altitudes | Made for |
|---|---|---|---|
| U.S. Standard Atmosphere, 1976 | `us_standard_1976` | -5 to 86 km | the standard's mid-latitude year-round mean; not defined above 86 km |
| Earth-GRAM 2016, nominal profile | `earthgram_2016_nominal` | 0 to 200 km | 40 deg N, 105.27 deg W, 2021-09-21 21 h; F10.7 230, Ap 16.3 |
| NRLMSISE-00, nominal profile | `nrlmsise00_nominal` | 0 to 499.5 km | 40 deg N, 40 deg E, 2021-04-01 21 h UT; the indices were ModelWeb's defaults, not recorded |

- **Sources:**
  - the U.S. Standard Atmosphere, 1976 (NOAA, NASA, USAF; NOAA-S/T
    76-1562);
  - NASA's Earth-GRAM 2016;
  - NRLMSISE-00 from NASA CCMC's ModelWeb.

**A table of your own** (decision AT-1): the table name `user` reads the
file in `space_weather.atmosphere_table_file`. Each row gives the
altitude [km], the density [kg/m^3] and, optionally, the temperature
[K]. The altitudes rise from row to row, and a bad row stops the build
with its line number. The file goes to the same `TabularAtmosphere` as a
published profile. So a published profile written out as your own gives
the same run, bit for bit.

**The constant atmosphere** (decision AT-2) is a `TabularAtmosphere` of
two rows of one density, from -1000 km to 1,000,000 km. Drag then has no
altitude or solar dependence. A lifetime with it warns
(`lifetime.constant_atmosphere`): it only shows the scale.

  Each table has a value every 500 m, as Basilisk's
  `supportData/AtmosphereData/support/README.txt` and its Earth-GRAM
  namelist record.
- **Assumptions:** one column, the same at all places and at all times.
  There is no latitude, local time or solar activity. Above the top of the
  table, and below its bottom, the density is 0.
- **What it says:**
  - A spacecraft with drag whose perigee is above the top gets the run
    warning `run.above_atmosphere_table`.
  - A lifetime with the tabular model gives the warning
    `lifetime.tabular_atmosphere`: an orbit above the top never decays.
  - The run's provenance records the file of the table and its SHA-256
    (`data_files.atmosphere_table`). A lifetime's record names the table.
- **Checked against:** `tests/test_atmosphere_tables.py`:
  - Basilisk's reader reads each table between the altitudes that this
    page gives;
  - the sea level of the US Standard Atmosphere is its defining
    1.225 kg/m^3 and 288.15 K;
  - a run at 300 km reads the density of the NRLMSISE-00 profile at its
    altitude;
  - above the 86 km of the US Standard, the drag is zero and the run gives
    the warning;
  - a lifetime reads the same table.
- **Data:** the three files are support data (`engine.kernels`). The
  packages do not include them, because their licence does not clearly
  permit redistribution (audit 2026-12 Q-02). The app downloads them one
  time with the other support data: the reference-data card on the first
  start, or `spacemissionstudio kernels-status`. A run never downloads.

## Space weather

NRLMSISE-00 and Jacchia-Roberts need F10.7 and Ap for each day of a run with drag, and for
10 days on each side. The app takes each day from the first source that
has it:

1. CelesTrak's observations, and its 45-day forecast after them.
2. MSFC's prediction, at the forecast percentile that the scenario
   chooses (95, 50 or 5; ESA AD10 Sec. 5.9). The 13-month smoothed F10.7
   is the day's value and its 81-day average. Its Ap fills all eight
   3-hour slots.
3. After the end of MSFC's prediction, its last `msfc_repeat_months`
   (132) months repeat: one solar cycle, as AD10 Sec. 5.9 asks. A run
   that gets there gives the warning "past 2041-10 MSFC's last 132 months
   repeat".
4. NOAA's monthly F10.7 forecast, for a month that MSFC does not cover,
   with Ap held at the observed mean.

NRLMSISE-00 takes the Ap of the day, which is the model's standard
setting. Its other setting takes the Ap of the last 57 hours. In the
strong storm of 2024-05-11 the two differ by up to 8 % at 400 km and 33 %
at 800 km ([validation](../validation.md), EV-11).

The app refuses a run outside all of these sources, with the dates that
the data covers. Nothing is made up: there is no synthetic space weather.

A prediction table must hold at least 132 months (one cycle), and at
least as many months as repeat.

## TLEs

SGP4 propagates a TLE from its epoch to the scenario's epoch. Then the
app turns the state from TEME to EME2000. The accuracy of SGP4 falls with
the span that it propagates over. Thus the scenario checks give a warning
when the TLE's epoch is more than `age_warning_days` (3 days,
`tle.age_warning_days`) from the scenario's epoch.

The app also makes a TLE from a run: see [A TLE from a run](tle-from-a-run.md).

## Earth albedo and infrared pressure

With `earth_radiation_pressure` (schema 34), a spacecraft feels the
sunlight that the Earth reflects and the infrared that it emits. Its
switch is in the Spacecraft editor, under Atmospheric drag / solar
radiation pressure. It needs
`enable_srp` and the Earth as the central body, and it is off unless set.

- **The fluxes.** Basilisk's `earthRadiationModel` (Knocke, Ries and
  Tapley 1988) splits the Earth into 180 x 360 patches. It adds up the
  albedo of each sunlit patch that the spacecraft sees, and the infrared
  of each patch that it sees. Each sum has a flux-weighted direction,
  from the Earth toward the spacecraft. The app keeps the module's defaults: an
  albedo of 0.3 and an infrared flux of 237 W/m^2 (decision ERP-2).
- **The net flux.** The module's fluxes are the plain sums of the patch
  fluxes. The patches lie in a cone around the direction to the Earth,
  so their pushes partly cancel. The force uses the sum times
  `(1 + cos(rho)) / 2`, with `sin(rho) = R / r`: 0.67 at 400 km, 0.72 at
  700 km (decision ERP-3). This is exact for the infrared of a uniform
  sphere and within 1 % for the albedo wherever the albedo is large.
- **The force.** Without facets, `Cr A F / c` along each direction, with
  `srp_area_m2` and `srp_coeff`. With facets, the solar pressure's facet
  equations for light from each direction, with the facets' lit parts
  when `facet_shadowing` is on. An `extForceTorque` effector of the
  spacecraft applies it (`{sc}EarthRadiationPressureForce`).
- **The series.** `{sc}.earth_radiation.flux` gives the module's albedo
  and infrared fluxes [W/m^2], and `{sc}.earth_radiation.force_N` the
  force applied [N], inertial frame. **Results › Plots** shows both, in
  the group **Orbit**, as **Earth radiation pressure**.
- **The size.** Template 22 (550 km, an area to mass ratio of
  0.01 m^2/kg) gets a mean of 1.34e-8 m/s^2, 36 % of its mean solar
  pressure. Vielberg and Kusche (2020) give about 1.4e-8 against
  3.7e-8 m/s^2 (38 %) for GRACE (`tests/test_earth_radiation_pressure.py`).

## Fixed rules, and why

These rules are properties of the data or of the mathematics. A project
does not choose them.

- **Earth orientation is high-accuracy until 10 weeks after its last
  datum.** NAIF's comment file for the predicted Earth orientation says
  so. After that, the run says that it uses predicted values of lower
  accuracy.
- **Mean elements near the critical inclination.** The first-order map
  between mean and osculating elements is singular at 63.435°.
  - Within 1° of it, the map is blended from its values at the edges of
    the band.
  - Below 1° (or above 179°), the app evaluates it at 1°.
  - To place a satellite by its mean elements, the app inverts the map in
    six correction steps. Two steps already bring the semi-major axis
    within a millimetre.

  A run has mean elements only for an Earth orbit with gravity of degree
  2 or more. Their trace (`mean_elements.series_trace`) names:
  - Basilisk's `clMeanOscMap`;
  - the radius and J2 that the run used (`EARTH_EQUATORIAL_RADIUS_M`,
    `EARTH_J2`: Basilisk's `radEquator` and `J2_EARTH`);
  - the two bands;
  - how many samples were in each band, and how many had no closed orbit.

  To see the trace in the app, click the card of the mean semi-major axis
  change on **Results › Overview**. In the **Trace** panel, click
  **Open** beside its source. `run --explain` prints the trace.
- **The magnetic field model (WMM) is valid for 5 years** from its epoch,
  by its release rule. After that, a run gives a warning.
- **Mercury and Jupiter have a dipole field** at the centre of the planet
  (`engine/magnetic_dipole.py`). Mercury's is 200 nT along the spin axis.
  Jupiter's is the dipole of JRM33: 4.177 gauss, tilted by 10.25 deg.
  Jupiter's field has the opposite polarity to the Earth's.
  [Limitations](../reference/limitations.md) says what a dipole leaves
  out.
- **Space weather older than 60 days is out of date.** The **Reference
  data** window shows it as **Out of date**. This applies to the whole
  app, not to one scenario.

## Rules and parameters

Each rule is a named parameter.

- `spacemissionstudio assumptions --area space_weather` and `--area tle`
  list the values in effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `space_weather.msfc_repeat_months` | 132 | [month] | How many of MSFC's last months repeat past its prediction's end | ESA AD10 Sec. 5.9 |
| `tle.age_warning_days` | 3 | [day] | The TLE age at which the scenario checks warn | SpaceMissionStudio's own choice |

## Checked against

- `tests/test_spaceweather.py`: the MSFC table as published, its repeat,
  the order of the sources, and a run outside the data refused.
- `tests/test_tle.py`: the TLE checks and the age warning.
- `tests/test_mean_elements.py`: the map at and near the critical
  inclination.
