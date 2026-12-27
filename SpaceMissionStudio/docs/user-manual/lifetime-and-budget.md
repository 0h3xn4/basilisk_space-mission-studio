# Know when it comes down, and how much propellant it needs

Estimate the orbital lifetime of a satellite, plan a deorbit burn, and
make a delta-V and propellant budget.

Both use the atmosphere of the scenario and real space weather: the
observed record, then the NASA MSFC prediction.

## Orbital lifetime

1. Click **Orbit** on the navigation rail, then **Lifetime and disposal**
   in its list (or **Orbit › Lifetime and disposal**).
2. Choose the **Spacecraft**.
3. Click **Estimate lifetime**.
   You should see the re-entry date and whether the spacecraft meets two
   rules:
   - the **5-year rule** (ESA's Zero Debris approach, the FCC);
   - the **25-year guideline** (IADC).

![The End of Life page for template 22: re-entry in 2047 after 17.3 years, the 5-year rule not met and the 25-year guideline met, with the perigee and apogee decaying over time](../images/end_of_life_tab.png)

The estimate takes seconds. It agrees with full simulations to about
2 %. The **Drag coefficient** is 2.2 by default (the end-of-life value of
ESA AD10).

| Option | What it does |
|---|---|
| **From**: **End of last run** | Starts from the end of the last run, with the propellant that it left. The page lists what it takes from the run (put the pointer on a value to see its source). It warns when the scenario changed after the run |
| **Propellant at the start**: **Set to** | Uses another amount of propellant |
| **Deorbit burn**: **Lower perigee to** | Plans a deorbit burn with the orbit thruster. If the propellant is not sufficient, the page tells how low the perigee goes |
| **Show calculation** | Shows how each value was computed: the equation, the inputs with their units and sources, and the rule |
| **Export JSON...** | Writes the estimate with its inputs, the decay and the provenance, as `lifetime --out FILE.json` does |

Below the estimate, the group **Re-entry casualty (preliminary)** gives
a first casualty estimate from the 3D model of the spacecraft
([Re-entry casualty](model-analyses.md#re-entry-casualty-preliminary)).

The estimate uses the atmosphere model of the scenario. Template **42**
flies the tabular model (a fixed profile, with no solar cycle). Its "Try
changing" compares it with NRLMSISE-00.

On the command line:

```console
$ spacemissionstudio lifetime spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json
my-sat: re-entry 2047-04-09, 17.27 years from 2030-01-01
  5-year rule: not met
  25-year guideline: met
WARNING: space weather uses MSFC's prediction (dec2026f10-prd.txt), 50th percentile F10.7 and Ap
WARNING: past 2041-10 MSFC's last 132 months repeat (ESA AD10 Sec. 5.9)
```

The warnings are normal for a mission after the end of the observed
record. With newer space-weather data, the date can change by a day.
Add `--explain` to see how each value was computed.

### Lifetime against altitude

To compare altitudes, use the group **Lifetime against altitude** on the
same page:

1. Type the **Altitudes [km]**, separated by commas, for example
   `400, 450, 500, 550`. Leave the field empty for five altitudes around
   the altitude of the spacecraft, 50 km apart.
2. **Keep Sun-synchronous** sets the inclination again at each
   altitude, so that the orbit stays Sun-synchronous. It is on when the
   orbit is Sun-synchronous now.
3. Click **Sweep altitudes**. Each altitude takes a few seconds. Click
   the button again (it shows **Cancel**) to stop.
   You should see a table and a plot of the lifetime against the
   altitude. The table gives the inclination, the re-entry date, the
   lifetime and the two rules at each altitude. For template 22: 400 km, 2.68 years;
   550 km, 17.29 years.

   ![Lifetime against altitude for template 22 at 400, 450, 500 and 550 km, kept Sun-synchronous: the table with the inclination, re-entry date, lifetime and the two rules, and the plot of the lifetime against the altitude with the 5-year line](../images/lifetime_sweep.png)

The sweep uses the **Solar activity**, the **Drag coefficient** and the
**Look ahead** of the page. Each altitude starts from the start of the
scenario, without a deorbit burn. The altitude is the semi-major axis
less the equatorial radius of the Earth (6378.137 km). Pick a row and
press `Ctrl+Shift+I` to see how its lifetime was computed.

[`examples/altitude_lifetime_sweep.py`](../../examples/altitude_lifetime_sweep.py)
does the same sweep from Python, with the same numbers.

## Propellant budget

1. Open the spacecraft's **Orbit control and propulsion** page in the scenario
   tree. The inputs are its last group.
2. Set the inputs: the mission duration, the dry-mass margin, the tank
   capacity, the specific impulse and the injection errors.
3. Set the delta-V of each manoeuvre class: orbit acquisition, orbit
   control, formation keeping, collision avoidance, disposal.
4. For an ESA AD10 budget, open the **Environment** page. Set
   **Solar activity** to
   **Conservative: MSFC 95th percentile (AD10 operations)**.
5. Set the drag coefficient of the spacecraft to 3.0.
6. Run the mission, if possible for its full length.
   Template **45** flies 110 days at the 95th percentile, longer than
   the 104 days that one Basilisk run can hold. Its "Try changing"
   compares the 5th percentile.
7. Click **Orbit** on the navigation rail, then **Delta-V and propellant**
   in its list (or **Analyses › Budget**).
   After a run, the page lists the orbit control and formation keeping
   that the run flew, scaled to the mission. It warns when the scenario
   changed after the run.
8. Click **Compute budget**.
   You should see each contributor of each mission phase with its
   margin, and the total. Notes tell each value that departs from the
   guideline.

Without a run, the app estimates the orbit control of a LEO station
keeper from the drag on its orbit.

![The Budget page for template 18, estimated without a run: each contributor per mission phase, 696.6 m/s and 6.91 kg in all with the residual and loading uncertainty, with notes on the space weather used](../images/budget_tab.png)

| Button | What it does | Time |
|---|---|---|
| **Launch delays** | The budget for a launch 1 to 5 years late (a different part of the solar cycle), as AD10 asks | A minute or two |
| **Altitude trade** | The altitude that the tank permits, at the worst launch date, as AD10 asks | About ten minutes |
| **Show calculation** | How each row of the budget was computed | At once |
| **Copy as CSV** | Copies the table to the clipboard | At once |

On the command line:

```bash
spacemissionstudio budget scenario.json --run
spacemissionstudio budget scenario.json --launch-delays
spacemissionstudio budget scenario.json --altitudes 400,450,500
```

Each command takes `--out FILE.json`: the budget, or each case of a
sweep or a trade, with its provenance. `--explain` prints how each
number of the budget was computed.

## Radiation belts

**Orbit › Radiation belts** gives the flux of the trapped protons and
electrons along the last run (NASA's AP8 and AE8 maps). It is for the
Earth only.

1. Run the mission for at least one day. An orbit meets all the
   longitudes in about a day.
2. Click **Orbit** on the navigation rail, then **Radiation belts** in
   its list.
   You should see a world map, a chart and a table.
3. Choose the **Particle**, and the energy at **Above**.
   The map and the chart show the flux of all the particles above this
   energy. In a low orbit, the map shows the South Atlantic Anomaly.
4. Click in the chart to set the time cursor. The map marks the
   position of the spacecraft at that time.
5. Click **Save...** to write the record as JSON.
6. Click the tab **Dose** to see the dose behind an aluminium shield.
   Set **Aluminium** and **Mission**, or click in the chart to set the
   thickness. **Save dose...** writes its record.

   ![The tab Dose of the radiation belts for template 22: the dose of the protons behind 2 mm of aluminium in a year, the chart of the dose against the thickness and the table; the electrons are missing until their maps are downloaded](../images/radiation_dose.png)

| Choice | What it does |
|---|---|
| **Solar activity**: **Worst case** | Takes the map with more flux: solar minimum for protons, solar maximum for electrons |
| **Magnetic field**: **The maps' own** | Gives the right flux in low orbits. The South Atlantic Anomaly is where it was in 1960 or 1970 |
| **Magnetic field**: **The run's date** | Shows the anomaly where it is now, with too much flux in low orbits |

**Electrons** need a download. The licence of NASA's electron maps does
not let the app contain them. Click **Get electron maps...**: the app
shows the source and the licence, and asks. Without them, the page works
for protons.

The maps are averages, good to about a factor of 2.

**The dose is of the trapped particles only.** Solar particle events and
cosmic rays are not in it. Without the electron maps, the page gives the
dose of the protons and no total. Behind a thin shield, the electrons are
most of the dose in many orbits.

On the command line:

```bash
spacemissionstudio radiation-maps --fetch
spacemissionstudio radiation-belts scenario.json --out belts.json
spacemissionstudio radiation-dose scenario.json --shield 1 2 4 --years 5
```

The method and the limits are in
[Trapped radiation belts](../models/trapped-radiation.md) and
[Radiation dose behind a shield](../models/radiation-dose.md).

**More detail:** User Manual chapter 15,
[The delta-V and propellant budget](../../USER_MANUAL.md#the-delta-v-and-propellant-budget),
[The orbital lifetime](../../USER_MANUAL.md#the-orbital-lifetime) and
[The radiation belts](../../USER_MANUAL.md#the-radiation-belts).

---

**Next:** [Orbit keeping and formations](orbit-keeping-and-formations.md) ·
[Reference data](reference-data.md)
