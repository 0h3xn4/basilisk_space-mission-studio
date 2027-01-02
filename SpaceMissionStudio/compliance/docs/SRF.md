# SpaceMissionStudio: Software Reuse File (SRF)

DRD: ECSS-E-ST-40C Annex N
Document: SMS-SRF, issue 1 (draft), 2026-10-08. Remediation R14.

**Status:** draft, written by the supplier.
- The decisions in section 6 are the user's (decision D5: qualify
  Basilisk, pin it and check it at start-up). On 2026-12-27 the user
  decided to go from 2.12.0 to 2.13.0 (decision B213-1).
- The user accepted the reused software and its licences as listed, and
  left the export status open (decision 13, 2026-10-08; section 6). The
  acceptance is recorded, not signed.
- Where this file says "not assessed", the information was not available
  to the audit. That is a gap, not a finding that the item is absent.

## 1 Introduction (N.2.1<1>)

SpaceMissionStudio is built on existing software, Basilisk above all.
ECSS-E-ST-40C 5.4.3.7a and ECSS-Q-ST-80C 6.2.7 require reused software to
be analysed and documented. This SRF does that for every software item the
tool reuses, and for the reused data. With it, the customer can decide
whether the reuse is acceptable for a category C tool.

## 2 Applicable and reference documents (N.2.1<2>)

| Ref. | Document |
|---|---|
| AD1 | ECSS-E-ST-40C Rev.1, 5.4.3.7 and Annex N |
| AD2 | ECSS-Q-ST-80C Rev.2, 6.2.7 (reuse of existing software) |
| RD1 | `spacemissionstudio/dependencies.py`: the qualified Basilisk version and the start-up check |
| RD2 | `compliance/phase3_log.md`: validation V-01 to V-08, findings F-01 to F-08 |
| RD3 | `compliance/deviations.md`: D-02 to D-07 (gaps in the reused models) |
| RD4 | Basilisk documentation, `https://avslab.github.io/basilisk/`; source `https://github.com/AVSLab/basilisk` |
| RD5 | PyPI release records of each package (section 9) |

## 3 Terms, definitions and abbreviated terms (N.2.1<3>)

| Term | Meaning |
|---|---|
| Reused software | Software not developed for this tool and used unmodified: Basilisk, the Python packages of section 4 |
| Workaround | Code in the tool that corrects a reused item's behaviour from outside, without modifying it |
| PyPI | The Python Package Index, from which the reused packages are installed |
| ERFA | Essential Routines for Fundamental Astronomy, the open copy of SOFA |
| FSW | Flight software |
| GMAT | NASA's General Mission Analysis Tool |
| PCK | SPICE planetary constants kernel |
| SOFA | IAU Standards of Fundamental Astronomy |
| SWIG | The Simplified Wrapper and Interface Generator, which makes Basilisk's Python bindings |

## 4 Presentation of the software intended for reuse (N.2.1<4>)

This section gives the information of N.2.1<4>b for each reused item:
- the software items (4.1);
- the Basilisk modules used (4.2);
- the reused data (4.3);
- the conditions of use (4.4).

### 4.1 Software items

| Item | Version | Licence | Developer |
|---|---|---|---|
| **Basilisk** (PyPI `bsk`) | 2.13.0 (pinned; checked at start-up) | ISC | AVS Lab, University of Colorado Boulder |
| numpy | ≥ 1.24.4 (2.4.6 tested) | BSD-3-Clause (with 0BSD, MIT, Zlib, CC0 parts) | NumPy developers |
| sgp4 | ≥ 2.20 (2.25 tested) | MIT | Brandon Rhodes, after Vallado et al. |
| pyerfa | ≥ 2.0.1 (2.0.1.5 tested) | BSD-3-Clause | Astropy project |
| PyYAML | ≥ 6.0 | MIT | Kirill Simonov and the YAML project |
| PySide6 | ≥ 6.6 (6.11.2 tested) | LGPL-3.0-only, GPL-2.0-only or GPL-3.0 | The Qt Company |
| plotly | ≥ 5.0 (7.1.0 tested) | MIT | Plotly, Inc. |
| Basilisk's own dependencies | as resolved by pip | open-source licences, not reviewed one by one | various |

