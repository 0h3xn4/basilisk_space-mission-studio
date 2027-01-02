# Keep an orbit, fly a formation or a constellation

Hold the altitude or the GEO slot of a satellite, keep a spacecraft at a
set distance from another one, and build a Walker constellation.

The orbit keeping and the formations are groups on the spacecraft's
**Orbit control and propulsion** page. The two generators are
buttons under the **Spacecraft** list, and commands in
**Tools › Scenario**.

## The Orbit area

The **Orbit** area on the navigation rail (**Ctrl+Shift+2**) holds the
orbit work in one list:

| Page | What it holds |
|---|---|
| **Overview** | Each spacecraft's orbit, period, lifetime and delta-V |
| **Orbit** | The spacecraft's **Orbit** page, the same one as in the Scenario area |
| **Orbit design** | Finds an orbit by what it has to do ([Find an orbit](#find-an-orbit)) |
| **Constellations and formations** | The three generators |
| **Coverage** | How often the last run's spacecraft see each place on the Earth ([See what a constellation covers](#see-what-a-constellation-covers)) |
| **Orbit control and propulsion** | The spacecraft's page of that name, the same one as in the Scenario area |
| **Lifetime and disposal** | The lifetime, deorbit and re-entry estimates |
| **Delta-V and propellant** | The delta-V and propellant budget |
| **Radiation belts** | The trapped protons and electrons along the last run, and their dose behind a shield ([Radiation belts](lifetime-and-budget.md#radiation-belts)) |
| **Orbit knowledge** | How well ground stations or a GNSS receiver give the orbit, and how fast it is lost ([See how well the orbit can be known](#see-how-well-the-orbit-can-be-known)) |
| **TLE from a run** | The TLE closest to the last run, for tools that read nothing else ([Get a TLE from a run](orbit-files.md#get-a-tle-from-a-run)) |
| **Results** | The orbit and propellant plots, and the eclipses, burns and thruster firings of the run |

An edit on the **Orbit** or **Orbit control and propulsion** page is an
edit of the scenario. **Undo** takes it back, and the **Problems** panel
shows its problems. Choose the spacecraft at the top of the page.

## Find an orbit

**Orbit › Orbit design** finds an Earth orbit by what it has to do.

1. Open **Orbit › Orbit design** and choose the **Orbit**: a repeating
   ground track, Sun-synchronous, frozen, Molniya, Tundra or
   geostationary.
2. Set the fields. For a repeating ground track these are the shortest and
   the longest cycle, and the lowest and the highest altitude. Keep
   **Sun-synchronous** ticked, or clear it and type the inclination. Tick
   **Frozen** to hold the perigee too.
   You should see the orbits that fit, the shortest cycle first.
3. Click a row to see its ground track on the map.
4. Set where the orbit starts: the **Local time of the ascending node**,
   or a longitude.
5. Choose the **Spacecraft** and click **Use for spacecraft**.
   The orbit is now the initial orbit of the spacecraft. **Undo** takes it
   back.

On the command line, the same search is:

```bash
spacemissionstudio orbit-design repeat --cycle-days 1 16 --altitude-km 600 800 --frozen
```

Add `--scenario in.json --out out.json --pick 3 --ltan 10.5` to give the
third orbit of the list to a spacecraft.

The Sun, the Moon and drag move a real orbit away from its design. Orbit
control holds it. For a frozen orbit, set **Degree** of the gravity field
to 20 or more. The method and its accuracy are in
[Orbit design](../models/orbit-design.md).

## Hold a LEO altitude against drag

1. Open the spacecraft's **Orbit control and propulsion** page.
2. Tick **Station keeping (altitude maintenance, delta-V + fuel tracking)**.
3. Set **Target altitude [km]** and **Deadband below target [km]**.
   A reboost burn starts when the altitude is lower than the target by
   more than the deadband.
4. Set the thruster: **Reboost thrust [N]**, **Reboost thruster Isp [s]**,
   **Propellant available [kg]** and **Minimum thruster on-time [s]**.
5. On the **Mass and drag** page, check that **Enable atmospheric drag**
   is ticked.
   Without drag, the altitude may never leave the deadband.
   **Scenario › Overview** warns you.
6. Run the scenario.
   You should see each burn on the **Timeline**, with its delta-V.

Template **18** does this at 400 km.

## Hold a GEO slot

1. Tick **GEO station keeping (east-west and north-south boxes)**.
2. Set **Slot longitude (east) [deg]**,
   **Longitude box half-width [deg]** and **Inclination limit [deg]**.
3. Set the thruster: **Thrust [N]**, **Thruster Isp [s]** and
   **Propellant available [kg]**.

East-west burns hold the longitude. North-south burns at the nodes hold
the inclination. Template **03** holds 10 deg E within 0.05 deg.

## Keep a distance from another spacecraft (formation)

### With the generator

1. Under the **Spacecraft** list, click **Generate phasing formation...**
   (or **Tools › Scenario › Generate phasing formation...**).
2. Choose the **Chief (orbit source)**.
3. Choose a **Template (everything else)** for the follower.
4. Type a **New follower name**.
5. Set the offset: **Along-track (T) [km]**, and if necessary
   **Radial (R) [km]** and **Cross-track (N) [km]**.
6. Set the thruster, then click **OK**.
   The app adds the follower, with phasing keeping and its own station
   keeping.

When the gravity of the scenario includes J2 (**Degree/order** 2 or more
on the **Environment** page), the app places the follower by its *mean*
elements. It gets the mean semi-major axis of the chief, so it does not
drift away by itself. The follower's stored orbit is then osculating,
with a true anomaly. An example of the other case: with the
same osculating semi-major axis, a 50 km follower was at about 38 km
after a day. The controller paid for the difference.

### By hand

1. Open the follower's **Orbit control and propulsion** page.
2. Tick **Phasing keeping (constellation-wide, vs. a chief spacecraft)**.
3. Choose the **Chief spacecraft** and set the **Target separation**.
4. Choose a **Control law**:

   | Control law | Use it for |
   |---|---|
   | **Drift orbit (occasional burns)** (default) | Long missions, with the fewest burns. Template 05 holds 50 km within 5 km for 0.014 m/s in 90 days |
   | **Mean orbital elements (Basilisk meanOEFeedback)** | Holding tens of metres, at much more delta-V. Template 24 |
   | **Hill-frame PD (Basilisk hillFrameRelativeControl)** | Close formations of about 1 km, for short phases |

No control law fires in eclipse. **Scenario › Overview** draws the
formation. It warns when a law needs more thrust than the thruster has.

To hold a full relative orbit (also the radial and cross-track motion,
for example a passively safe helix), use an ROE formation:
[Fly a formation with relative orbital elements](roe-formation.md), and
template **29**.

## Build a constellation

1. Under the **Spacecraft** list, click
   **Generate Walker constellation...** (or
   **Tools › Scenario › Generate Walker constellation...**).
2. Choose the **Template spacecraft** to copy.
3. Set the pattern:

   | Field | What it sets |
   |---|---|
   | **Total satellites (T)** | The number of satellites |
   | **Number of planes (P)** | The number of orbit planes |
   | **Phasing factor (F)** | The phase between the planes |
   | **Altitude [km]**, **Inclination [deg]** | The orbit |
   | **Pattern** | delta: planes spread over 360 deg; star: over 180 deg |

4. Click **OK**.

Template **04** is a delta of 6 satellites in 2 planes.

The pattern is one of mean elements. When the gravity includes J2
(**Degree/order** 2 or more), the app converts the mean elements. Each
satellite starts from the osculating elements that they give. It stores
them with a true anomaly. Thus the satellites keep their spacing.

With
equal osculating elements instead, two satellites 90 deg apart at 550 km
and 53 deg came to about 76 deg in a day. With point-mass gravity, the
app stores the pattern as it is.

Templates **04** and **05** keep the elements that they were made with
(equal osculating elements). Generate them again to place them by mean
elements.

### Hold each plane's spacing

**Hold each plane's spacing** keeps the satellites in their slots. The
dialog offers it when the template spacecraft has station keeping,
because the phasing uses the same thruster and propellant.

- The first satellite of each plane (`sat-01-01`, `sat-02-01`, ...) is
  the chief of the plane. It keeps only its own station keeping.
- Each other satellite of the plane gets phasing keeping. It holds the
  distance of its slot ahead of the chief. Slot *k* of *S* holds
  *a* x *k* x 360/*S* deg of arc, with *a* the semi-major axis of the
  pattern.
- **Phasing control law** chooses how to hold the distance, as for one
  follower (above).
- A template that already has phasing keeping keeps its tolerances and
  windows. Only the chief, the distance and the law change.

It needs at least two satellites in each plane. With point-mass gravity,
it also needs a small eccentricity, such as 0.001: the controller cannot
measure the phase of an orbit that is exactly circular. The phasing
error of each follower then swings by about 2*e* rad over an orbit: the
gap between the true and the mean anomaly. It settles when the
controller's one-orbit smoothing has filled.

### From the command line

```bash
spacemissionstudio generate-constellation in.json --out walker.json \
    --total-satellites 12 --planes 3 --phasing-factor 1 --altitude-km 780 --inclination-deg 86.4
spacemissionstudio generate-constellation in.json --out walker.json \
    --total-satellites 12 --planes 3 --phasing-factor 1 --altitude-km 550 --inclination-deg 53 \
    --eccentricity 0.001 --phasing-keeping --phasing-control-law drift_orbit
spacemissionstudio generate-phasing-formation in.json --out formation.json \
    --chief chief-1 --follower-name follower-1 --along-track-km 50
```

## See what a constellation covers

1. Run the scenario.
2. Click **Orbit › Coverage**, and choose the **Spacecraft**.
3. Choose the **Field of view**. It can be everything above the
   elevation, a cone straight down, a payload, or a part of the 3D model.
   You should see the map, with the longest gap of each place.
4. In **Show**, choose another number, for example **Accesses**.
5. Click **Save CSV...** to keep the numbers of each place.

![Orbit › Coverage: the longest gap of each place for the six satellites of template 04](../images/coverage.png)

Navigation needs four spacecraft at the same time: set
**Spacecraft at once** to 4. For a camera that needs daylight, tick
**Sun at least**.

To see what your own instrument covers, add it on **Scenario › Payloads**
and run the scenario. Then choose it as the **Field of view**, for example
**camera (payload)**. The command does the same:

```bash
spacemissionstudio coverage walker.json --cone-deg 40 --sun-elevation-deg 10 --csv places.csv
spacemissionstudio coverage imager.json --payload camera --cell-deg 1
```

The method and its checks are in
[Coverage and revisit](../models/coverage.md).

## See how well the orbit can be known

A mission knows its orbit from measurements only.

1. Add your ground stations to the scenario, and run it.
2. Click **Orbit › Orbit knowledge**.
3. Give the noise of your station, or tick **GNSS position**.
4. Tick **Stop after** to see how fast the orbit is lost without tracking.
   You should see a line in the chart where the tracking stops.

![Orbit › Orbit knowledge: the run of template 22, tracked by one station and then predicted](../images/orbit_knowledge.png)

The numbers are three standard deviations. They are an estimate of what
is possible, and a real orbit determination is worse. The method, its
checks and its limits are in [Orbit knowledge](../models/orbit-knowledge.md).

## Thrust all the time

**Constant thrust (continuous, orbit-frame-relative)** fires a thruster
for the full run, in a fixed direction of the orbit frame. An example is
a low-thrust orbit raise. Set the **Frame**, the **Direction** and
the thruster. Its plots show the delta-V and the propellant that stays.
Template **40** raises an orbit against drag with a 1 mN electric
thruster, beside a twin without one.

**More detail:** User Manual chapter 13,
[Formation control laws](../../USER_MANUAL.md#formation-control-laws).

---

**Next:** [Lifetime and propellant budget](lifetime-and-budget.md) ·
[Attitude and hardware](attitude-and-hardware.md)
