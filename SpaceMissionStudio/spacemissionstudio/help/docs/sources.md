# Sources and credits

Where the engine, the data, the methods and the libraries of
SpaceMissionStudio come from. Thank you to all the people who made them
and made them public.

The people and organisations on this page did not check or approve
SpaceMissionStudio. The [disclaimer](disclaimer.md) applies.

## Contents

- [The engine](#the-engine)
- [Code from other projects](#code-from-other-projects)
- [Ideas from other tools](#ideas-from-other-tools)
- [Reference data](#reference-data)
- [Standards](#standards)
- [Books and papers](#books-and-papers)
- [Fonts, icons and images](#fonts-icons-and-images)
- [Libraries and tools](#libraries-and-tools)
- [A source is missing](#a-source-is-missing)

This page is a summary. These documents have the details:

| Document | What it has |
|---|---|
| [`THIRD_PARTY_NOTICES`](../THIRD_PARTY_NOTICES) | The components in the package, with the text of each licence |
| [Third-party assets](THIRD_PARTY_ASSETS.md) | The version, the files and the checksum of each asset |
| [Data terms](legal/DATA_TERMS.md) | The terms of each data provider, and what the project does with the data |
| [Models, rules and assumptions](models/README.md) | The source of each formula and value, where the app uses it |

An installer also has its own full list, for all that it contains:
**Help › Third-Party Licences**.

## The engine

[Basilisk](https://github.com/AVSLab/basilisk) calculates the orbits, the
attitudes and the hardware models. The Autonomous Vehicle Systems (AVS)
Lab of the University of Colorado Boulder makes it. Its licence is the
ISC licence.

- This repository is a fork of Basilisk. The files outside
  `SpaceMissionStudio/` are Basilisk's, with their own licences.
- The export of flight software contains sources of Basilisk, under the
  ISC licence.
- Vizard, the 3D viewer of Basilisk, is a separate program. The app does
  not contain it.

## Code from other projects

| Source | What the app has from it | Licence |
|---|---|---|
| [GMAT](https://sourceforge.net/projects/gmat/), NASA's General Mission Analysis Tool, release R2026a ([the copy that the app uses](https://github.com/0h3xn4/GMAT_forked)) | The Jacchia-Roberts atmosphere, translated from C++ to Python (`engine/jacchia_roberts.py`) | Apache-2.0 |
| Basilisk | The flight-software sources in the export, and patterns from its example scripts | ISC |
| `missionAnalysis`, an earlier constellation study in this repository, removed in version 2.0.0 | The first versions of the station keeping, the phasing, the power budget and the link budget | Part of this repository |

The tests also use the results and data of others as references:

- GMAT, for propagation, time scales, ground passes and CCSDS files;
- the SOFA library of the IAU, for frames and time;
- the Earth orientation series C04 of the IERS (Paris Observatory);
- the example messages of CCSDS 502.0-B-3.

## Ideas from other tools

These tools gave ideas for features. The code of these features is not
theirs.

| Tool | Ideas |
|---|---|
| [42](https://github.com/ericstoneking/42), a spacecraft simulator from NASA | Links with a Doppler shift, runs in step with real time, wheel jitter, solar array drives, libration point orbits, a B-dot detumble after separation, the rocking and lateral modes of a wheel |
| GMAT and FreeFlyer | A scenario in two parts: the resources and the mission sequence |
| GMAT | Orbits that repeat their ground track and frozen orbits, Sun outages, a TLE from a run, the difference between two runs, how well an orbit can be known, burns with thrust over time and more events to stop at |
| TAT-C, a coverage library beside GMAT | Coverage and revisit times |
| STK | The display of data as text on the 3D view, and an export of 3D models for STK |

## Reference data

"In the package" is data that the app contains. "Download" is data that
the app gets from its provider, after you agree.

| Data | Provider and source | How you get it |
|---|---|---|
| SPICE kernels: leap seconds, planets, constants, Earth orientation, the asteroid Eros | [NASA/JPL NAIF](https://naif.jpl.nasa.gov/naif/rules.html). Acton, 1996, doi:10.1016/0032-0633(95)00107-7; Acton et al., 2018, doi:10.1016/j.pss.2017.02.013 | In the installers; Eros: download |
| Gravity of the Earth (GGM03S) | [Center for Space Research, University of Texas at Austin](https://www.csr.utexas.edu/grace/gravity/ggm03/), from Basilisk's data | Download |
| Gravity of Mars (GGM2B) | NASA, from Basilisk's data | Download |
| Gravity of the Moon (GRGM900C) | NASA GSFC, from GMAT's data. Lemoine et al., 2014, doi:10.1002/2014GL060027 | In the package |
| Gravity of Venus (MGNP180U) | JPL, from GMAT's data. Konopliv, Banerdt and Sjogren, 1999, doi:10.1006/icar.1999.6086 | In the package |
| Gravity of Mercury (HgM008) | [NASA's Planetary Data System](https://pds-geosciences.wustl.edu/messenger/mess-h-rss_mla-5-sdp-v1/messrs_1001/data/shadr/). Genova et al., 2019, doi:10.1029/2018GL081135 | In the package |
| Gravity of Jupiter (JUP365) | [NASA/JPL Solar System Dynamics, through NAIF](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/satellites/jup365.cmt) | In the package |
| Magnetic field of the Earth (WMM2025) | [NOAA NCEI and the British Geological Survey](https://www.ncei.noaa.gov/products/world-magnetic-model), 2024, doi:10.25921/aqfd-sd83 | In the installers |
| Magnetic field of the Earth (IGRF-14) | [IAGA Working Group V-MOD](https://www.ngdc.noaa.gov/IAGA/vmod/coeffs/igrf14coeffs.txt), 2024, doi:10.5281/zenodo.14012303, CC BY 4.0 | In the package |
| Magnetic field of Jupiter | Connerney et al., 2022, doi:10.1029/2021JE007055 | In the package |
| Magnetic field of Mercury | Basilisk's values, compared with Anderson et al., 2012, doi:10.1029/2012JE004159 | In the package |
| Space weather | [CelesTrak](https://celestrak.org/SpaceData/), with data of GFZ, SILSO, NOAA and others | Download |
| Prediction of the solar cycle | [NASA Marshall Space Flight Center](https://www.nasa.gov/solar-cycle-progression-and-forecast/) | Download |
| Atmosphere tables: US Standard Atmosphere 1976, EarthGRAM, NRLMSISE-00 | [NASA CCMC](https://ccmc.gsfc.nasa.gov/modelweb/models/nrlmsise00.php) and others, from Basilisk's data | Download |
| Albedo maps of the Earth (CERES) and Mars (TES) | [NASA CERES](https://ceres.larc.nasa.gov/data/) and the TES instrument, from Basilisk's data | Download |
| Trapped protons (AP8) | [NASA Space Physics Data Facility](https://spdf.gsfc.nasa.gov/pub/data/aaa_special-purpose-datasets/trapped_radiation_coefficients/ap8min/DC019260/tap/). Sawyer and Vette, 1976, NSSDC/WDC-A-R&S 76-06 | In the package |
| Trapped electrons (AE8) | NASA, from the package [`radbelt`](https://pypi.org/project/radbelt/). Vette, 1991, NSSDC/WDC-A-R&S 91-24 | Download, when you ask for it |
| Radiation dose behind a shield (SHIELDOSE-2) | [NIST](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir5477.pdf). Seltzer, 1994, NISTIR 5477. The numbers come from the source package of [SpacePy](https://pypi.org/project/spacepy/) | In the package |
| Gases of the atmosphere, for radio links | [ITU-R P.676-13](https://www.itu.int/oth/R1101000002/en), © ITU 2022 | Download |
| Properties of materials | NASA DAS 3.0 User's Guide (NASA/TP-2019-220300); Henninger, NASA RP-1121, 1984; de Groh and Banks, NASA/TM-2019-219982; Russell and Jones, SPRAT XIX, 2007 | In the package. [Which value is from which source](models/materials.md#sources) |
| Sensors and actuators to select from | The public datasheets of the manufacturers. Each device in the list has the link | In the package |

## Standards

The standards belong to their publishers. Get their text from them.

| Publisher | Standards | Subject |
|---|---|---|
| CCSDS | 502.0-B-3, 504.0-B-2 | Orbit and attitude files |
| CCSDS | 133.0-B-2, 660.0-B-2 | Packets and telemetry definitions |
| ECSS | E-ST-10-04C, E-ST-10-09C, E-ST-31C, E-ST-50-01C, E-ST-60-10C, E-ST-70-41C | Environment, coordinates, thermal, links, pointing, packets |
| ECSS | E-ST-40C, Q-ST-80C | Software engineering and quality |
| ESA | ESSB-HB-E-009 | Pointing |
| NASA | NASA-STD-8719.14B | Orbital debris |
| ISO | 24113, 8601 | Orbital debris; dates and times |
| ITU-R | P.676, P.618, P.835 | Radio links through the atmosphere |
| ITU-R | S.1525-1, BO.1506 | Noise of the Sun in radio links |
| W3C | WCAG 2.2 | Contrast of the colours |
| AIAA | S-120-2006 | Mass margins |
| IETF | RFC 5545, RFC 7946 | Calendar files; GeoJSON |

The app reads models of IDM-CIC (© CNES) with its own reader. It
contains no software of CNES.

## Books and papers

| Subject | Sources |
|---|---|
| Orbits | Vallado, *Fundamentals of Astrodynamics and Applications*; Curtis, *Orbital Mechanics for Engineering Students*; Schaub and Junkins, *Analytical Mechanics of Space Systems* |
| Orbit design | Brouwer, The Astronomical Journal 64, 1959; Capderou, *Handbook of Satellite Orbits*, 2014 |
| Coverage and revisit | Wertz, *Mission Geometry; Orbit and Constellation Design and Management*, 2001; Januszewski, Annual of Navigation 23, 2016; Copernicus SentiWiki, *S2 Mission* |
| Mission design | Wertz and Larson, *Space Mission Analysis and Design*, 3rd ed. |
| SGP4, and a TLE from a run | Vallado et al., *Revisiting Spacetrack Report #3*, 2006, AIAA 2006-6753; Hoots and Roehrich, *Spacetrack Report No. 3*, 1980 |
| Numerical integration | Prince and Dormand, J. Comput. Appl. Math. 7(1), 1981; Dormand and Prince, 1980 |
| Atmosphere | Roberts, Celestial Mechanics 4, 1971, on the model of Jacchia, 1970 |
| Light from the Earth | Knocke, Ries and Tapley, 1988; Vielberg and Kusche, 2020 |
| Rotation of the planets and moons | Archinal et al., *Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2009*, 2011, doi:10.1007/s10569-010-9320-4 |
| Positions of the planets in the 3D View | Standish, *Keplerian Elements for Approximate Positions of the Major Planets*, JPL Solar System Dynamics |
| Shape of the asteroid Eros | Gaskell, *Gaskell Eros Shape Model V1.0*, NEAR-A-MSI-5-EROSSHAPE-V1.0, NASA Planetary Data System, 2008 |
| Burns with thrust over time | Sutton and Biblarz, *Rocket Propulsion Elements*, 9th ed., 2017; Robbins, AIAA Journal 4(8), 1966 |
| Orbit knowledge | Tapley, Schutz and Born, *Statistical Orbit Determination*, 2004; Montenbruck and Gill, *Satellite Orbits*, 2000; Marcos, AIAA 2006-470; Clohessy and Wiltshire, 1960 |
| Relative motion | Clohessy and Wiltshire, 1960; D'Amico, PhD thesis, TU Delft, 2010; D'Amico and Montenbruck, JGCD 29(3), 2006; Gaias and D'Amico, JGCD 38(6), 2015; Koenig, Guffanti and D'Amico, JGCD 40(7), 2017 |
| Libration points | Szebehely, *Theory of Orbits*, 1967; Farquhar and Kamel, 1973; Richardson, 1980; Howell, 1984; Howell and Pernicka, 1988 and 1993 |
| Attitude | Wertz, chapters 17 and 19; Sidi, *Spacecraft Dynamics and Control*; Wie, *Space Vehicle Dynamics and Control*, 2nd ed.; Markley and Crassidis, 2014; Shuster and Oh, 1981; *Spacecraft Gravitational Torques*, NASA SP-8024, 1969 |
| Detumble and wheel vibration | Avanzini and Giulietti, JGCD 35(4), 2012, doi:10.2514/1.53074; Stickler and Alfriend, J. Spacecraft and Rockets 13(5), 1976, doi:10.2514/3.57089; Yadav and Goyal, IEEE Aerospace Conference, 2020, arXiv:2009.14292; Masterson, S.M. thesis, MIT, 1999, hdl:1721.1/80018; Masterson, Miller and Grogan, J. Sound and Vibration 249(3), 2002, doi:10.1006/jsvi.2001.3868 |
| Fuel slosh | Abramson, NASA SP-106; Dodge, 2000 |
| Thermal analysis | Gilmore, *Spacecraft Thermal Control Handbook*, vol. 1; Gebhart, *Heat Transfer*, 1971; Howell, *A Catalog of Radiation Configuration Factors* |
| Radio links | Hamkins, [IPN Progress Report 42-184](https://ipnpr.jpl.nasa.gov/progress_report/42-184/184D.pdf), 2011 |
| Solar cells and radiation | NASA TM-86194, 1985; NASA/TM-2003-212513; Walters et al., NASA/CP-2007-214494 |
| Radiation belts | McIlwain, 1961; Hilton, J. Geophys. Res. 76, 6952, 1971 |
| Re-entry | Sutton and Graves, NASA TR R-376, 1971; Carroll et al., NTRS 20220018610; Kelley, 2012, NTRS 20120002794 |
| Statistics | Clopper and Pearson, Biometrika 26(4), 1934 |
| Colours of the plots | Okabe and Ito, a palette for colour-blind people |
| Planning of observations | Wolfe and Sorensen, 2000; Lemaître et al., 2002 |

The sources of the default values for the 3D model analyses are in
[a separate list](developer/model-analyses-sources.md).

## Fonts, icons and images

| Item | Made by | Licence |
|---|---|---|
| [Inter](https://github.com/rsms/inter/releases/tag/v4.1) | The Inter Project Authors | OFL-1.1 |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304) | The JetBrains Mono Project Authors | OFL-1.1 |
| [Lucide icons](https://www.npmjs.com/package/lucide-static/v/1.52.0) | Lucide Icons and Contributors; Cole Bemis (Feather) | ISC and MIT |
| Blue Marble ([SVS 2915](https://svs.gsfc.nasa.gov/2915)), the Earth in the 3D View | NASA Goddard Space Flight Center Scientific Visualization Studio. The Blue Marble data is courtesy of Reto Stöckli (NASA/GSFC) | [Public domain](https://svs.gsfc.nasa.gov/help/) |
| Deep Star Maps 2020 ([SVS 4851](https://svs.gsfc.nasa.gov/4851)), the stars in the 3D View | NASA Goddard Space Flight Center Scientific Visualization Studio | [Public domain](https://svs.gsfc.nasa.gov/help/) |
| Maps of Mars, Mercury, Venus and the Moon in the 3D View: [Mars, Viking](https://astrogeology.usgs.gov/search/map/mars_viking_global_color_mosaic_925m), [Mercury, MESSENGER](https://astrogeology.usgs.gov/search/map/mercury_messenger_mdis_global_color_mosaic_665m), [Venus, Magellan](https://astrogeology.usgs.gov/search/map/venus_magellan_global_c3_mdir_mosaic_2025m), [Moon, LROC WAC](https://astrogeology.usgs.gov/search/map/moon_lro_lroc_wac_global_morphology_mosaic_100m) | U.S. Geological Survey, [Astrogeology Science Center](https://astrogeology.usgs.gov/search). Mercury: MESSENGER Team, Arizona State University. Moon: LROC Team, Arizona State University | Public domain, as the page of each map says |
| [Map of Jupiter, Cassini (PIA07782)](https://science.nasa.gov/photojournal/cassinis-best-maps-of-jupiter-cylindrical-map/), in the 3D View | NASA/JPL/Space Science Institute | [JPL Image Use Policy](https://www.jpl.nasa.gov/jpl-image-use-policy/) |

## Libraries and tools

These are the main parts of the installers and the app. The licence list
of the installer has all of them.

| Use | Projects |
|---|---|
| Language | [Python](https://www.python.org/). On Linux in the build of [python-build-standalone](https://github.com/astral-sh/python-build-standalone), on Windows in the build of [MSYS2](https://www.msys2.org/) |
| The Windows version | Built with [GCC](https://gcc.gnu.org/) and libraries from [MSYS2](https://www.msys2.org/) |
| Windows and pages | [Qt](https://www.qt.io/) and PySide6 (LGPL-3.0), with Chromium in Qt WebEngine |
| 3D View and plots | [three.js](https://www.npmjs.com/package/three/v/0.187.0), [Plotly](https://plotly.com/python/), [Matplotlib](https://matplotlib.org/) |
| Calculation | [NumPy](https://numpy.org/), [pandas](https://pandas.pydata.org/), [sgp4](https://pypi.org/project/sgp4/), [PyERFA](https://pypi.org/project/pyerfa/) (from the SOFA library of the IAU) |
| Files | [PyYAML](https://pyyaml.org/); [cascadio](https://pypi.org/project/cascadio/) with Open CASCADE for STEP files (optional, not in the installers) |
| In Basilisk | [CSPICE](https://naif.jpl.nasa.gov/naif/toolkit.html), [MuJoCo](https://github.com/google-deepmind/mujoco), [Eigen](https://gitlab.com/libeigen/eigen), [OpenCV](https://github.com/opencv/opencv), [Protocol Buffers](https://github.com/protocolbuffers/protobuf) with its part `utf8_range`, [Abseil](https://github.com/abseil/abseil-cpp), [ZeroMQ](https://github.com/zeromq/libzmq), [CFITSIO](https://heasarc.gsfc.nasa.gov/fitsio/) of NASA, [nalgebra](https://nalgebra.rs/) and the [Rust](https://www.rust-lang.org/) standard library (both on Linux only) |
| Compiler for your flight software | [Zig](https://ziglang.org/), with LLVM and Clang |

## A source is missing

Did we forget a source, or is a credit wrong? Tell us with a
[form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose).
We correct it.