What the tool uses of each item, and where it runs:

| Item | Main features used | Language | Execution environment |
|---|---|---|---|
| **Basilisk** (PyPI `bsk`) | Simulation framework: process, task and message architecture; the dynamics, environment, sensor, actuator and FSW modules listed below | C, C++ with SWIG Python bindings; Python utilities | Linux, Windows, macOS; Python ≥ 3.9 (abi3 wheels) |
| numpy | Arrays and linear algebra | Python, C | Python |
| sgp4 | SGP4/SDP4 propagation of TLEs | Python, C++ | Python |
| pyerfa | ERFA (SOFA-derived) time scales and precession and nutation | Python, C | Python |
| PyYAML | Project configuration files | Python, C | Python |
| PySide6 | Qt 6 GUI. The C++ parts of the installers also use Qt. Qt WebEngine shows the plots and the 3D views of an installation from source | C++, Python bindings | Python; a display |
| plotly | The plots of an installation from source, and the plot files | Python, JavaScript | Python; Qt WebEngine |
| Basilisk's own dependencies | Installed with `bsk`: bokeh, colorama, matplotlib, pandas, pillow, pooch, protobuf, requests, tqdm. The tool does not import them directly. | – | – |

The installers also carry other software, for example a C compiler (zig).
An installation from source draws its 3D View with three.js.
[docs/sources.md](../../docs/sources.md) lists everything that the app uses,
with its licence, and `THIRD_PARTY_NOTICES` has the texts.

### 4.2 Basilisk modules used

The tool uses these Basilisk modules (from its imports):

| Package | Modules |
|---|---|
| `architecture` | `messaging`, `sysModel` |
| `simulation` | `spacecraft`, `svIntegrators`, `GravityGradientEffector`, `dragDynamicEffector`, `facetDragDynamicEffector`, `facetSRPDynamicEffector`, `radiationPressure`, `extForceTorque`, `thrusterDynamicEffector`, `reactionWheelStateEffector`, `hingedRigidBodyStateEffector`, `MtbEffector`, `fuelTank`, `msisAtmosphere`, `exponentialAtmosphere`, `zeroWindModel`, `spaceWeatherData`, `magneticFieldWMM`, `eclipse`, `ephemerisConverter`, `groundLocation`, `simpleNav`, `starTracker`, `imuSensor`, `coarseSunSensor`, `magnetometer`, `sensorThermal`, `motorThermal`, `tempMeasurement`, `simpleSolarPanel`, `simpleBattery`, `simplePowerSink`, `simpleInstrument`, `partitionedStorageUnit`, `spaceToGroundTransmitter` |
| `fswAlgorithms` | `inertial3D`, `hillPoint`, `velocityPoint`, `sunSafePoint`, `locationPointing`, `attTrackingError`, `mrpFeedback`, `rwMotorTorque`, `cssWlsEst`, `tamComm`, `thrForceMapping`, `thrFiringSchmitt`, `thrMomentumManagement`, `thrMomentumDumping`, `eulerRotation`, `mrpRotation`, `attRefCorrection`, `mrpPD`, `mrpSteering`, `prvSteering`, `rateServoFullNonlinear`, `lowPassFilterTorqueCommand`, `lambertPlanner`, `lambertSolver`, `lambertValidator`, `meanOEFeedback`, `hillFrameRelativeControl` |
| `utilities` | `SimulationBaseClass`, `macros`, `orbitalMotion`, `RigidBodyKinematics`, `simIncludeGravBody` (gravity bodies and the SPICE interface), `simIncludeRW`, `simIncludeThruster`, `simSetPlanetEnvironment`, `simHelpers`, the Monte Carlo `Controller` and dispersions, `DataFile`, `get_path` |

The flight-software export (SRS-F-18) also redistributes Basilisk C
sources:
- **What:** the include closure of the 22 `fswAlgorithms` C modules
  above that can be exported. It includes the architecture utilities,
  payload headers and C message templates that they need: 89 files and
  Basilisk's `LICENSE`.
- **A changed module:** `rodMomentumManagement` in
  `spacemissionstudio/fsw_export/app_modules` is a changed version of
  Basilisk's `mtbMomentumManagement` (ISC, decision ROD-1). Its files have
  Basilisk's notice and say that they are changed.
