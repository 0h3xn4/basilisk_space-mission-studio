# SpaceMissionStudio: Coordinate Systems Document (CSD)

DRD: ECSS-E-ST-10-09C Annex A
Document: SMS-CSD, issue 1 (draft), 2026-10-08. Remediation R14.

**Status:** draft, not reviewed (H01).

The frame definitions are those of `spacemissionstudio/engine/frames.py`.
That module writes them into every run's `provenance.json`, so a result
carries the definitions it was computed with. This document restates them
and adds the time scales, the parameterisations and the transformation
chains. If the two ever differ, the code is what ran, and this document is
wrong.

## Change record

What each version after 1.1.0 changed in the frames and the time scales.

| Version | Frame and time changes |
|---|---|
| 1.1.1 | Changes only the packaging. |
| 1.2.0, 1.3.0, 1.3.1 | Change only the GUI. |
| 2.0.0 | Computes the Earth's rotation angle of the pass predictions and the GEO elements with the leap seconds of the date, as the simulation already did. Takes the physical constants from one set, Basilisk's (`docs/changes.md`, 2026-10-30). |
| 2.1.0 | Adds analyses in the body frame. No frame or time conversion. |
| 2.1.1 | Fixes only the GUI and the IDM-CIC import. |
| 2.2.0 | Makes the CCSDS files that the command line already wrote and read available in the GUI. |
| 2.3.0 | Adds IDM-CIC values in the body frame and the Walker phasing generator. No frame or time conversion. |
| 2.4.0 | Adds device axes in the body frame from the model's shapes. On request, it moves the body frame's origin to the centre of gravity: a translation of every position from B, with its axes and every direction unchanged. No conversion either. |
| 2.5.0 | Adds thrusters in the body frame from the model's plume cones, and a JSON editor. No conversion either. |
| 2.6.0 | Adds a 3D view of the run in its inertial frame. The Earth is turned by the IERS Earth rotation angle for display only. No conversion of any result. |
| 2.7.0 | Shows the same view as a renderer: the Moon by a low-precision formula, the stars in J2000, and the ground track and the stations' lines of sight by the same angle, for display only. No conversion either. |
| 2.8.0 | Changes only the GUI. |
| 2.9.0 | Adds a thermal analysis. It turns the run's Sun and planet directions into the body frame by the attitude that the run recorded, as the model analyses do. No new frame or time conversion. |
| 2.10.0 | Adds an operations planner. Its geometry comes from the run's recorded frames. Without a run, it turns the Earth by ERFA's IAU 2006/2000A matrix `c2t06a`, with the IERS polar motion and UT1 - UTC when the files cover the horizon (about 13 m from the run's ITRF93 on the ground). It keeps UTC in its files and simulation time inside (`docs/developer/operations-planning-decisions.md` O-04, O-05). It writes OEM and AEM 2.0 in EME2000 with UTC epochs, the AEM's quaternions from EME2000 to the body frame, scalar last (O-20). |
| 2.11.0 | Adds an equipment list and a static power budget, with no frame or time at all. |
| 2.12.0 | Adds a 2D map of the ground tracks in geocentric latitude and longitude, from the run's positions and the Earth rotation that the 3D View already used. No new frame or time conversion. |
| 2.13.0, 2.13.1 | Change only the GUI. |
| 2.14.0 | Adds each Monte Carlo run's outcomes, requirements on them and one case run again, with the frames and times of a plain run. No new conversion. |
| 2.14.1, 2.14.2 | Change only the GUI. |
| 2.15.0 | Adds the Monte Carlo batch seed, node limits, statistics, sensitivity and report, with the frames and times of a plain run. No new conversion. |
| 2.16.0 | Adds the pointing error budget, which sums the values given, and the Monte Carlo density scale. No new frame or time conversion. |
| 2.17.0 | Adds the GUI's paths to the command line's comparison, reproduction, link budget and space-weather file, and templates 43 to 47, with the frames and times of a plain run. No new conversion. |
| 2.18.0 | Adds the operations form, and a gyroscope's angle error in the pointing budget, from the values given and the time between attitude fixes. No new frame or time conversion. |
| 2.19.0 | Adds sensor faults to the flight software's copies of the sensors, and Save As that copies a scenario's own files. No new frame or time conversion. |
| 2.20.0 | Adds the traces of the calculations, the lineage of each series and the trace of a plot point. The trace of an orbital element computes it again from the recorded position and velocity, with the Basilisk function of the run. No new frame or time conversion. |
| 2.21.0 | Adds the project file, the pointing errors measured from a run and the Trace panel's sources and export. The measured errors read the attitude error angle that a run records, at the run's own times. No new frame or time conversion. |
| 2.23.0 | Adds traces of the design checks, model analyses, re-entry, the operations plan's resources, the Budgets area, the thermal summary, the Monte Carlo statistics and the overview's tiles. They read values the tool already computed, in the frames and at the times of the run. No new frame or time conversion. |
| 2.22.0 | Adds the Monte Carlo errors of burns, thrusters and reaction wheels, the propellant load and an offset of the centre of mass, and the deep trace. A burn's direction error turns the commanded delta-V, and a thruster's misalignment turns its `thrDir_B`, about the two axes across the nominal direction. The offset of the centre of mass is added to the hub's `r_BcB_B`, in the body frame B. The deep trace runs the scenario again in the same frames and at the same times as the run. No new frame or time conversion. |
| 2.24.0 | Adds, for developers, the pipeline model with each module's class, rate, spacecraft and device, the build journal of the dynamics and the gravity, and the reader of module attributes and message payloads. The reader gives the units that Basilisk's C headers write; it converts no value. No new frame or time conversion. |
| 2.25.0 | Adds the pipeline of a run: the `pipeline` command, `pipeline.json` and Run › Pipeline, each module with its task's period [s] and rate [Hz]. The build journal and the module inspector give each value as the build sets it on the Basilisk attribute, with its unit; they convert no value. Explain's Simulation section gives the integration step and the recording interval in seconds, and each task's rate [Hz] and period [s]. No new frame or time conversion. |
| 2.26.0 | Corrects frames and times from the December 2026 audit. Compute RAAN for LTAN uses the mean Sun's right ascension in J2000 (EME2000), not the true Sun of date (SIM-03). Mean RAAN, argument of periapsis and true anomaly are wrapped to 0 to 360° (HF-09). The ground map and the 3D View's track use the run's Earth-fixed frame (SIM-12), and the Orbit page says that classical elements around another body are referred to Earth's J2000 equator (SIM-07). The eclipse, solar-panel, battery net-power and atmosphere-density series carry the time of the state they were computed from, one dynamics step before the tick (SIM-06). An event edge is midway between two samples (SIM-05). Exported CSV files name the frame EME2000 and give `time_s` as TDB seconds since t0, with t0 in UTC (HF-15); the frame is no longer called ECI. |
| 2.40.0 | The gravity model takes the planet's orientation at the time of each stage of a step, from the orientation and the rate that SPICE gives at the start of the step. Basilisk turns it, not the app (decision B213-12). The atmosphere models calculate the geodetic altitude and latitude from the two radii of WGS-84 themselves (B213-13). No new frame or time conversion. |
| 2.41.0 | The Sun for the eclipses of an imported orbit, and for a thermal case at a beta angle, is in J2000. Before, it was in the mean equator and equinox of the date (EV-7). The altitudes of the US Standard Atmosphere 1976 are geopotential, and the app turns them into heights above the surface with the standard's radius of 6356.766 km (EV-10). The planner gives the edge of each window at the time when the limit is reached, between two samples (EV-8). The central body's gravity constant is that of the planet without its moons, from JPL's DE440 (EV-3, EV-4). |

## 1 Introduction (A.2.1<1>)

This document defines the coordinate systems, transformations, units and
time scales that SpaceMissionStudio uses. ECSS-E-ST-10-09C requires them
for the tool's inputs, results and exchanged data.

It was prepared during the ECSS/CCSDS audit. Remediation R02 implemented
the frame and time layer, and R14 wrote this document. It applies to
versions 1.1.0 to 2.41.0 of the tool. The change record gives what each
later version changed in the frames and the time scales.

## 2 Applicable and reference documents (A.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | ECSS-E-ST-10-09C, Reference coordinate systems |
| AD2 | CCSDS 502.0-B-3, Orbit Data Messages (frame and time-system values) |
| RD1 | `spacemissionstudio/engine/frames.py`, `engine/time_system.py`, `engine/geodesy.py`, `engine/earth_orientation.py`, `engine/tle.py` |
| RD2 | NIMA TR8350.2, WGS-84 |
| RD3 | NAIF SPICE documentation: frames (J2000, ITRF93, IAU_EARTH), PCK and LSK kernels |
| RD4 | SOFA/ERFA library documentation (time scales, IAU 1976/1980 precession and nutation) |
| RD5 | Vallado, Crawford, Hujsak, Kelso: *Revisiting Spacetrack Report #3*, AIAA 2006-6753 (TEME) |
| RD6 | Basilisk 2.13.0 documentation: `hillFrame`, MRP conventions |
| RD7 | `compliance/phase3_log.md`: validation V-01 (time), V-02 (Earth frame), findings F-01, F-05, F-06 |

## 3 Conventions, notation and naming (A.2.1<3>)

**International conventions:**
- The inertial frame is EME2000 as realised by SPICE (J2000).
- The Earth-fixed frame is ITRF93 as realised by NAIF's IERS-based PCKs;
  without them it is the IAU_EARTH rotation model.
- Geodetic coordinates use WGS-84 (RD2).
- TLE states are in TEME (RD5).
- CCSDS values are as in AD2: `REF_FRAME` EME2000 or TEME;
  `TIME_SYSTEM` UTC.

**Naming and notation (Basilisk's convention, RD6):**
- Each coordinate system has a descriptive name and a one-letter
  mnemonic: N, P, B, H, L. TEME is the exception.
- A vector names its points and its frame. In `r_BN_N`, the position of
  point B relative to point N is expressed in N components.
- A direction cosine matrix `dcm_XY` takes Y components to X components:
  `v_X = dcm_XY v_Y`. The transformation is named "Y -> X".
- An attitude is a modified Rodrigues parameter set `sigma_XY`, the
  rotation from Y to X.
- All frames and rotations are right-handed. No left-handed rotation
  convention is used (AD1 5.4.8e).
- Attitudes are MRPs in the tool's inputs and results.
- Since 2.10.0 one exchanged file has quaternions: the CCSDS AEM 2.0
  that the operations planner writes and reads (`engine/ccsds_adm.py`,
  O-20). Its convention (AD1 5.4.8g) is the quaternion of the rotation
  from `REF_FRAME_A` (EME2000) to `REF_FRAME_B` (the body, `SC_BODY_1`),
  [BN], with the components `Q1 Q2 Q3 QC`, scalar last. The file says
  so in a comment line.
- The displays show a quaternion as Markley and Crassidis (2014) write
  it, for the same rotation [BN] (decision VAL-7). The order is q1, q2,
  q3 and the scalar part q4. The recorded series of a star tracker, its CSV file
  and the firmware interface have Basilisk's order: q0 to q3, scalar
  first.

**Transfer of coordinate data:**
- In results, every series carries its frame mnemonic in
  `provenance.json` (`series_frames`), and the frame definitions and named
  transformations alongside (`frames`, `transformations`).
- In CCSDS messages, frame and time system are stated in the message's
  `REF_FRAME` and `TIME_SYSTEM` keywords.
- In scenario files, inputs carry their frame in the field name or in the
  orbit type: `cartesian` is N, `tle` is TEME.

## 4 Units (A.2.1<4>)

| Quantity | Inside the engine and in results | In scenario inputs and the GUI |
|---|---|---|
| Length | m | km, where the field name says `_km` |
| Time | s | s, days (`_days`) |
| Angle | rad | deg (`_deg`) |
| Velocity | m/s | km/s (`_km_s`) |
| Mass, force, torque | kg, N, N·m | same |
| CCSDS messages | km, km/s, deg (AD2) | – |

The unit of every result series is in its CSV header (ICD-03). The unit of
every scenario field is in `ICD_scenario_fields.md`.

## 5 Time standards (A.2.1<5>)

| Scale | Use | Relationship |
|---|---|---|
| UTC | The scenario epoch (`epoch_utc`, ISO 8601); every calendar date shown; CCSDS epochs | – |
| TAI | Intermediate | TAI = UTC + ΔAT. ΔAT is the leap-second count: 37 s since 2017-01-01, the last leap second in both ERFA's table and `naif0012.tls`. Later leap seconds are not modelled. |
| TT | Intermediate | TT = TAI + 32.184 s |
| TDB | The simulation's time variable; SPICE ephemeris time (ET) | TDB = TT + (TDB − TT). The periodic term, below 1.7 ms, comes from ERFA `dtdb` at the geocentre. |
| UT1 | Earth rotation only | Contained in the Earth PCK (ITRF93); not used directly |

**Implementation:**
- The conversions use ERFA (`engine/time_system.py`), cross-checked
  against SPICE (`tests/test_time_system.py`).
- Each result's `time_s` is **TDB seconds since the scenario epoch**.
  `engine.time_system.elapsed_to_utc` converts it to UTC.
- Validation V-01 compared the tool with GMAT (RD7): TAI to 0.15 µs, TT to
  0.11 µs, TDB to 34 µs.
- GMAT evaluates the gravity field's time argument in TAI, the tool in TDB
  (finding F-05): about 0.1 m per day in LEO.

## 6 Overview of the coordinate systems (A.2.1<6>)

| Type (AD1 list) | Used | Frame |
|---|---|---|
| Inertial | yes | N: EME2000 (SPICE J2000), central-body centred |
| Orbital | yes | H: Hill frame of a spacecraft (radial, along-track, orbit normal) |
| Launcher | no | – |
| Satellite-fixed | yes | B: spacecraft body frame. Sensor and actuator axes are given in B. |
| Body-fixed rotating (planet) | yes | P: Earth-fixed (ITRF93, or IAU_EARTH without EOP files); IAU body-fixed frames for other central bodies |
| Topocentric | yes | L: ground-station frame (South-East-Zenith, WGS-84 geodetic horizon) |
| Test facility | no | – |
| Simulator | no separate frame | The simulation works in N, P, B, H and L |
| Processing or product | yes | TEME: SGP4 output, for TLE input only. Converted to N at the scenario epoch. |

**Theory between the systems:**
- **N → P (Earth), with EOP files:** the NAIF ITRF93 model. It has IAU
  1976 precession, IAU 1980 nutation with IERS corrections, true sidereal
  time from UT1, and polar motion.
- **N → P (Earth), without EOP files:** the IAU_EARTH rotation model of
  `pck00010.tpc`, which has no polar motion, no UT1 and no nutation. This
  gives about 160 m per day of position error at degree 20 in LEO (F-06),
  and the run warns about it.
- **N → P, other bodies:** the IAU rotation models.
- **TEME → N:** IAU 1976/1980 precession and nutation at the TLE's
  propagated epoch (equation of the equinoxes as in RD5).
- **SPICE J2000 and ICRF/GCRF:** taken as the same frame. The frame bias is
  about 23 mas, about 0.8 m in LEO. A CCSDS message in ICRF or GCRF is read
  as EME2000, with a note (decision D7).

## 7 Parameterisations (A.2.1<7>)

**Within a coordinate system:**

| Parameterisation | Frames | Definition |
|---|---|---|
| Cartesian position and velocity | N, P, B, H, L | Components along the frame's axes |
| Classical (osculating) orbital elements: a, e, i, Ω, ω, true or mean anomaly | N | Keplerian elements of the state with the central body's GM (Earth 398600.436 km³/s², D-07). Mean anomaly is converted by Kepler's equation. |
| TLE (SGP4 mean elements) | TEME | As in RD5; propagated by SGP4 to the scenario epoch |
| Geodetic latitude, longitude, altitude | P (Earth) | WGS-84: a = 6378137.0 m, 1/f = 298.257223563 (RD2). For other bodies, a sphere of the body's equatorial radius. |
| Azimuth, elevation | L | Elevation above the geodetic horizon; azimuth from North towards East |
| Along-track, radial, cross-track offsets | H | Relative position of a follower in the chief's Hill frame (formation design) |

**Within a transformation:**

| Parameterisation | Used for |
|---|---|
| Direction cosine matrix `dcm_XY` | N → P (from SPICE `pxform`), P → L, TEME → N |
| MRP `sigma_XY`, shadow set where \|σ\| is above 1 | N → B (the attitude Basilisk integrates); guidance attitudes |
| Angular rate `omega_XY_X` (rad/s) | B relative to N, in B |
| 3-2-1 Euler angles (z, y, x; deg) | Only the orientation of a 3D model's part relative to B (`ModelPartConfig.rotation_deg`: yaw about z, then pitch, then roll); the dynamics use the mass properties and facets derived from the model |

## 8 Transformation chains (A.2.1<8>)

**Top level:**

```
              TEME --(IAU 1976/1980, at the epoch; TLE input only)--+
                                                                    v
   DE430 ephemerides (Sun, Moon, planets) -----------------------> N  (EME2000 / SPICE J2000, TDB)
                                                                    |
              +---------------------------+-------------------------+
              |                           |                         |
              v                           v                         v
   P (ITRF93 or IAU_EARTH)        B (body; MRP sigma_BN)     H (Hill; from r_BN_N, v_BN_N)
              |
              v
   L (ground station; geodetic lat/lon, WGS-84)
```

**Constraints and measurements:**
- A ground station's L is fixed in P.
- Access is the elevation of the spacecraft in L above the station's mask.
- Simulated sensors measure in B: star tracker, coarse sun sensors,
  magnetometer, IMU.
- The gravity field acts in P.
- Drag uses the velocity relative to the atmosphere, which co-rotates
  with P.

**Lower-level chains:**

1. **Gravity in one step.**
   - N → P at the time of each stage of the step: Basilisk turns the
     SPICE orientation by its rate (F-01). For the Moon's and Mercury's
     fields, `engine/planet_rotation.py` turns P into the field's axes.
   - The field is evaluated in P, and the acceleration is rotated back to
     N.
2. **Atmosphere.**
   - The position r_BN_N is rotated by N → P (SPICE) to give the geodetic
     latitude and altitude (WGS-84).
   - Basilisk's models calculate them from the two radii of
     `geodesy.use_wgs84` (F-07). The density is the one at that point.
3. **Ground access.**
   - The site's geodetic coordinates give the site position in P, and
     `dcm_LP` gives the L axes.
   - The spacecraft position is rotated N → P, then transformed into L.
   - Elevation and azimuth are computed in L.
4. **TLE input.**
   - SGP4 gives the state in TEME at the scenario epoch, which is
     rotated TEME → N.
   - The result is the initial state in N.
5. **CCSDS export.**
   - The OEM or OPM state is taken in N (EME2000).
   - Epochs are converted TDB → UTC.

**Each system:**
- Every system above is drawn in the top-level chain.
- The axes of each are defined in section 9.

## 9 Detailed description of the coordinate systems (A.2.1<9>)

| Mnemonic | Name | Parent | Section |
|---|---|---|---|
| N | Inertial (EME2000 / SPICE J2000) | Root of the chain | 9.1 |
| P | Central body–fixed | N | 9.2 |
| B | Spacecraft body | N | 9.3 |
| H | Hill (orbit) | N | 9.4 |
| L | Topocentric (ground station) | P | 9.5 |
| TEME | True equator, mean equinox of date | N (converted at the scenario epoch) | 9.6 |

The parameterisations of each system and each transformation are those of
section 7.

### 9.1 N: Inertial (EME2000 / SPICE J2000)

| Item | Definition |
|---|---|
| Origin | Central body's centre of mass |
| Axes | Earth mean equator and equinox of J2000 |
| Epoch and time scale | J2000.0 = 2000-01-01T12:00:00 TT; ephemerides and propagation in TDB |
| Realisation | SPICE with DE430 |
| Parent and transformation | Root of the chain |
| Source | RD3 |

### 9.2 P: Central body–fixed

| Item | Definition |
|---|---|
| Origin | Central body's centre of mass |
| Axes | Earth: ITRF93 (with EOP files) or IAU_EARTH; z along the rotation pole, x towards the prime meridian. Other bodies: IAU body-fixed. |
| Epoch and time scale | Time dependent; TDB |
| Realisation | SPICE PCK (`engine/earth_orientation.py` for Earth) |
| Parent and transformation | N; `dcm_PN` from SPICE `pxform(J2000, P, ET)` each step |
| Source | RD3 |

### 9.3 B: Spacecraft body

| Item | Definition |
|---|---|
| Origin | Spacecraft body point B (Basilisk hub frame origin) |
| Axes | Fixed to the structure, as given by `inertia_kg_m2` and the device axes |
| Epoch and time scale | – |
| Realisation | Basilisk spacecraft state |
| Parent and transformation | N; MRP `sigma_BN`, integrated by Basilisk |
| Source | RD6 |

### 9.4 H: Hill (orbit)

| Item | Definition |
|---|---|
| Origin | Spacecraft |
| Axes | x radial out, z along the orbit normal, y completing the triad (along-track) |
| Epoch and time scale | Instantaneous |
| Realisation | Basilisk `hillFrame` convention |
| Parent and transformation | N; `dcm_HN` from r_BN_N and v_BN_N |
| Source | RD6 |

### 9.5 L: Topocentric (ground station)

| Item | Definition |
|---|---|
| Origin | Ground-station site, WGS-84 geodetic |
| Axes | South-East-Zenith; geodetic horizon |
| Epoch and time scale | Fixed in P |
| Realisation | `engine/geodesy.py` |
| Parent and transformation | P; `dcm_LP` from the site's geodetic latitude and longitude |
| Source | RD2 |

### 9.6 TEME: True equator, mean equinox of date

| Item | Definition |
|---|---|
| Origin | Earth's centre of mass |
| Axes | SGP4 output frame |
| Epoch and time scale | Of the TLE's propagated epoch; UTC |
| Realisation | `engine/tle.py` |
| Parent and transformation | Converted to N: Pᵀ Nᵀ R3(−Eq) at the scenario epoch |
| Source | RD5 |
