# Input and output formats

This page lists the files that SpaceMissionStudio reads and writes, and
the format of each file. Use it to agree on shared formats with other
tools. The full definitions are in the
[Interface Control Document](../../compliance/docs/ICD.md) (ICD); each
row names its ICD section.

## Conventions in all files

| Item | Convention |
|---|---|
| Units | SI in most files: m, m/s, s, kg, rad. Some derived series use deg, deg/s or dB; the column name gives the unit. A CCSDS message uses km, km/s and deg, as the standard requires. A JSON key names its unit, for example `duration_days`. |
| Column names in a series CSV | `<column>_<unit>`, with the unit text as the series records it: `x_m`, `x_m/s`, `i_rad` (the orbit-element angles are in rad), `e_-` (no unit). A series without a unit has no suffix. |
| Column names in other CSV files | The events CSV writes `<quantity>_<unit>` with `deg`, `m_s`, `percent`, `gbit`, `mag` or `degc` (for example `delta_v_m_s`). The operations CSV files write `_deg`, `_db`, `_s`, `_m` and `_m_s` (for example `range_rate_m_s`). |
| Time in a file | UTC. The written forms differ by file; see [UTC text in the files](#utc-text-in-the-files). |
| Time in a series CSV | `time_s`: TDB seconds since the scenario epoch, not UTC seconds (ICD-03). |
| Inertial frame | J2000 / EME2000. A CCSDS OMM made from a TLE uses TEME. |
| Spacecraft frame | The body frame B. The 3D model is in metres, with +z up. |
| Text | UTF-8. A CSV file uses a comma as separator, a point as decimal mark and a header row. |
| Comment lines in a series CSV | A series CSV that the app exports from a run starts with lines that begin with `# `: the series and its unit, `time_s: TDB seconds since t0; t0 = <epoch> UTC`, and the frame when the series has one (for example `frame: N = EME2000 (SPICE J2000), centred on earth`). The header row comes after them. A program that reads these files must skip the lines that start with `#`. `events.csv` has no comment lines. |
| Versions | A scenario file has `schema_version` (now 49). A spacecraft's `budgets` section has its own `version` (now 4), and so has its `thermal` section (up to 12). Other JSON files have `format`. The app opens older files and migrates them. |
| Provenance | Each result file, or a `.provenance.json` file next to it, records the app version, the scenario's SHA-256 and the data files used. |

### UTC text in the files

The app reads the scenario epoch (`epoch_utc`) as ISO 8601 text. It
converts a `Z` or an offset (for example `+02:00`) to UTC. It reads a
text without either as UTC.

The app writes UTC text in five forms:

| Files | Form | Example |
|---|---|---|
| CCSDS OPM, OMM, OEM and AEM | Microseconds, no `Z` | `2030-06-01T00:00:00.000000` |
| Operations products (CSV and JSON) | Milliseconds, with `Z` | `2030-06-01T00:00:00.000Z` |
| `passes.ics` | iCalendar UTC form, whole seconds | `20300601T000000Z` |
| Events CSV (`start_utc`, `end_utc`) | Milliseconds, a space between date and time, no `Z` | `2030-06-01 00:00:00.000` |
| Provenance records | ISO 8601 with `+00:00` | `2030-06-01T00:00:00+00:00` |

## Files the app reads (input)

| Data | Format | Standard or specification | ICD |
|---|---|---|---|
| Scenario (the complete mission) | JSON | The app's own schema, version 49; every field in the scenario field list | ICD-01 |
| Project configuration (named parameters) | YAML | The app's own; `format: 1` | ICD-01 |
| Orbit, initial state | CCSDS OPM (KVN text). The app uses only the state vector. | CCSDS 502.0-B-3 (version 3.0) | ICD-04 |
| Orbit, TLE-based | CCSDS OMM (KVN text) with `MEAN_ELEMENT_THEORY` `SGP4`, `SGP` or `SGP/SGP4`; `EARTH`, `TEME`, `UTC`. The app converts it to the two TLE lines. Earth scenarios only. | CCSDS 502.0-B-3 (version 3.0) | ICD-04 |
| Orbit, TLE | The two lines in the scenario (`tle_line1`, `tle_line2`), typed or pasted. There is no TLE file reader. | Two-line element set (SGP4) | ICD-01 |
| Orbit files, check only | CCSDS OPM, OMM and OEM (KVN text). The app checks an OEM, and an OMM of another theory (for example `SGP4-XP`), but does not import them into a scenario. **File › Open ephemeris as run...** shows an OEM as a run. | CCSDS 502.0-B-3 (version 3.0) | ICD-04 |
| Spacecraft design model | IDM-CIC model (ZIP with `model.xml`) | IDM-CIC 3.4 and 3.5 (© CNES); read only | ICD-12 |
| Flight software interfaces | JSON (`icd.json`); XTCE XML (`icd.xtce.xml`), one CCSDS space packet for each message | The app's own; XTCE 1.2 (CCSDS 660.0-B-2); CCSDS 133.0-B | ICD-09 |
| 3D shape | Wavefront OBJ (optional MTL colours), STL, glTF 2.0 (`.gltf`, `.glb`), STEP (with the optional STEP reader), Nastran bulk data (`.bdf`, `.nas`; shell elements) | You give the unit (m, mm, cm or in) of an OBJ, STL or Nastran file, and the up axis. A glTF or STEP file is always read in metres | ICD-11 |
| Mass properties | JSON or CSV | The app's own: mass, centre of mass, inertia in SI units | ICD-11 |
| Operations targets | CSV or GeoJSON | GeoJSON (RFC 7946) points and polygons | Operations model |
| Space weather | CelesTrak SW-All (TXT or CSV); NASA MSFC tables | CelesTrak and MSFC formats | ICD-05 |
| Reference data | SPICE kernels (BSP, TLS, TPC, BPC) | NAIF SPICE | ICD-06 |
| Reproduction bundle | A folder with `bundle.json` | The app's own; `format: 1` | ICD-03 |
| Project file | `.smsproj` (ZIP) | The app's own; `manifest.json` with `schema_version` 1 | ICD-01 |
| Ephemeris to show as a run | CCSDS OEM (KVN text) | CCSDS 502.0-B-3 (version 3.0) | ICD-04 |

## Files the app writes (output)

| Data | Format | Standard or specification | ICD |
|---|---|---|---|
| Scenario | JSON | The app's own schema, version 49 | ICD-01 |
| Project file | `.smsproj`: a ZIP with the scenarios of a folder, their files and, on request, the last runs | The app's own; `manifest.json` with `schema_version` 1 | ICD-01 |
| Scenario as a script | Python (`.py`) for the app's API | The app's own | ICD-03 |
| Time series (orbit, attitude, power, link, and so on) | CSV, one file per series | `# ` comment lines (series, unit, time scale, t0, frame), then the header `time_s`, `<column>_<unit>`; 9 significant digits | ICD-03 |
| Run provenance | `provenance.json` | The app's own | ICD-03 |
| Events and mission output | CSV | The app's own | ICD-03 |
| Plots | PNG, SVG, CSV | | ICD-03 |
| Initial orbits | CCSDS OPM (KVN, EME2000, UTC), one for each spacecraft. A TLE spacecraft gets a TLE-based OMM (TEME, UTC, `MEAN_ELEMENT_THEORY` `SGP4` only). The OPM has the osculating Keplerian elements and `GM` for an Earth orbit only. | CCSDS 502.0-B-3 | ICD-04 |
| TLE that stays close to a run | The two lines (`make-tle`) | Two-line element set (SGP4) | ICD-04 |
| Trajectory (ephemeris) | CCSDS OEM (KVN), EME2000, UTC. `INTERPOLATION` `HERMITE` (default) or `LAGRANGE`, degree 7. A segment of fewer than 4 states has no `INTERPOLATION`. A Lagrange segment of 4 to 7 states does not conform, and the export fails. A new segment starts at each impulsive burn, so no interpolation runs across a velocity jump. | CCSDS 502.0-B-3 | ICD-04 |
| Planned trajectory and attitude | CCSDS OEM (Lagrange, degree 7); CCSDS AEM | CCSDS 502.0-B-3; CCSDS 504.0-B-2 (AEM 2.0) | Operations model |
| Pass schedule, activity timeline, command schedule, antenna pointing | CSV and JSON; the pass schedule also as iCalendar. `pointing.csv` has `azimuth_deg`, `elevation_deg`, `range_m` and `range_rate_m_s`. | The app's own; iCalendar (RFC 5545); command terms after ECSS-E-ST-70-41C service 11 (planning products, not telecommands) | Operations model |
| Lifetime, propellant budget, link budget | JSON | The app's own; each figure with its equation, inputs and source | ICD-03 |
| Monte Carlo results | JSON and NPZ summary; report as JSON or Markdown; runs table as CSV | The app's own | ICD-03 |
| Run comparison | JSON | The app's own | ICD-03 |
| 3D shape | Wavefront OBJ (metres, +z up); glTF 2.0, also for STK | OBJ; glTF 2.0 | ICD-11 |
| 3D View | PNG, one image or numbered frames | | - |
| Flight software | C project (CMake) with `manifest.json` | The app's own; Basilisk 2.13.0 C sources | ICD-09 |
| Ground link | CCSDS space packets over TCP or UDP; an XTCE database; files for Yamcs and AIT-Core | CCSDS 133.0-B; XTCE 1.2 | ICD-13 |
| NASA cFS | Messages on the Software Bus; C headers, tables and an XTCE database | cFS message headers; XTCE 1.2 | ICD-14 |
| Software-in-the-loop link | Binary frames over a socket | The app's own contract (`SIL_CONTRACT.md`) | ICD-10 |
| Reproduction bundle | A folder with `bundle.json` and copies of the inputs | The app's own; `format: 1` | ICD-03 |

## Recommended formats for exchange with other tools

Use public standards where they exist. Use the app's own formats only
inside SpaceMissionStudio.

| Data to exchange | Recommended format | Notes |
|---|---|---|
| Orbit, initial state | CCSDS OPM (or a TLE-based OMM for a TLE) | KVN. The app reads version 3.0; it writes version 3.0. It writes an OMM with `SGP4` only. |
| TLE | A TLE-based OMM, or the two lines | The app has no TLE file reader. Paste the two lines into the scenario, or import the OMM. It writes the two lines for a run (**Orbit › TLE from a run**). |
| Trajectory | CCSDS OEM | KVN, EME2000, UTC. For Lagrange interpolation, keep at least 8 states in each segment. The release GMAT R2026a reads only OEM version 1.0 with Lagrange interpolation (ICD-04); newer GMAT source code also takes version 2.0. |
| Attitude | CCSDS AEM 2.0 | The app writes it for the planned attitude only. For the attitude of a run, use the `<spacecraft>.attitude_sigma_BN` series CSV (MRP). The app reads back only its own AEM files; it cannot import an attitude into a scenario. |
| Spacecraft design (equipment, masses, power modes) | IDM-CIC | The app reads it; it does not write it. |
| Geometry | Wavefront OBJ, or glTF (always in metres) | For OBJ: agree on the unit and the up axis; the file does not contain them. |
| Mass properties | The app's JSON or CSV (ICD-11) | SI units, body axes, from point B. |
| Time series | CSV with the unit in each column name | Agree on the time column: the app writes TDB seconds since the epoch. Agree on the unit text: the app writes `x_m/s`, not `x_m_s`. The other tool must skip the `#` comment lines at the top. |
| Ground targets | GeoJSON or CSV | |

## Points to agree between the tools

- The time base of time series: TDB seconds since the epoch (the app
  now), or UTC.
- The UTC text form. The app writes five forms (see
  [UTC text in the files](#utc-text-in-the-files)). Agree on one form for
  each file type.
- The CCSDS version for OEM: 3.0 (the app now), or 1.0 for a tool that
  reads only version 1.0.
- The OEM interpolation and the number of states. The app writes
  `HERMITE` or `LAGRANGE`, degree 7, and no `INTERPOLATION` for fewer
  than 4 states.
- The CCSDS encoding: KVN (the app now), or XML. The app reads and writes
  KVN only.
- A format to send a spacecraft design back to other tools. The app reads
  IDM-CIC but cannot write it.
- The file names and the exchange method. Today the app writes one file
  for each spacecraft, `<spacecraft name>.opm`, `.omm`, `.oem` or `.aem`,
  and has no network interface for exchange (ICD-04).