- **From where:** copied unchanged from the 2.13.0 revision
  (`c6470606cb74641eeec80c9bd4dae344cdaa9fd6`) into
  `spacemissionstudio/fsw_export/basilisk_fsw_sources.zip`.
- **Check:** the git blob hash of every file is listed in
  `basilisk_fsw_sources.json` and checked on every read
  (`tests/test_fsw_vendored_sources.py`).
- **Export:** each export carries the files it needs, still unchanged,
  with the ISC licence.

### 4.3 Reused data

These data files are reused through Basilisk or by the tool:

| Data | Source | Used for |
|---|---|---|
| DE430 ephemerides, `naif0012.tls`, `pck00010.tpc`, `de-403-masses.tpc` | NAIF, via Basilisk's data fetcher | Planet positions, time, rotation models, GM values (D-07) |
| GGM03S gravity field | University of Texas CSR, shipped with Basilisk | Spherical harmonics |
| GRGM900C and MGNP180U gravity fields | NASA GSFC and JPL, from GMAT (Apache-2.0), in `data/gravity` | Spherical harmonics of the Moon and Venus |
| HgM008 gravity field and JUP365 zonal terms | NASA GSFC, from the Planetary Data System; JPL, from NAIF; in `data/gravity` | Spherical harmonics of Mercury and Jupiter |
| JRM33 dipole | Connerney et al. 2022 | Jupiter's magnetic field |
| NRLMSISE-00 | US Naval Research Laboratory, implemented in Basilisk | Atmospheric density |
| WMM2025 coefficients | NOAA NCEI and BGS, shipped with Basilisk | Magnetic field (D-04) |
| IERS-based Earth PCKs | NAIF, downloaded only on the user's consent | ITRF93 Earth orientation |
| Space weather | CelesTrak SW-All (bundled); NASA MSFC solar-activity predictions (bundled) | Real solar and geomagnetic activity (D-01) |

### 4.4 Further information

- **Industrial property and exportability:** every item is open source and
  published. No item has been classified for export control by the
  audit or by the user; the user left it open (decision 13, H07).
- **Warranty and maintenance:** all items are provided "as is" without
  warranty (their licences). Maintenance is by the developers' public
  projects.
- **Installation and training:** installed with pip from PyPI (and by the
  tool's installers, SRS-DEL-01). No training is provided.
- **Problem reporting:** through each project's public issue tracker; for
  Basilisk, GitHub issues of AVSLab/basilisk.

## 5 Compatibility of existing software with project requirements (N.2.1<5>)

**Requirements implemented through reuse:**
- Orbit and attitude dynamics, integration and gravity (SRS-F-03), with
  the planet turned by Basilisk inside a step (SRS-F-04).
- Atmosphere, SRP and magnetic field (SRS-F-03).
- Sensors, actuators and FSW (SRS-F-09).
- Ground-station access geometry (SRS-F-08).
- Lambert solution (SRS-F-11).
- Time scales (pyerfa; SRS-F-07).
- SGP4 (sgp4; SRS-F-02).
- The GUI (PySide6, plotly; SRS-F-15).

**Availability and quality status of the information (Basilisk):**

| Information (N.2.1<5>b) | Status for Basilisk 2.13.0 |
|---|---|
| 1 Software requirements documentation | No ECSS SRS. Each module's documentation (RD4) states its purpose, inputs, outputs, assumptions and limitations. |
| 2 Architectural and detailed design documentation | Architecture and module documentation online (RD4), generated from the source with Doxygen and Sphinx; no ECSS SDD |
| 3 Traceability between system requirements, software requirements, design and code | None published |
| 4 Software requirements, design and code | The code is public (RD4) |
| 5 Unit tests documentation and coverage | Each module has unit tests in the source repository (pytest). The wheel ships only some of them (`utilities/tests`). The NRLMSISE-00 and WMM2025 tests were run against the pinned release (V-07). Coverage not assessed. |
| 6 Integration tests documentation and coverage | Scenario tests in the source repository; coverage not assessed |
| 7 Validation documentation and coverage | The validation of the models the tool uses was done by the tool, against GMAT R2026a, IERS and SOFA (RD2, V-01 to V-08). Basilisk's own validation publications were not assessed. |
| 8 Verification reports | Not published as such |
| 9 Problem reports | GitHub issues; not reviewed for the modules used |
| 10 Configuration and operating history | Release history on GitHub and PyPI; the tool uses one release (section 9) |

**Quality level against the project's requirements (category C):**
- The models the tool's results depend on were validated by the tool
  itself (RD2). The results meet the SRS performance requirements
  SRS-P-01 to SRS-P-08 for the configurations tested.
- Validation found two accuracy defects of Basilisk 2.12.0. Basilisk
  2.13.0 has both right. So the tool's two workarounds are gone
  (decisions B213-12 and B213-13):
  - **F-01:** Basilisk extrapolated the Earth's orientation linearly
    across an integration step. It now turns it.
  - **F-07:** the atmosphere models used spherical altitude and latitude.
    The tool now gives them the two radii of WGS-84.
- Validation also found these behaviours, which are documented and
  accepted:
  - **F-03:** the field's GM is the body's, not the file's (its radius
    is corrected in the tool, `engine/gravity_field.py`).
  - **F-05:** the time argument is TDB.
  - **F-06:** IAU_EARTH is used without EOP files.
