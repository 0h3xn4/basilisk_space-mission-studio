# Fly a formation with relative orbital elements

Put a follower in a formation around a chief, set by relative orbital
elements (ROE). Make it passively safe, move it from one formation to
another, and hold it with impulsive burns or continuous thrust.

Template **29** does all of this. A follower starts 2 km behind its
chief and moves to a passively safe helix on day 1. The method is in
[the ROE formation model](../models/roe-formation.md).

## The six numbers

A formation is six numbers in metres: the semi-major axis of the chief
times each relative orbital element (quasi-nonsingular, after D'Amico).

| Element | What it does |
|---|---|
| a·δa | Relative semi-major axis. When it is not zero, the follower drifts along-track by about 3π × a·δa (9.4 ×) each orbit, backwards when a·δa is positive |
| a·δλ | Relative mean longitude: where along the track the centre of the follower's motion is; + is ahead of the chief |
| a·δex, a·δey | Eccentricity vector: the follower goes around its centre on an ellipse, with this half-size radially and twice it along-track |
| a·δix, a·δiy | Inclination vector: the cross-track motion, with this half-size |

The angle of each vector is its phase. Two vectors with the same phase
are parallel. Then the follower is never at the radial and cross-track
position of the chief at the same time. The orbits do not
cross, and an error in the along-track spacing cannot bring the two
together.

That is **passive safety**. The app shows it as the *closest
radial/cross-track approach*. Perpendicular vectors cross twice an orbit
(approach 0 m).

J2 turns the eccentricity vector slowly. When a·δix is not zero, J2 also
moves the inclination vector and the along-track offset. So a phase of
90 deg (a·δix = 0) costs the least to hold. In template 29, a phase of
0 deg costs about three times as much.

## The quick way: the generator

1. Under the **Spacecraft** list, click **Generate ROE formation...**
   (or **Tools › Scenario › Generate ROE Formation...**).
2. Choose the **Chief (orbit source)** and a
   **Template (everything else)**.
   The template must have station keeping: the formation fires that
   thruster and uses its tank.
3. Type a **New follower name** and choose a **Control law**.
4. Under **Specify as**, choose one:
   - **Passively safe formation**: set **Along-track [m]**,
     **Radial half-size [m]**, **Cross-track half-size [m]** and
     **Phase [deg]**;
   - **Relative orbital elements**: set the six numbers above.

   The dialog shows the closest radial/cross-track approach while you
   type.
5. Click **OK**.
   The app places the follower at the formation from the start. It adds
   the ROE to the mean elements of the chief. The J2 mapping of Basilisk
   changes them to osculating elements.

On the command line:

```bash
spacemissionstudio generate-roe-formation in.json --out helix.json \
    --chief chief-1 --follower-name follower-1 --safe 0,300,300
spacemissionstudio generate-roe-formation in.json --out roe.json \
    --chief chief-1 --follower-name follower-1 --roe 0,-2000,0,0,0,0 --control-law continuous
```

## By hand, and moving between formations

1. Open the follower's **Power / propulsion / link budget** page.
2. Tick **ROE formation (relative orbital elements)**.
3. Choose the **Chief spacecraft**.
4. Write the formations in **Targets**.
   Each row is a formation, held from its **Start [day]** to the start
   of the next row. The first row starts at day 0.
5. To add a helix, set **Passively safe:** below the table: the
   along-track offset, the half-sizes and the phase. Then click
   **Add safe formation**.
   The app adds a helix row one day after the last row. The line under
   it shows the closest approach of the selected row.

The follower's own orbit is where it starts. To start on the first
target, use the generator.

## The two control laws

| Control law | How it works | Template 29: 2 km behind to a 300 m helix |
|---|---|---|
| **Impulsive burns (planned with the J2 model)** (default) | When the mean ROE leave their **Tolerances [m]**, along-track burns set a·δa and the eccentricity vector, and a cross-track burn sets the inclination vector. A drift moves the along-track offset: a small a·δa, held for about the **Correction window [days]**, no more than **Max drift [m]**. The app plans the burns with the J2 state transition matrix and fires them only in sunlight. A burn in eclipse waits an orbit | On target 1.5 days after the switch, for 0.56 m/s. Then 0.026 m/s in 1.5 days to hold it within 13 m |
| **Continuous (Basilisk meanOEFeedback)** | The mean-element feedback of Basilisk, aimed at the elements of the ROE target. The app calculates them again each **Target refresh [s]**. It fires most of the time | On target 0.4 days after the switch, and within 3 m one day after it, for 1.85 m/s in 4 days |

Neither law fires in eclipse. Both fire the station-keeping thruster of
the follower. The station keeping of the follower itself never fires,
because the ROE controller already holds the relative semi-major axis,
the reboosts of the chief included.

## Differential drag

Two spacecraft with different drag (mass, area or drag coefficient) see
their relative semi-major axis decrease at a steady rate. Then the
along-track offset runs away faster and faster.

**Compensate differential drag** is ticked by default. It works with the
impulsive law only.

1. The guidance measures the decay from the mean ROE.
   It uses the last **Drag estimate window [days]**, after four orbits
   of data.
2. When the decay is large enough to matter, each small correction moves
   a·δa a little against the drag.
   "Large enough" means: it would move the along-track offset by more
   than half its tolerance over the **Correction window [days]**.
3. The offset then swings evenly about its target, within six tenths of
   its tolerance. The next correction comes when the swing ends.

The estimate comes from the measurements, not from an atmosphere model.
So it follows the real space weather and an area that changes with the
attitude.

A measurement used the two 400 kg satellites of template 05 at 550 km.
The follower has three times the drag area of the chief, so a·δa
decreases 3.5 m a day. It holds a 200 m helix 500 m behind for 3 days.

| | Compensated | Not compensated |
|---|---|---|
| Along-track error after half a day | At most 20.1 m: its 20 m tolerance, and the overshoot until the burn takes it back | Up to 26.7 m |
| Burns | 30 | 57 |
| Delta-V | 0.037 m/s | 0.044 m/s |

Twin spacecraft see a decay that is too small to compensate (less than
0.1 m a day). They fly as without the setting. **Scenario › Overview**
tells when the drag coefficient × area / dry mass of a follower is
different from that of its chief.

## Read the results

| Where | What it shows |
|---|---|
| `{follower}.roe_formation.roe` | The six mean ROE [m] that the controller measures |
| `.roe_error` | The same, minus the target |
| `.min_rn_separation` | The closest radial/cross-track approach [m] |
| `.state`, `.delta_v`, `.target_index` | The state of the guidance, the delta-V and the target in use |
| `.force` | The force of the continuous law |
| `.drag_da_rate` | With **Compensate differential drag**: the estimated decay of a·δa and the part that the guidance compensates [m/day]. Empty until there are four orbits of data; 0 compensated while the decay is too small to matter |
| **Timeline** | Each burn ("ROE burn (in-plane)", "ROE burn (out-of-plane)", "ROE control firing") and each drift |
| **Scenario › Overview** | The e/i-vector diagram, one colour for each target: the two vectors and the path around the chief in the radial/cross-track plane |

## Limits

- The chief must be near-circular (eccentricity up to 0.01) and not
  equatorial, around the Earth, with J2 in the gravity model (degree 2
  or more).
- One run of at most 100 days.
- Only the impulsive law compensates differential drag, as a steady
  decay. It corrects the changes in a day (day and night, solar activity)
  as errors, and all of the decay during a drift. The continuous law
  corrects the drag by feedback.
- A follower cannot have both an ROE formation and phasing keeping.

**More detail:** User Manual chapter 13,
[Formations in relative orbital elements](../../USER_MANUAL.md#formations-in-relative-orbital-elements).

---

**Next:** [Orbit keeping and formations](orbit-keeping-and-formations.md) ·
[Read the results](read-the-results.md)
