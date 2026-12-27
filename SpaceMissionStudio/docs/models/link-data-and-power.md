# RF link, data handling and power

This page tells:

- whether the downlink closes;
- how much data the spacecraft makes, stores and sends;
- the power that it collects and uses.

**Code:** `spacemissionstudio/engine/link_budget.py`,
`engine/gaseous_attenuation.py`, `engine/data_handling.py`,
`engine/solar_degradation.py`, `engine/geodetic_access.py`, `engine/fsw.py` (comms pointing), and
Basilisk's power modules.

**How to use it:** [Model power, the radio link and onboard data](../user-manual/power-link-and-data.md).

## The link budget

A free-space Eb/N0 budget, for each sample in which a ground station is in
view. The scenario gives every input: the spacecraft's `rf_link`, and the
receive gain and noise temperature of the station.

    EIRP    = 10 log10(P_tx) + G_tx - L_impl                       [dBW]
    FSPL    = 20 log10(4 pi R f / c)                                [dB]
    C/N0    = EIRP - FSPL - L_point - A_gas - A_table + G_rx - (k + 10 log10(T_sys))  [dB-Hz]
    Eb/N0   = C/N0 - 10 log10(data rate)                            [dB]
    margin  = Eb/N0 - required Eb/N0                                [dB]

- **R** is the slant range from Basilisk's `groundLocation`.
- **A_gas** is the attenuation of the atmospheric gases: 0 by default
  (below).