- Gaps in the reused models are deviations D-02 to D-06 (RD3). They are:
  no thermospheric wind, no tides, WMM instead of IGRF, no external
  magnetic field, a 0 K thermal sink.
- **Not covered:** Basilisk has no ECSS documentation, traceability or
  coverage figures. Thus, on its own, it does not meet what ECSS-Q-ST-80C
  6.2.7 expects of reused software of category C.
  - The tool's validation compensates for this only for the functions
    validated.
  - The modules not exercised by V-01 to V-08 rest on Basilisk's own
    testing: for example the thermal and power models, the FSW
    algorithms.
  - The user accepted this (decision 13, section 6).
- **The other packages:** they are mature, widely used open-source
  libraries. For sgp4 and pyerfa the tool checks them against published
  test values (`tests/test_tle.py`: Vallado's TEME example;
  `tests/test_time_system.py`: SPICE). Their quality documentation was not
  assessed.

## 6 Software reuse analysis conclusion (N.2.1<6>)

| Item | Decision | Estimated level of reuse | Basis |
|---|---|---|---|
| Basilisk 2.13.0 | Reuse, unmodified, pinned and checked at start-up (decision D5) | The whole simulation core: dynamics, environment, sensors, actuators, FSW. The tool adds configuration, analyses, data handling and the user interface. | Rebuilding an equivalent framework is not feasible for the tool; validation shows the results meet the SRS once F-01 and F-07 are corrected |
| numpy, sgp4, pyerfa | Reuse, unmodified | Complete libraries, called through their public APIs | Reference implementations (SGP4, SOFA); checked against published values |
| PySide6, plotly | Reuse, unmodified | User interface only; no effect on numerical results | Standard GUI toolkit; results are produced by the engine without them (CLI) |

**Acceptance (H07, decision 13, 2026-10-08; recorded, not signed):**
- **Basilisk:** accepted as-is by the user (2.12.0; the user chose 2.13.0
  on 2026-12-27) for every function the
  tool uses. The functions not covered by V-01 to V-08 (for example the
  thermal and power models and the FSW algorithms) rest on Basilisk's own
  tests; the user accepted that.
- **Licences:** accepted as listed in section 4. The licences of
  Basilisk's own dependencies have not been reviewed.
- **Export status:** not identified; left open (ECSS-Q-ST-80C 5.5.6a).
  To be settled before the tool is passed outside the user's
  organisation.

**Method:** the level of reuse was estimated from the tool's imports (the
module list of section 4) and the requirement allocation of the SDD
(`SDD_components.md`). It is a qualitative estimate; no size-based measure
was made.

## 7 Detailed results of evaluation (N.2.1<7>)

The detailed evaluation of the Basilisk models the tool depends on is the
validation in RD2:

