# Input and output formats

This page lists the files that SpaceMissionStudio reads and writes, and
the format of each file. Use it to agree on shared formats with other
tools. The full definitions are in the
[Interface Control Document](../../compliance/docs/ICD.md) (ICD); each
row names its ICD section.

## Conventions in all files

| Item | Convention |
|---|---|
| Units | SI. A CSV column name ends with its unit, for example `r_m` or `v_m_s`. A JSON key names its unit, for example `duration_days`. |
| Time in a file | UTC, ISO 8601, with `Z`, for example `2030-06-01T00:00:00Z`. |
| Time in a series CSV | `time_s`: TDB seconds since the scenario epoch (ICD-03). |
| Inertial frame | J2000 / EME2000. A CCSDS OMM made from a TLE uses TEME. |
| Spacecraft frame | The body frame B. The 3D model is in metres, with +z up. |
| Text | UTF-8. A CSV file uses a comma as separator and a point as decimal mark. |
| Versions | A scenario file has `schema_version` (now 8). A spacecraft's `budgets` section has its own `version` (now 3). Other JSON files have `format`. The app opens older files and migrates them. |
| Provenance | Each result file, or a `.provenance.json` file next to it, records the app version, the scenario's SHA-256 and the data files used. |

## Files the app reads (input)

| Data | Format | Standard or specification | ICD |
|---|---|---|---|
| Scenario (the complete mission) | JSON | The app's own schema, version 8; every field in the scenario field list | ICD-01 |
| Project configuration (named parameters) | YAML | The app's own; `format: 1` | ICD-01 |
| Orbit | CCSDS OPM, OMM or OEM (KVN text) | CCSDS 502.0-B-3 (version 3.0) | ICD-04 |
| Orbit | TLE | Two-line element set (SGP4) | ICD-04 |
| Spacecraft design model | IDM-CIC model (ZIP with `model.xml`) | IDM-CIC 3.4 and 3.5 (© CNES); read only | ICD-12 |
| 3D shape | Wavefront OBJ, optional MTL colours | OBJ; you give the unit (m, mm, cm or in) and the up axis | ICD-11 |
| Mass properties | JSON or CSV | The app's own: mass, centre of mass, inertia in SI units | ICD-11 |
| Operations targets | CSV or GeoJSON | GeoJSON (RFC 7946) points and polygons | Operations model |
| Space weather | CelesTrak SW-All (TXT or CSV); NASA MSFC tables | CelesTrak and MSFC formats | ICD-05 |
| Reference data | SPICE kernels (BSP, TLS, TPC, BPC) | NAIF SPICE | ICD-06 |
| Reproduction bundle | A folder with `bundle.json` | The app's own; `format: 1` | ICD-03 |

## Files the app writes (output)

| Data | Format | Standard or specification | ICD |
|---|---|---|---|
| Scenario | JSON | The app's own schema, version 8 | ICD-01 |
| Time series (orbit, attitude, power, link, and so on) | CSV, one file per series | Header `time_s`, then `<column>_<unit>`; 9 significant digits | ICD-03 |
| Run provenance | `provenance.json` | The app's own | ICD-03 |
| Events and mission output | CSV | The app's own | ICD-03 |
| Plots | PNG, SVG, CSV | | ICD-03 |
| Initial orbits | CCSDS OPM or OMM (KVN) | CCSDS 502.0-B-3 | ICD-04 |
| Trajectory (ephemeris) | CCSDS OEM (KVN), EME2000, UTC | CCSDS 502.0-B-3 | ICD-04 |
| Planned trajectory and attitude | CCSDS OEM; CCSDS AEM | CCSDS 502.0-B-3; CCSDS 504.0-B-2 (AEM 2.0) | Operations model |
| Pass schedule, activity timeline, command schedule, antenna pointing | CSV and JSON | The app's own; command terms after ECSS-E-ST-70-41C service 11 (planning products, not telecommands) | Operations model |
| Lifetime, propellant budget, link budget | JSON | The app's own; each figure with its equation, inputs and source | ICD-03 |
| Monte Carlo results | JSON and NPZ summary; report as JSON or Markdown; runs table as CSV | The app's own | ICD-03 |
| Run comparison | JSON | The app's own | ICD-03 |
| 3D shape | Wavefront OBJ, metres, +z up | OBJ | ICD-11 |
| Flight software | C project (CMake) with `manifest.json` | The app's own; Basilisk 2.12.0 C sources | ICD-09 |
| Software-in-the-loop link | Binary frames over a socket | The app's own contract (`SIL_CONTRACT.md`) | ICD-10 |
| Reproduction bundle | A folder with `bundle.json` and copies of the inputs | The app's own; `format: 1` | ICD-03 |

## Recommended formats for exchange with other tools

Use public standards where they exist. Use the app's own formats only
inside SpaceMissionStudio.

| Data to exchange | Recommended format | Notes |
|---|---|---|
| Orbit, initial state | CCSDS OPM (or OMM for a TLE) | KVN. The app reads version 3.0; it writes version 3.0. |
| Trajectory | CCSDS OEM | KVN, EME2000, UTC. GMAT R2026a reads only OEM version 1.0 with Lagrange interpolation (ICD-04). |
| Attitude | CCSDS AEM 2.0 | The app writes it for the planned attitude. It reads back only its own AEM files; it cannot import an attitude into a scenario. |
| Spacecraft design (equipment, masses, power modes) | IDM-CIC | The app reads it; it does not write it. |
| Geometry | Wavefront OBJ | Agree on the unit and the up axis; the file does not contain them. |
| Mass properties | The app's JSON or CSV (ICD-11) | SI units, body axes, from point B. |
| Time series | CSV with the unit in each column name | Agree on the time column: the app writes TDB seconds since the epoch. |
| Ground targets | GeoJSON or CSV | |

## Points to agree between the tools

- The time base of time series: TDB seconds since the epoch (the app
  now), or UTC.
- The CCSDS version for OEM: 3.0 (the app now), or 1.0 for GMAT.
- The CCSDS encoding: KVN (the app now), or XML. The app reads and writes
  KVN only.
- A format to send a spacecraft design back to other tools. The app reads
  IDM-CIC but cannot write it.
- The file names and the exchange method. Today the app writes one file
  per spacecraft, `<spacecraft name>.opm`, `.omm` or `.oem`, and has no
  network interface for exchange (ICD-04).