- **A_table** is the loss of the spacecraft's attenuation table: 0
  without one ([The link tables](#the-link-tables-budgetslink_tables)).
- **k** is Boltzmann's constant, -228.6 dBW/K/Hz.
- **c** is 299 792 458 m/s.

**In view** means that the elevation is at least the station's
`min_elevation_deg`. The elevation is from the geodetic (WGS-84) horizon,
the one that `<station>.access_to_<sc>.elevation` plots. Basilisk's
`groundLocation` tests its mask against the geocentric horizon, up to
0.19 deg away. So `engine/geodetic_access.py` sets the access of each
sample from the geodetic elevation instead. The passes, Contact time, the
pass events of a Mission Sequence, comms pointing and the downlink all
read that access.

**The link closes** while the station is in view and the margin is at
least `required_margin_db` (0 dB).

- The margin already includes the required Eb/N0. Thus 0 dB means that
  the link closes with nothing to spare.
- Projects usually require some dB more, and set that here.

The rule sets three things:

- whether the simulated downlink can send data (the gate below; the run's
  `link_closed` series);
- the badge on **Results › Dashboard**;
- whether **Results › Overview** marks the lowest link margin as
  critical.

A run is judged by the value that it was run with. Its provenance records
that value.

**Pointing loss (L_point)** is the gain toward the station below the
peak. It depends on the antenna pattern:

- **Fixed:** no loss, unless the antenna has a beamwidth. With a
  beamwidth, the loss is `pointing_loss_coeff_db` * (angle /
  beamwidth)^2.
  - This is the parabolic main-lobe approximation. With 12, it gives 3 dB
    at half a beamwidth.
  - The loss is at most `max_pointing_loss_db` (30 dB), because the
    approximation is correct only near boresight.
- **Patch (cos^n):** a cos^n(theta) pattern whose directivity, 2(n + 1),
  is the given peak gain (Balanis, *Antenna Theory*, ch. 2). Behind the
  ground plane, the gain is the peak minus the front-to-back ratio.
- **Gain table:** the gain of the datasheet, interpolated in dB. The gain
  of the last row applies after the last angle.

The app measures the angle from the simulated attitude:
`rf_link.antenna_boresight_b` against the line of sight to the station.
Without a boresight, the pointing is perfect.

For a gain table, the app finds the half-power beamwidth on a 0.05° grid.

## The atmospheric gases (`atmospheric_loss`)

`link.atmospheric_loss` chooses what the atmosphere takes from the signal
(code: `engine/gaseous_attenuation.py`):

- **`none`** (None, the default): nothing, A_gas = 0.
  - This is the method that the link budget used before it had the
    choice. A result changes only when a project chooses the other model.
  - A project's allowance for the atmosphere, if any, is then in the
    transmitter's `implementation_loss_db`.
- **`itu_r_p676`** (ITU-R P.676-13, gaseous attenuation): the oxygen and
  water-vapour attenuation of the slant path. The method is
  Recommendation ITU-R P.676-13 (08/2022), Annex 2, its instantaneous
  methods: Sec. 1.1 for oxygen, and Sec. 2.1, "method 1", for water
  vapour.

      e_s = rho T_s / 216.7,  p_s = P_s - e_s                         [hPa]
      gamma_o = 0.1820 f N''_oxygen(f, p_s, e_s, T_s)                 [dB/km]  (eq. 30)
      gamma_w = 0.1820 f N''_water vapour(f, p_s, e_s, T_s)           [dB/km]  (eq. 36)
      h_o = a_o(f) + b_o(f) T_s + c_o(f) P_s + d_o(f) rho             [km]     (eq. 31)
      h_w = 5.6585e-5 f + 1.8348 + sum_i a_i / ((f - f_i)^2 + b_i)   [km]     (eq. 37)
      A_gas = (gamma_o h_o + gamma_w h_w) / sin(theta)                [dB]     (eqs. 29, 35)

  - **f** is the frequency of the link in GHz. **theta** is the
    station's elevation of the spacecraft, at each sample of the run.
  - **N''** is the line-by-line sum of Annex 1 (eqs. 2a, 2b and 3 to 9).
    It has the 44 oxygen lines of its Table 1, with the dry continuum. It
    has the 35 water-vapour lines of its Table 2. The code holds the line
    data as published.
  - **a_o to d_o** are interpolated linearly in frequency in **Part 1**,
    the data file of the Recommendation.
  - **f_i, a_i, b_i** are Annex 2's Table 4.
  - **P_s, T_s, rho** are the surface pressure, temperature and
    water-vapour density of the station: `surface_pressure_hpa`,
    `surface_temperature_k` and `surface_water_vapour_density_g_m3`
    (below).
    - Their defaults are the "Standard" atmosphere of Annex 1: the mean
      annual global reference atmosphere of ITU-R P.835 at the surface,
      1013.25 hPa, 15 °C and 7.5 g/m^3.
    - The local climate of a station is better. A humid site has more
      water vapour, and thus more loss.

  **Part 1 is the ITU's file, not part of SpaceMissionStudio.** The
  installers do not include it: the ITU allows a copy only with written
  permission (`docs/legal/DATA_TERMS.md`, D1).
  - To get it from the ITU (https://www.itu.int/oth/R1101000002/en), do
    one of these:
    - run `spacemissionstudio gaseous-attenuation --fetch`;
    - run `spacemissionstudio gaseous-attenuation --import` with the file;
    - in the **Reference data** window, click **Download...** and choose
      **Gaseous attenuation (ITU-R P.676-13, data file Part 1)**, or click
      **Import file...**.
  - The app checks the file against its size (44 100 bytes) and its
    SHA-256, as it does Basilisk's support data.
  - A run only reads it. The app refuses the run before it starts when
    the file is not installed.

  **How much it is**, in the Standard atmosphere (computed with this code
  and the ITU's Part 1):

  | Frequency | At the zenith | At 10° | At 5° |
  |---|---|---|---|
  | 2.2 GHz (S band) | 0.035 dB | 0.20 dB | 0.40 dB |
  | 8.4 GHz (X band) | 0.046 dB | 0.27 dB | 0.53 dB |
  | 22.2 GHz (the water-vapour line) | 0.57 dB | 3.3 dB | 6.5 dB |
  | 26 GHz (K band) | 0.30 dB | 1.7 dB | 3.4 dB |
  | 38.5 GHz (Ka band) | 0.36 dB | 2.1 dB | 4.1 dB |

  Near the 60 GHz oxygen band, the atmosphere is opaque (153 dB at the
  zenith). `spacemissionstudio link-budget --explain` gives the figure for
  your own link.

  **Its range:** Annex 2 is for 1 to 350 GHz and elevations of 5° and
  more.
  - Below 5°, the loss is the loss at 5°: less than the real loss. A run
    whose station has a lower `min_elevation_deg` gives a warning
    (`link.atmospheric_low_elevation`).
  - Below 1 GHz, the loss is the loss at 1 GHz: more than the real loss.
    The difference is at most some hundredths of a dB at the zenith. The
    run gives a
    warning (`link.atmospheric_low_frequency`).
  - Above 350 GHz, there is no method: the app refuses the run.

  **Checked against** the ITU's own validation examples for P.676-13
  (ITU-R Study Group 3, CG-3M3J-13-ValEx, Rev 8.3.0).
  `tests/test_gaseous_attenuation.py` computes again its specific
  attenuation at 1 to 350 GHz and its slant paths, to 1e-12.

## The link tables (`budgets.link_tables`)

A spacecraft's `budgets` section can hold two kinds of tables for its
downlink (`engine.link_budget.effective_link`, `engine/link_tables.py`):

- **Eb/N0 rows:** the Eb/N0 that a modulation and coding need for an
  error rate. The row that `use_ebn0` names takes the place of
  `rf_link.required_ebno_db`.
- **Attenuation tables:** the loss on the path over the elevation. The
  table that `use_attenuation` names gives A_table.

With neither chosen, the link is exactly as without the tables. The
choices hold for every budget of the downlink. These are the run's
margin, the gate of the data downlink, the predicted margin of the
operations plan, **Comms › Link budget** and the Dashboard. A link of the scenario's
`links` keeps its own `required_ebno_db`.

**The loss between the rows** is linear in the elevation. The loss of a
real path falls with a curve that bends upward, so the straight line is
never below it. Above the last row, the loss is the last row's. Below
the first row (theta_1, A_1):

    A_table = A_1 sin(theta_1) / sin(max(theta, 1 deg))

This is the cosecant law of ITU-R P.676 and P.618 for a flat atmosphere.
The real path is shorter than that at a low elevation, so the law gives
more loss than the path has. A finding says when a station works below
the first row.

**Eb is the energy per information bit.** So `rf_link.data_rate_bps` must
be the information rate.

**The published values** (**Add published values**) are for BPSK, and for
QPSK with Gray coding, with an ideal decoder in white noise:

| Values | Source | Checked against (`tests/test_link_tables.py`) |
|---|---|---|
| Uncoded, bit error rates 1e-5 and 1e-6: 9.59 and 10.53 dB | BER = Q(sqrt(2 Eb/N0)), solved | The textbook values |
| Convolutional (7, 1/2) and its punctured codes, Reed-Solomon (255,223), both together, turbo 1/2 and 1/4, at a frame error rate of 1e-4 | [ECSS-E-ST-50-01C](https://ecss.nl/wp-content/uploads/standards/ecss-e/ECSS-E-ST-50-01C31July2008.pdf) (2008) Table D-2: the coding gain, taken from the 11.9 dB of its note c for uncoded frames of 8920 bits | The 11.9 dB from the closed form (within 0.05 dB); the convolutional code's union bound (within 0.3 dB); the Reed-Solomon code's count of symbol errors (within 0.1 dB); the capacity of the channel, which no code beats |
| LDPC 1/2, 2/3 and 4/5 with 1024, 4096 and 16384 information bits, at a codeword error rate of about 1e-4 | J. Hamkins, [IPN Progress Report 42-184](https://ipnpr.jpl.nasa.gov/progress_report/42-184/184D.pdf) (2011) Table 2 | The capacity of the channel; the order by length and rate |

The table does not have the values of ECSS-E-ST-50-01C at a frame error
rate of 1e-6. For the concatenated code they give a lower Eb/N0 than at
1e-4, which is not possible, so the reading of that column is in doubt.
DVB-S2 is not in the table either: type its values with their source.

## Links between two terminals

A scenario's `links` (schema 12, decision XL-1) join any two terminals:
two spacecraft, or a spacecraft and a ground station, in either
direction. `engine/links.py` evaluates them after the run, from the
recorded positions and velocities in the central body's inertial frame.
No Basilisk module is involved. Each link has its own radio settings;
the spacecraft's `rf_link` is not used.

For each recorded sample `t` of the link's spacecraft (the transmitter
when it is one):

    tau     = |r_rx(t) - r_tx(t - tau)| / c                        [s]
    r_tx(t - tau) ~ r_tx - v_tx tau + a_tx tau^2 / 2                [m]
    range   = |r_rx(t) - r_tx(t - tau)|                             [m]
    n       = (r_rx(t) - r_tx(t - tau)) / range                     [-]
    rate    = n . (v_rx(t) - v_tx(t - tau))                         [m/s]
    doppler = f (1 - n . v_rx / c) / (1 - n . v_tx / c) - f         [Hz]

- **tau** is solved by four fixed-point steps (well under 1 ns for any
  Solar System link). With `light_time` false, `tau = range / c` and both
  ends are at `t`.
- A ground station's position is the recorded
  `<station>.station.position_N`; its velocity and acceleration are
  central differences of it.
- **doppler_rate** is the central difference of the Doppler shift.
- The relativistic terms (order v^2/c^2, about 1 Hz at S band in low
  Earth orbit) are left out.

**In view:** a ground end needs its station's pass (`has_access`, the
geodetic elevation above the mask). Between two spacecraft, the central
body blocks the segment from the transmitter to the receiver when it
passes lower than the equatorial radius plus `grazing_altitude_km`. Each
of `occulting_bodies` blocks the segment the same way, from its recorded
ephemeris and its equatorial radius.

**Margin** is the link budget above with fixed gains, at the link's
range, while in view (NaN otherwise). A ground end adds `A_gas` at the
station's elevation when `link.atmospheric_loss` chooses a model. **Link
closed** is in view with a margin of at least `link.required_margin_db`.
**Data volume** adds `data_rate_bps` times each recording interval whose
start has the link closed. A long run continues it from segment to
segment.

**A body-fixed antenna** (schema 25, decision XL-7) at a spacecraft end
has `tx_antenna_boresight_b` (or `rx_`) in the body frame and a
half-power beamwidth `theta_3dB`. The boresight turns into the inertial
frame with the nearest sample of the spacecraft's recorded attitude:

    b_N    = [BN]^T b / |b|                                         [-]
    angle  = acos(b_N . u)                                          [deg]
    L_p    = min(L_max, k (angle / theta_3dB)^2)                    [dB]

- `u` is the unit vector from that end to the other (the light-time
  geometry above).
- `k` is `link.pointing_loss_coeff_db` (12) and `L_max` is
  `link.max_pointing_loss_db`, as for a spacecraft's own downlink.
- The margin subtracts the loss of both ends, recorded as
  `link.<name>.pointing_loss`.

**Store-and-forward** (decision XL-8): a link with `forward_from` sends
only the data that came in over that link. On each recording interval
`[t_k-1, t_k]`:

    in_k   = V_src(t_k) - V_src(t_k-1)                              [bit]
    out_k  = min(R dt closed(t_k-1), S_k-1 + in_k)                  [bit]
    S_k    = S_k-1 + in_k - out_k                                   [bit]

- `V_src` is the source link's data volume, interpolated onto this
  link's samples, and `R` is this link's `data_rate_bps`.
- The data volume adds up `out_k`; `link.<name>.stored` is `S`.
- A run in segments makes both again over the whole run, so the store
  carries over.

**Link contacts** (decision XL-9) are the Timeline's events of a link:
each span where `link_closed` is 1, with the data volume sent in it.

The idea comes from the review of NASA's 42 simulator (idea I42-17).
The method uses public equations only: no 42 code or data.

`tests/test_links.py` checks the method:

- the light time against its closed form for a receding transmitter;
- the Doppler shift against `-f v / c`;
- range and range rate on straight-line motion;
- the margin against the link budget's own equation;
- the blocking by the central body and the Moon;
- the pointing loss of a body-fixed antenna turned 0, 15 and 90 deg;
- store-and-forward against hand-worked totals.

## Data handling

Basilisk's own chain, connected as in its
`examples/scenarioGroundDownlink.py`:

- **Instruments** (`simpleInstrument`): each at a constant data rate,
  always on.
- **Memory** (`partitionedStorageUnit`): one partition per instrument, up
  to the capacity of the memory. When the data of a step does not fit,
  the memory refuses all of it, and the ledger counts it as lost.
- **Transmitter** (`spaceToGroundTransmitter`): it sends at the data rate
  of the link while the link closes.
  - It takes data from the fullest partition, in packets of
    `packet_size_bits` (1 Mbit, the example's size).
  - It sends nothing while the fullest partition holds less than one
    packet.

A ledger counts what was generated, lost and downlinked. It turns on the
power draw of the transmitter while the transmitter sends.

**Before a run**, Explain estimates three things:

- the data made per day;
- how long the memory takes to fill, without a downlink;
- what one pass carries, for a pass of `explainer_pass_minutes` (10 min).

These are arithmetic on the settings. A run predicts the real passes.

## Power

The power modules are Basilisk's. SpaceMissionStudio's one power rule is
the degradation of the panels, which is off by default (below).

- **Solar panel** (`simpleSolarPanel`):

      P = 1361 W/m^2 * (1 AU / r)^2 * illumination * A * max(0, n . s) * efficiency

  - 1361 W/m^2 is Basilisk's solar flux at 1 AU (`SOLAR_FLUX_EARTH`).
  - r is the distance to the Sun.
  - The illumination comes from the eclipse model: 0 in shadow, partial
    in penumbra.
  - n is the panel normal and s the direction to the Sun, both in the
    body frame.
- **Loads** (`simplePowerSink`):
  - the load of the bus: its constant idle power, or the load of the
    system mode (below);
  - the power of the instruments;
  - the power of the transmitter while it sends;
  - the comms power while the spacecraft points at a station.
- **Battery** (`simpleBattery`): it integrates the net power at each step
  and holds the charge between 0 and its capacity.
- **Time of the power series:** the panels run before the spacecraft in
  each step. So they read its state, and its sunlight, of the step before.
  The run stamps `<spacecraft>.battery_net_power` and
  `<spacecraft>.solar_array.<array>.power` with the time of that state,
  one step earlier. `<spacecraft>.battery_charge` keeps the step's time:
  it is the charge after the battery added that power over the step.

Flexible solar arrays can feed the same battery from their own cells.

### The bus load from the power budget (`budgets.run`)

By default, the bus draws `power.bus_idle_power_w` all the time. With
`budgets.run` set, it draws the load of the system mode that the
spacecraft is in, plus the hold power of the attitude mode
(`engine/power_modes.py`):

    P_bus = P_mode + P_hold

- **P_mode** is the average power at the source in the static power
  budget. Each item gives its average power times its duty cycle, through
  the converter of its bus and the distribution loss. With
  `budgets.run.margins`, it is the source power with the unit and system
  margins.
- **P_hold** is the power of the attitude mode's entry in
  `budgets.run.pointing_loads`, through the same converter and losses.
  With `margins`, it has the system margin. It has no unit margin,
  because it is not an item of the list. An attitude mode without an
  entry adds nothing.

The run starts in `budgets.run.initial_mode`. A Mission Sequence step
(controller `power`, parameter `mode`) changes the mode at its time. The
attitude mode is the `fsw_mode`, the pointing mode of the operations plan
in force, or "sun" and "station" with comms pointing.

The run records `<spacecraft>.power.bus_load` [W] and
`<spacecraft>.power.mode`, the place of the mode in the section's list (0
is the first).

A mode that needs a placeholder has an unknown load. A run that can use
that mode does not start. The checks, the operations planner, the
thermal model and the firmware bench read the same numbers.

### Solar-array degradation (`degradation`)

`power.degradation` chooses how the efficiency of the panels falls with
the time in orbit (code: `engine/solar_degradation.py`). Every panel of a
spacecraft, its body panel and the cells of its arrays, degrades in the
same way:

    efficiency(t) = efficiency_BOL * F_UV * F_thermal * F(t)

- **`none`** (None, the default): no degradation, F = 1 and no one-off
  factor. This is what a run did before the app had the choice. A result
  changes only when a project chooses another model.
- **`yearly_rate`** (A yearly rate): F(t) = (1 - D)^t, with D the
  fraction lost each year (`degradation_per_year`).
  - The default, 2.7 %/yr, is NASA's expected maximum-power degradation of
    the ISS P6 silicon arrays in low Earth orbit (Kerslake and Gustafson,
    NASA/TM-2003-212513, 2003, p. 2).
  - Flight data to choose your own value from:

  | Array | Measured | Source |
  |---|---|---|
  | ISS P6, silicon, LEO | short-circuit current 0.2 to 0.5 %/yr (predicted 0.8 %/yr) | NASA/TM-2003-212513 |
  | Solar Maximum Mission, silicon, 574 km | 16 % in 5 years | NASA TM-86194 (1985) |
  | UoSAT-5, GaAs, 770 km Sun-synchronous | at most 1.5 % after one year | JPL Publication 96-9, p. 7-6 |
  | LIPS-III, GaAs, 1100 km, 63° | 2.2 to 4.5 %/yr (predicted about 1 %/yr) | JPL Publication 96-9, p. 7-5 |

- **`radiation_dose`**, Displacement damage dose (triple-junction cells):
  F(t) = 1 - C log10(1 + D_d t / D_x). This is the
  displacement-damage-dose fit of NRL and NASA (Walters et al.,
  NASA/CP-2007-214494, 2007, pp. 25-30, eq. 2).
  - **D_d** is the yearly proton-equivalent displacement damage dose of
    the orbit behind the cover glass of the cells, in MeV/g
    (`displacement_damage_dose_per_year_mev_g`). Use the
    displacement-damage-dose output of SPENVIS for the orbit.
    SpaceMissionStudio gives the flux of the
    [radiation belts](trapped-radiation.md) and the ionizing
    [dose behind a shield](radiation-dose.md). It does not give the
    displacement damage dose, so there is no default. The app refuses a
    run with this model and no dose.
  - **C = 0.199** and **D_x = 1.2e9 MeV/g** (`dose_fit_c`,
    `dose_fit_dx_mev_g`) are the paper's fit to Emcore ATJ and Spectrolab
    triple-junction cells (its Figures 7 and 8; D_x is the proton value).
    Other cells have their own values.
  - The logarithm is base 10. The paper does not say so. With the natural
    logarithm, its fits would fall below 0.5 at 1e10 MeV/g, off the
    figures they are drawn on (`tests/test_solar_degradation.py`).
- **F_UV = 0.98** and **F_thermal = 0.99** (`uv_darkening_factor`,
  `thermal_cycling_factor`) apply with each of the two models.
  - They are the ultraviolet-darkening and thermal-cycling factors of the
    Solar Maximum Mission array (T. Miller, NASA TM-86194, 1985, p. 11).
  - Its FEP cover adhesive had no ultraviolet filter. A cover with a
    filter can keep more (set 1).
- **t** is `years_in_orbit_at_start` plus the time flown, the earlier
  segments of a long run included.

A run with a model records `<spacecraft>.power.degradation_factor` (the
fraction kept, F_UV F_thermal F(t)) and the model in its provenance.

## Rules and parameters

Each rule is a named parameter: `link.<name>`, `data_handling.<name>` or
`power.<name>`.

- `spacemissionstudio assumptions --area link` lists the values in
  effect (and `--area data_handling`, `--area power`).
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `link.required_margin_db` | 0 | [dB] | The margin at which the link closes: the simulated downlink, the dashboard, the overview | SpaceMissionStudio's own choice |
| `link.pointing_loss_coeff_db` | 12 | [dB] | The "fixed" pattern's pointing loss per (angle / beamwidth)^2 | Parabolic main-lobe approximation (Wertz & Larson, *Space Mission Analysis and Design*, ch. 13) |
| `link.max_pointing_loss_db` | 30 | [dB] | The most pointing loss the "fixed" pattern gives | SpaceMissionStudio's own choice |
| `link.atmospheric_loss` | `none` | [-] | The atmospheric gases' attenuation: `none` or `itu_r_p676` (above) | SpaceMissionStudio's own choice |
| `link.surface_pressure_hpa` | 1013.25 | [hPa] | P_s at every station, for `itu_r_p676` | ITU-R P.676-13 Annex 1, its "Standard" atmosphere (ITU-R P.835) |
| `link.surface_temperature_k` | 288.15 | [K] | T_s at every station, for `itu_r_p676` | The same |
| `link.surface_water_vapour_density_g_m3` | 7.5 | [g/m^3] | rho at every station, for `itu_r_p676` | The same |
| `data_handling.packet_size_bits` | 1 000 000 | [bit] | The transmitter's packet size | Basilisk's `examples/scenarioGroundDownlink.py` |
| `power.degradation` | `none` | [-] | The panels' degradation: `none`, `yearly_rate` or `radiation_dose` (above) | SpaceMissionStudio's own choice |
| `power.years_in_orbit_at_start` | 0 | [year] | The time in orbit when the run starts | SpaceMissionStudio's own choice |
| `power.degradation_per_year` | 0.027 | [-] | D, for `yearly_rate` | NASA/TM-2003-212513, p. 2 (ISS P6, expected) |
| `power.displacement_damage_dose_per_year_mev_g` | 0 (must be set) | [MeV/g] | D_d, for `radiation_dose` | The project's (SPENVIS) |
| `power.dose_fit_c` | 0.199 | [-] | C, for `radiation_dose` | Walters et al., NASA/CP-2007-214494, p. 29 |
| `power.dose_fit_dx_mev_g` | 1.2e9 | [MeV/g] | D_x, for `radiation_dose` | The same |
| `power.uv_darkening_factor` | 0.98 | [-] | F_UV, with a model | NASA TM-86194, p. 11 |
| `power.thermal_cycling_factor` | 0.99 | [-] | F_thermal, with a model | NASA TM-86194, p. 11 |
| `data_handling.explainer_pass_minutes` | 10 | [min] | The pass length of the explanation's "per pass" note | SpaceMissionStudio's own choice |

**Constants, not parameters:**

- c;
- k, rounded to -228.6 dBW/K/Hz (10 log10(1.380649e-23) = -228.599);
- Basilisk's solar flux and astronomical unit.

The solar flux and the AU are those of the one set, Basilisk's
([Physical constants](constants.md)). In the solar panel, they are inside
Basilisk's C++ module, which SpaceMissionStudio does not change.

**Scenario inputs, not parameters:** the values of the transmitter,
antenna, station, panel, battery and instruments are the scenario's own
values, saved in its file. The
[transparency audit](../transparency_audit.md), Appendix C, lists their
defaults.

## Assumptions

- **Link:** by default, free-space path loss and one lumped
  implementation loss only. With `atmospheric_loss: itu_r_p676`, also the
  attenuation of the gases, with these assumptions:
  - the same surface conditions at every station and at every time: no
    weather and no season;
  - the elevation is the geometric one, from the geodetic horizon. Annex 2
    asks for the apparent elevation, which refraction gives. The two are
    different by less than 0.2° above 5°.

  In both cases: no model of rain, cloud, fog, scintillation (ITU-R
  P.618, P.840) or polarisation. An attenuation table can hold such a
  loss, and an Eb/N0 row holds the gain of a code. The noise temperature
  does not change with elevation.
- **Data:** the instruments make data at a constant rate and are always
  on. There is no downlink schedule: the transmitter sends when the link
  closes, to any station in view.
- **Power:**
  - By default, a constant efficiency with no degradation (beginning of
    life equals end of life).
  - With a degradation model, every panel of a spacecraft degrades in the
    same way. The rate or the dose is constant over the years: no solar
    cycle, no change of orbit.
  - One panel normal, with no temperature effect or packing factor.
  - No depth-of-discharge limit on the battery.
- **Timing:** the power draw of the transmitter starts one step after it
  starts to send (the power sinks run before the battery).

## Checked against

`tests/test_data_handling.py`:

- the margin at each step equals the full link budget;
- the patch and table patterns give their gains and beamwidths;
- every generated bit is downlinked, lost or still on board;
- what the ledger counts as downlinked is what the transmitter sent.

`tests/test_gaseous_attenuation.py`:

- the specific attenuation and the slant path equal the ITU's validation
  examples;
- with `itu_r_p676`, the margin of a run is the default's margin less
  A_gas, at the elevation of each sample. This applies to the live gate
  and to the series after the run;
- only the ITU's Part 1 is installed and read; the app refuses a run
  without it before the run starts.

`tests/test_solar_degradation.py`:

- each model is its equation, with the project's values;
- the dose fit is base 10, as the paper's figures show;
- the panel power of a run is the default run's power times the factor,
  recorded;
- the segments of a long run count the time already flown;
- the dose model without a dose is refused.

## How each figure was computed

`engine.link_budget.link_budget_traces` gives each figure of the budget
its trace (`engine.trace`). It uses the values that the run and the
dashboard compute with:

- EIRP, the path loss, the pointing loss (for the pattern in use);
- with `atmospheric_loss: itu_r_p676`, the attenuation of the gases:
  - the elevation, frequency and surface conditions;
  - Part 1 with its SHA-256;
  - gamma_o, h_o, gamma_w and h_w on the way;
- with an attenuation table, its rows, their source and the elevation;
- the received power, the noise density, C/N0, Eb/N0 and the margin. With
  an Eb/N0 row, the margin names the row and its source;
- whether the link closes against `required_margin_db`.

Each input says where it came from:

- the field of `rf_link` or of the ground station;
- a parameter, at its value in effect;
- a constant;
- the range and the angle asked for.

`spacemissionstudio link-budget scenario.json` prints the budget at a
slant range:

- by default, the longest range of a pass, at the minimum elevation of
  the station, for a circular orbit at the semi-major axis:

      rho = sqrt(r^2 - (R cos(eps))^2) - R sin(eps),  R = R_E + h_station

- or the range given with `--range-km`, with `--pointing-deg` for the
  angle of the antenna off the station. With
  `atmospheric_loss: itu_r_p676`, `--range-km` needs `--elevation-deg`
  too.

Where to see the traces:

- `--explain` prints the traces, and `--out` writes them. Basilisk is not
  necessary.
- In the app, click **Show calculation** on **Results › Dashboard**. The
  **Trace** panel shows the same traces, the margin first, at the
  time cursor. The range, the pointing error and the elevation are then
  the run's values (`last run:`).
- `tests/test_trace.py` computes every figure again from its trace.

**The data totals** (`engine.data_budget`, `DataBudget.traces`):

- the data generated, downlinked and lost: each is the cumulative count
  of the ledger at its last sample;
- the data on board at the end: the total column of the memory at its
  last sample;
- whether the memory was full at some time (when some data was lost).

Each total names its series and its sample. `run --explain` prints them
after the headline figures.

**The power at the time cursor** (`engine.power_state`):

- The battery charge and the net power are Basilisk's (`simpleBattery`).
  The app reads them at the last sample at or before the cursor, or at
  the end of the run.
- The state of charge is SpaceMissionStudio's: `SOC = 100 * E / E_cap`,
  held to 0..100, with `E_cap` the scenario's `battery_capacity_wh`.
- The **Power** card of **Results › Dashboard** has **Show calculation**
  for them.

### How each power budget figure was computed

`analyses.power_budget.power_budget` gives each known figure of the
static power budget its trace (`PowerBudget.traces`), for each system
mode:

- **An item's effective power:** `P_eff = P_avg * d`, from its power
  mode in the system mode.
- **An item's power with its unit margin:** `P_m = P * (1 + p / 100)`,
  for the effective power and for the peak, with the margin of its
  maturity.
- **A subsystem's figures, a bus's load and load with the unit
  margins, a mode's totals:** the sum of the items or of the buses.
- **The load with the system margin:**
  `P_sys = P_um * (1 + p_sys / 100)`.
- **The power at the source:** `P_src = P / (eta * (1 - l))`, of the
  load and of the load with the margins.
- **The duty-cycle average:** `P = sum_k d_k * P_k` over the system
  modes.

An unknown figure has no trace: the findings say which number is
missing. Each input names its field of the `budgets` section or the
trace of another figure. `tests/test_power_budget_reference.py`
computes each figure again from its trace.

## Outputs and records

A run records, for each station and spacecraft:

- `link_margin_db`;
- with a data-handling chain or an antenna pattern, `link_closed` and the
  angle off boresight;
- the data series (`stored`, `data_generated`, `data_downlinked`,
  `data_lost`, `downlink_rate`);
- the charge and the net power of the battery.

**Results › Dashboard** shows the breakdown of the link budget at the time
cursor. It has a row for the atmospheric gases when `itu_r_p676` is
chosen.

`link-budget --out` writes one budget, with its traces, as JSON. With
`itu_r_p676`, it also writes the elevation, the model and the record of
Part 1.

With `itu_r_p676`, the `provenance.json` of a run records:

- the model (`models`);
- Part 1 (`data_files.itu_p676_part1`): its path, size, SHA-256 and the
  SHA-256 that it was installed with.

The `provenance.json` of a run holds `configuration`: each link and
data-handling parameter that the project changed, and the default that it
replaces.