| Case | Reused models | Result |
|---|---|---|
| V-01 time scales | pyerfa (ERFA); Basilisk SPICE interface | TAI 0.15 µs, TT 0.11 µs, TDB 34 µs against GMAT |
| V-02 Earth orientation | SPICE ITRF93 PCK | 0.425 m at the surface against IERS 20 C04 |
| V-04 propagation | `spacecraft`, `svIntegrators`, gravity, SPICE, `msisAtmosphere`, `radiationPressure` | Two-body 0.004 m/day; 20 × 20 field 0.136 m/day (on 2.13.0 alone, after the F-03 radius fix); third body 0.009 m in 7 days; SRP 1.135 m in 7 days; drag 0.78 km of 32 km (after F-07) |
| V-05 passes | `groundLocation` geometry (tool's geodetic elevation) | 0.081 s against GMAT |
| V-06 CCSDS OEM | – (the tool's own code) | 8.4 mm GMAT reading the tool's OEM |
| V-07 | `msisAtmosphere`, `magneticFieldWMM`: Basilisk's own unit tests, run unchanged against the pinned release | 347 passed (2.13.0); 294 passed (2.12.0) |
| V-08 | sgp4 2.25: the package's tests, including Vallado's verification set | 49 passed |

The findings F-01 to F-08 and their analyses are in RD2.

## 8 Corrective actions (N.2.1<8>)

| Action | For | Implementation | Result |
|---|---|---|---|
| The geodetic altitude of the atmosphere | F-07 | `engine/geodesy.use_wgs84`: the equatorial and polar radius of WGS-84 on Basilisk's atmosphere models (`setPlanetPolarRadius`) | Drag displacement difference against GMAT 0.78 km of 32 km (V-04); the remaining 1.6 % is unexplained (`phase3_log.md`) |
| Version pin and start-up check | Configuration of the reused baseline | `dependencies.py`: `QUALIFIED_BASILISK_VERSION = "2.13.0"`; warning on any other version; `basilisk_qualified` in every provenance | `tests/test_dependencies.py` |
| Warning without EOP files | F-06 | `engine/service.py` warns: ~160 m/day at degree 20 | `tests/test_frames.py::test_a_gravity_field_without_iers_data_warns_of_its_accuracy` |
| OEM version 1.0 and Lagrange for GMAT | F-08 | `--oem-interpolation lagrange`; GMAT reads only v1.0 OEMs | V-06 |
| Report upstream | F-01, F-07 | **No longer needed:** Basilisk 2.13.0 has both. The workarounds were removed on 2027-01-01 (decisions B213-12 and B213-13; SRS-M-02, SMP 8). | – |

## 9 Configuration status (N.2.1<9>)

**Reused baseline:**
- **Basilisk:** `bsk==2.13.0` from PyPI. Uploaded 2026-12-22.
  - SHA-256 of the published files (RD5):
    - `bsk-2.13.0-cp39-abi3-manylinux_2_28_x86_64.whl`:
      `43bd1cea4bdf7f52b98945571925924aecc7216fb442b7acae69089f0fcad640`
      (the file that the requalification tested);
    - `bsk-2.13.0-cp39-abi3-win_amd64.whl`:
      `fedcc8e05b1417aa41c32b1fa992e17713081cab293566edc50625f402982973`;
    - `bsk-2.13.0-cp39-abi3-manylinux_2_28_aarch64.whl`:
      `da0ed9bb5aa50afc8f73ccd24a0eaeb8f66a346206b8f76d94787c354fdae9fd`;
    - `bsk-2.13.0.tar.gz`:
      `8b57df75ae66c98986dae7ec5467e5b65ad76c10332338ff96fe15562f484ac0`.
  - The tool and CI install the release, not the Basilisk source tree
    of the repository that contains the tool (`../src`). That tree is a
    fork of Basilisk's development branch.
  - Only that tree's unit tests are used, in V-07, where two of them run
    against the release.
- **The other packages:** lower bounds in `pyproject.toml`. The versions
  tested are in section 4. Every run records the versions actually used
  in `provenance.json` (`dependency_versions`).
- **Data:**
  - Each data file a run uses is recorded with its size and SHA-256 in
    the provenance (`data_files`).
  - The Earth PCKs have a manifest with their source and SHA-256.
- **Open items:**
  - The other packages are pinned by lower bound only. A lock file with
    exact versions and hashes for releases is proposed in the SCMP
    description (`SDP.md`).
  - Its adoption is open (security analysis S-08).
