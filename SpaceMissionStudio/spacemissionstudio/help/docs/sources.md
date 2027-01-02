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
- [Satellites of the templates](#satellites-of-the-templates)
- [Standards](#standards)
- [Books and papers](#books-and-papers)
- [Programs that a run can work with](#programs-that-a-run-can-work-with)
- [Programs that the results are compared with](#programs-that-the-results-are-compared-with)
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
**Help › Third-party licences...**.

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
| [GMAT](https://sourceforge.net/projects/gmat/), NASA's General Mission Analysis Tool, release R2026a ([the copy that the app uses](https://github.com/0h3xn4/GMAT_forked)) | The Jacchia-Roberts atmosphere, translated to Python (`engine/jacchia_roberts.py`), and to a C++ module of Basilisk (`cpp/step_modules/jacchiaRoberts.cpp`) | Apache-2.0 |
| Basilisk | The flight-software sources in the export, and patterns from its example scripts. And the law, the names and the structure of its module `mtbMomentumManagement`, in the app's module for the torque rods (`fsw_export/app_modules/rodMomentumManagement.c`). The app calculates the dipoles in another way, and Basilisk's authors did not review it | ISC |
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

## Satellites of the templates

The satellites of the templates and the new spacecraft are designs of
this project. They are not copies of real satellites or products. Their
units have the sizes and the masses that these pages publish for units of
the same kind. A size without a source on this page is an estimate of
this project. The app contains no drawings or 3D models of these
companies. The pictures of the satellite gallery are drawn by this app
from these designs.

| Unit | What is published | Source |
|---|---|---|
| Telescope | a 300 mm aperture camera of 42.1 kg, 450 mm across and 755 mm long, its electronics 320 x 215 x 162 mm; a second one of 38.7 kg, 420 mm across and 755 mm long | [eoPortal, RazakSAT](https://www.eoportal.org/satellite-missions/razaksat), [eoPortal, DubaiSat-1](https://www.eoportal.org/satellite-missions/dubaisat-1) |
| Reaction wheel | 6 N·m·s, 3.0 kg, 200 x 200 x 67 mm | [Vectronic Aerospace](https://www.vectronic-aerospace.com/reaction-wheels/) |
| Small reaction wheel | 1 N·m·s, at most 1.3 kg, 150 x 150 x 60 mm | [Astrofein](https://www.astrofein.com/wp-content/uploads/2022/02/ASTROFEIN-Reaction-Wheel-Family.pdf) |
| Large reaction wheel | 12 N·m·s, at most 6.0 kg, 250 x 250 x 100 mm | [Astrofein](https://www.astrofein.com/wp-content/uploads/2022/02/ASTROFEIN-Reaction-Wheel-Family.pdf) |
| Torque rod | 15 A·m^2: 0.4 to 0.55 kg; a 15 A·m^2 unit 250 mm long, 67 x 35 mm | [NASA, State-of-the-Art of Small Spacecraft Technology](https://www.nasa.gov/smallsat-institute/sst-soa/guidance-navigation-and-control), [AAC Clyde Space](https://www.aac-clyde.space/wp-content/uploads/2021/11/MTQ800.pdf) |
| Star tracker | head 92 mm across and 68 mm high, 0.313 kg; baffle 125 mm across and 165 mm long, 0.242 kg; electronics 100 x 100 x 40 mm, 0.45 kg | [Terma](https://www.terma.com/media/d1ifyxd3/terma_t1_str_data_sheet.pdf) |
| IMU | a fibre-optic IMU of 0.748 kg; a gyro unit of 100 x 100 x 100 mm | [NASA, State-of-the-Art of Small Spacecraft Technology](https://www.nasa.gov/smallsat-institute/sst-soa/guidance-navigation-and-control), [Airbus](https://www.airbus.com/sites/g/files/jlcbta136/files/2022-05/AVIONICS_Astrix_NS_datasheet_2022_v2.pdf) |
| Battery | a 28 V, 275 Wh pack of under 2 kg, 144 x 147 x 86 mm | [Ibeos, on satsearch](https://satsearch.co/products/ibeos-b28-275-satellite-battery) |
| Large battery | a 28 V, 825 Wh pack of under 6 kg, 342 x 147 x 86 mm | [Ibeos, on satsearch](https://satsearch.co/products/ibeos-b28-825-satellite-battery) |
| PCDU | 3.3 kg, 147 x 249 x 123 mm | [AAC Clyde Space, on SatNow](https://satnow.com/products/power-conditioning-and-distribution-units/aac-clyde-space/134-1154-starbuck-mini) |
| OBC | 1.55 kg, 205 x 180 x 38 mm | [CAVU Aerospace, on SatNow](https://satnow.com/products/on-board-computers/cavu-aerospace-uk/116-1643-cdh1) |
| S-band transceiver | 2 W of RF, 95 x 95 x 60 mm, 0.3 kg | [Rakon](https://www.rakon.com/hubfs/Files/Product%20datasheets/SYSTEM/SYSTEM%20S-Band%20Transceiver%20NewSpace.pdf) |
| S-band patch | 80 mm across, 5 mm high, under 50 g, 6.5 dBic | [ISISPACE](https://www.isispace.nl/wp-content/uploads/2021/01/ISIS-SSPA-DSH-0001-S_Patch_Antenna_Datasheet-02_00.pdf) |
| Separation ring | a 15 inch (381 mm) bolt circle, its flying half 1.47 lb (0.67 kg) | [Rocket Lab](https://rocketlabcorp.com/assets/Uploads/PSC/2000785P-MkII-MLB-User-Manual-Aug-2026_1.pdf) |
| Solar cell | 80 x 80 mm assemblies of 118 mg/cm^2, 29.0 % efficient | [AZUR SPACE](https://www.azurspace.com/media/uploads/file_links/file/bdb_00010892-01-00_tj3g30-advanced_8x8.pdf) |
| Sandwich panel | aluminium honeycomb of 50 kg/m^3; 0.5 mm aluminium face sheets of 1.35 kg/m^2 each | [Hexcel's design guide, at the University of Modena and Reggio Emilia](https://cdm.ing.unimore.it/dokuwiki/_media/wikitelaio2015/honeycomb_sandwich_design_technology.pdf) |
| 1 N thruster | 0.29 kg with its valve, 1 N, an earlier one 172 mm long | [ArianeGroup](https://space-propulsion.com/spacecraft-propulsion/hydrazine-thrusters/1n-hydrazine-thruster.html), [Purdue University](https://engineering.purdue.edu/AAE/research/propulsion/Info/rockets/satellites/cht1/) |
| Main engine | a 400 N engine of 3.6 kg, its nozzle 244 mm across; an earlier one 3.4 kg and 531 mm long | [ArianeGroup](https://space-propulsion.com/spacecraft-propulsion/apogee-motors/index.html), [Purdue University](https://engineering.purdue.edu/AAE/research/propulsion/Info/rockets/satellites/s4002/) |
| Propellant tank | diaphragm tanks by inner diameter: 327 mm, 17.7 l, 2.5 kg; 391 mm, 30.6 l, 3.7 kg; 419 mm, 37.7 l, 4.9 kg; 484 mm, 60 l, 6.0 kg; 589 mm, 104 l, 8.3 kg | [Northrop Grumman](https://www.northropgrumman.com/what-we-do/space/mission-enabling-products/diaphragm-tanks-data-sheets-sorted-by-volume) |
| Electric thruster | a 600 W Hall thruster of 2.6 kg, its cathode 0.2 kg, 39 mN | [Busek](https://www.busek.com/s/BHT_600_v11.pdf) |
| High-gain antenna | a carbon-fibre X-band dish 1.13 m across of 7.5 kg | [ESA, on Phys.org](https://phys.org/news/2022-12-hera-asteroid-mission-home.pdf) |
| Navigation camera | a framing camera of 5.5 kg, 423 x 192 x 215 mm, 20 mm aperture, 5.5 deg field of view | [Max Planck Institute for Solar System Research](https://www.mps.mpg.de/4569341/spi-2010-21-Nathues_Cameras.pdf) |
| Radar antenna | an X-band slot array of seven 0.7 m panels, 4.9 x 0.7 m, on a 130 kg satellite | [a paper on CORE](https://core.ac.uk/download/224734997.pdf) |
| Laser terminal | an optical head of 372 x 282 x 257 mm with an 80 mm aperture, its controller 158 x 170 x 207 mm | [Mynaric, on SatNow](https://www.satnow.com/products/laser-communication-terminals/mynaric/155-1475-condor-mk3) |
| Radio occultation receiver | 30 kg with its antennas, 30 W | [WMO OSCAR, GRAS](https://space.oscar.wmo.int/instruments/view/gras) |
| Tube amplifier supply | 1.25 kg for each travelling-wave tube's power supply | [ESA](https://resilience.esa.int/archives/projects/epc-medium-power-3g) |
| Ship-tracking receiver | under 135 g | [Alén Space, on satsearch](https://satsearch.co/products/alenspace-ais-payload) |
| Solar array drive | a one-axis drive with a slip ring: 4.0 kg, a mounting flange 144 mm across, 162.5 mm behind the flange's front and 202 mm in all, its output bolted on a 76 mm circle; another one of 3.8 to 4.5 kg that needs 5 W | [Beyond Gravity](https://beyondgravity.com/sites/default/files/media_document/2025-03/SEPTA36_Datasheet_Feb2025.pdf), [Kongsberg](https://www.kongsberg.com/globalassets/kongsberg-defence--aerospace/2.-what-we-do/1.4-space-and-surveillance/product-sheets/karma-4-tg-product-data-sheet.pdf) |
| Small solar array drive | a drive for small satellites of at most 1.36 kg, 114.3 mm across and 78.7 mm long, with a twist capsule for +-184 deg | [Moog](https://www.moog.com/content/dam/moog/literature/sdg/space/spacecraft-mechanisms/moog-small-sat-solar-array-drive-assembly-datasheet.pdf) |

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
| Ground that a camera sees, in the 3D View and the 2D map | Vallado, *Fundamentals of Astrodynamics and Applications*, algorithm SIGHT (the Earth scaled to a sphere) |
| Field of view of the camera in templates 35 and 36 (15°) | From the 185 km swath and the 705 km altitude of Landsat 8: NASA, [*Operational Land Imager*](https://science.nasa.gov/mission/landsat/oli); USGS, [*Landsat 8*](https://www.usgs.gov/landsat-missions/landsat-8). 2 atan(92.5 / 705) = 14.95°. The example satellites are not Landsat 8, and NASA and USGS do not endorse this software |
| Mission design | Wertz and Larson, *Space Mission Analysis and Design*, 3rd ed. |
| SGP4, and a TLE from a run | Vallado et al., *Revisiting Spacetrack Report #3*, 2006, AIAA 2006-6753; Hoots and Roehrich, *Spacetrack Report No. 3*, 1980 |
| Numerical integration | Prince and Dormand, J. Comput. Appl. Math. 7(1), 1981; Dormand and Prince, 1980 |
| Atmosphere | Roberts, Celestial Mechanics 4, 1971, on the model of Jacchia, 1970 |
| Light from the Earth | Knocke, Ries and Tapley, 1988; Vielberg and Kusche, 2020 |
| Rotation of the planets and moons | Archinal et al., *Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2009*, 2011, doi:10.1007/s10569-010-9320-4 |
| How the app shows a quaternion: the order, the sign and the attitude matrix | Markley and Crassidis, *Fundamentals of Spacecraft Attitude Determination and Control*, Springer, 2014, doi:10.1007/978-1-4939-0802-8; Markley, *Attitude Representations for Kalman Filtering*, AAS 01-309, 2001, [paper](https://ntrs.nasa.gov/citations/20010067774) |
| Quaternion of an attitude matrix, in the 3D View | Shepperd, *Quaternion from Rotation Matrix*, Journal of Guidance and Control 1(3), 1978 |
| Positions of the planets in the 3D View | Standish, *Keplerian Elements for Approximate Positions of the Major Planets*, JPL Solar System Dynamics |
| Shape of the asteroid Eros | Gaskell, *Gaskell Eros Shape Model V1.0*, NEAR-A-MSI-5-EROSSHAPE-V1.0, NASA Planetary Data System, 2008 |
| Burns with thrust over time | Sutton and Biblarz, *Rocket Propulsion Elements*, 9th ed., 2017; Robbins, AIAA Journal 4(8), 1966 |
| Orbit knowledge | Tapley, Schutz and Born, *Statistical Orbit Determination*, 2004; Montenbruck and Gill, *Satellite Orbits*, 2000; Marcos, AIAA 2006-470; Clohessy and Wiltshire, 1960 |
| Relative motion | Clohessy and Wiltshire, 1960; D'Amico, PhD thesis, TU Delft, 2010; D'Amico and Montenbruck, JGCD 29(3), 2006; Gaias and D'Amico, JGCD 38(6), 2015; Koenig, Guffanti and D'Amico, JGCD 40(7), 2017 |
| Libration points | Szebehely, *Theory of Orbits*, 1967; Farquhar and Kamel, 1973; Richardson, 1980; Howell, 1984; Howell and Pernicka, 1988 and 1993 |
| Attitude controllers | Schaub and Junkins, *Analytical Mechanics of Space Systems*, doi:10.2514/4.105210 (the feedback laws); Schaub and Piggott, *Speed-constrained three-axes attitude control using kinematic steering*, Acta Astronautica 147, 2018, doi:10.1016/j.actaastro.2018.03.022 (the steering laws). Basilisk's modules implement them. A controller of your own: Wie, Weiss and Arapostathis, JGCD 12(3), 1989; Franklin, Powell and Workman, *Digital Control of Dynamic Systems*, 3rd ed., 1998; Åström and Murray, *Feedback Systems*, 2nd ed., 2021 |
| The flight software in C that the app writes | Markley and Crassidis, 2014 (filter, orbital frame, wheels, unloading); Lefferts, Markley and Shuster, *Kalman Filtering for Spacecraft Attitude Estimation*, JGCD 5(5), 1982, doi:10.2514/3.56190; Farrenkopf, *Analytic Steady-State Accuracy Solutions for Two Common Spacecraft Attitude Estimators*, Journal of Guidance and Control 1(4), 1978 (gyro noise); Shepperd, *Quaternion from Rotation Matrix*, Journal of Guidance and Control 1(3), 1978; Wie, *Space Vehicle Dynamics and Control*, 2nd ed., 2008 (turn with a limited rate); Avanzini and Giulietti, *Magnetic Detumbling of a Rigid Spacecraft*, JGCD 35(4), 2012. The code is written from these equations; no code of theirs is in it |
| Attitude | Wertz, chapters 17 and 19; Sidi, *Spacecraft Dynamics and Control*; Wie, *Space Vehicle Dynamics and Control*, 2nd ed.; Markley and Crassidis, 2014; Shuster and Oh, 1981; *Spacecraft Gravitational Torques*, NASA SP-8024, 1969 |
| Torque rods that take momentum out of the wheels | Hogan and Schaub, *Three-Axis Attitude Control Using Redundant Reaction Wheels with Continuous Momentum Dumping*, JGCD 38(10), 2015 (the law, as in Basilisk's `mtbMomentumManagement`); Jacobi's rotation, in Golub and Van Loan, *Matrix Computations*, 4th ed., 2013 (the calculation of the dipoles) |
| Detumble and wheel vibration | Avanzini and Giulietti, JGCD 35(4), 2012, doi:10.2514/1.53074; Stickler and Alfriend, J. Spacecraft and Rockets 13(5), 1976, doi:10.2514/3.57089; Yadav and Goyal, IEEE Aerospace Conference, 2020, arXiv:2009.14292; Masterson, S.M. thesis, MIT, 1999, hdl:1721.1/80018; Masterson, Miller and Grogan, J. Sound and Vibration 249(3), 2002, doi:10.1006/jsvi.2001.3868 |
| Fuel slosh | Abramson, NASA SP-106; Dodge, 2000 |
| Payloads: cameras | Wertz, Everett and Puschell, *Space Mission Engineering: The New SMAD*, 2011; Schott, *Remote Sensing: The Image Chain Approach*, 2007; Fiete and Tantalo, Optical Engineering 40(4), 2001; O'Neill, J. Opt. Soc. Am. 46(4), 1956; [eoPortal](https://www.eoportal.org/satellite-missions/pleiades) and [SentiWiki](https://sentiwiki.copernicus.eu/web/s2-mission) for the cameras of the tests |
| Payloads: thermal infrared camera | Schott, *Remote Sensing: The Image Chain Approach*, 2007; Tennant et al., "Rule 07", Journal of Electronic Materials 37, 2008; Radebaugh, NIST, 2020, [paper](https://trc.nist.gov/cryogenics/Papers/Review/2020-Review_of_Refrigeration_Methods.pdf); Landsat 8 TIRS: [Reuter et al., 2010](https://ntrs.nasa.gov/citations/20100031999), [Jhabvala et al., 2011](https://ntrs.nasa.gov/citations/20110015428), [Otero et al., 2013](https://ntrs.nasa.gov/citations/20130010968), [Montanaro et al., 2014](https://www.mdpi.com/2072-4292/6/12/11753); CIRC: [Harada et al., 2010](https://circgs.tksc.jaxa.jp/documents/2010/ICSO_proc_CIRC_submit_b.pdf), JAXA |
| Payloads: radar | Curlander and McDonough, *Synthetic Aperture Radar: Systems and Signal Processing*, 1991; Villano, *Staggered Synthetic Aperture Radar*, dissertation, 2016, [paper](https://elib.dlr.de/103543/1/villano_genehmigte_dissertation_2016.pdf); Harris, Proceedings of the IEEE 66(1), 1978; DLR, [TerraSAR-X Basic Product Specification](https://www.dlr.de/en/media/publications/miscellaneous/2011/basic-product-specification_44/@@download/file); [SentiWiki](https://sentiwiki.copernicus.eu/web/s1-mission) and [eoPortal](https://eoportal.org/satellite-missions/copernicus-sentinel-1) for Sentinel-1 |
| Payloads: signal receiver | [Report ITU-R M.2084](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-M.2084-2007-PDF-E.pdf), 2007 (ships); [Report ITU-R M.2413](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-M.2413-2017-PDF-E.pdf), 2017 (aircraft); [arXiv:1610.04793](https://arxiv.org/abs/1610.04793) (LoRa); Abramson, "The ALOHA System", AFIPS, 1970 |
| Payloads: weather profiles from GNSS | [GPS SPS Performance Standard](https://www.gps.gov/technical/ps/2020-SPS-performance-standard.pdf), 2020; [Galileo OS SDD 1.3](https://www.gsc-europa.eu/sites/default/files/sites/all/files/Galileo-OS-SDD_v1.3.pdf) and [orbital parameters](https://www.gsc-europa.eu/node/502); [GLONASS ICD 5.1](https://www.unavco.org/help/glossary/docs/ICD_GLONASS_5.1_(2008)_en.pdf), 2008; [BeiDou, ICG-17](https://www.unoosa.org/documents/pdf/icg/2023/ICG-17/icg17_wgb_07.pdf), 2023; [Recommendation ITU-R P.453](https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.453-13-201712-S!!PDF-E.pdf); [Kursinski et al., 1997](https://radiometrics.com/wp-content/uploads/2022/05/Kursinski_JGR_1997.pdf); [Foelsche et al., 2011](https://amt.copernicus.org/articles/4/189/2011/amt-4-189-2011.pdf) |
| Payloads: altimeter | [Jason-3 Products Handbook](https://ospo.noaa.gov/resources/documents/pdf/Jason3_handbook.pdf), NOAA, EUMETSAT, CNES; [Poseidon-3B](https://www.aviso.altimetry.fr/en/missions/current-missions/jason-3/instruments/poseidon-3b.html), AVISO; Sandwell, [*Radar altimetry*](https://topex.ucsd.edu/rs/altimetry.pdf); ICESat-2: [Neumann et al., 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6839705), [Martino et al., 2023](https://ntrs.nasa.gov/api/citations/20230010087/downloads/Martino_12512-17v2.pdf); Brouwer, The Astronomical Journal 64, 1959 |
| Payloads: camera for other satellites and debris | [Hostetler and Cowardin, NASA, 2019](https://ntrs.nasa.gov/citations/20190033905); [Bahcivan, Brady and Hageman, 2022](https://arxiv.org/abs/2211.09789); Space-Based Visible sensor: [Harrison and Chow, 1996](https://secwww.jhuapl.edu/techdigest/Content/techdigest/pdf/V17-N02/17-02-Harrison.pdf), [Stokes et al., 1998](https://archive.ll.mit.edu/publications/journal/pdf/vol11_no2/11_2space.pdf); [STIS Instrument Handbook](https://hst-docs.stsci.edu/display/STISIHB/6.6+Tabular+Sky+Backgrounds), Space Telescope Science Institute; [Astronomical Magnitude Systems](https://www.astrouw.edu.pl/~simkoz/mags.html), G. Wirth |
| Payloads: broadband antenna with several beams | Beam pattern: [Recommendation ITU-R S.1528-1](https://www.itu.int/dms_pubrec/itu-r/rec/s/R-REC-S.1528-1-202608-I!!PDF-E.pdf), 2026; modulations and codings: [Recommendation ITU-R BO.1784-1](https://www.itu.int/dms_pubrec/itu-r/rec/bo/R-REC-BO.1784-1-201612-I!!PDF-E.pdf), 2016; published links: [del Portillo, Cameron and Crawley, 2019](https://doi.org/10.1016/j.actaastro.2019.03.040) |
| Contact studies | Schwager and Pöschel, "Coefficient of restitution and linear-dashpot model revisited", Granular Matter 9, 2007, [paper](https://arxiv.org/abs/cond-mat/0701278); Todorov, Erez and Tassa, "MuJoCo: A physics engine for model-based control", IROS 2012, [paper](https://ieeexplore.ieee.org/document/6386109) |
| Docking and separation | Vaz Carneiro, Morell and Schaub, "Post-Docking Complex Spacecraft Dynamics Using Baumgarte Stabilization", [paper](https://hanspeterschaub.info/Papers/VazCarneiro2023b.pdf); Schaub and Junkins, chapter 14 (the guided approach); Clohessy and Wiltshire, 1960 |
| Arms and booms | Vaz Carneiro, Allard and Schaub, AAS Astrodynamics Specialist Conference, 2023, [paper](https://hanspeterschaub.info/Papers/VazCarneiro2023a.pdf); Johnson and Vaz Carneiro, AAS Astrodynamics Specialist Conference, 2024, [paper](https://hanspeterschaub.info/Papers/VazCarneiro2024b.pdf); Luh, Walker and Paul, "On-Line Computational Scheme for Mechanical Manipulators", 1980 (the loads in the joints) |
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

## Programs that a run can work with

The app writes files for these programs and exchanges messages with them.
They are separate programs, and no installer has code of them. You get each
one from its makers, with its own licence.

| Program | Makers | Licence |
|---|---|---|
| [cFS](https://github.com/nasa/cFS) (core Flight System), flight software. The app writes its messages, commands and tables ([the link](models/cfs.md)) | NASA | Apache-2.0 |
| [Yamcs](https://yamcs.org/), a ground tool ([the link](models/ground-link.md)) | Space Applications Services | AGPL-3.0 |
| [AIT-Core](https://github.com/NASA-AMMOS/AIT-Core), a ground tool | NASA AMMOS | MIT |

## Programs that the results are compared with

[Validation against other programs](validation.md#the-outside-programs)
lists the outside programs, such as GMAT, Orekit and Tudat, with their
makers, versions and licences. The repository has only results of them.
Their makers did not check or approve SpaceMissionStudio.

## Fonts, icons and images

| Item | Made by | Licence |
|---|---|---|
| [Inter](https://github.com/rsms/inter/releases/tag/v4.1) | The Inter Project Authors | OFL-1.1 |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304) | The JetBrains Mono Project Authors | OFL-1.1 |
| [Lucide icons](https://www.npmjs.com/package/lucide-static/v/1.52.0) | Lucide Icons and Contributors; Cole Bemis (Feather) | ISC and MIT |
| [Blue Marble: Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/), July 2004, the Earth in the 3D View and on the 2D map | NASA Earth Observatory. R. Stöckli, E. Vermote, N. Saleous, R. Simmon and D. Herring (2005). Relief: SRTM, GTOPO30 and RAMP II. Sea floor: GEBCO | [NASA Earth Observatory image use policy](https://earthobservatory.nasa.gov/ImageUse): free to use again, with credit to NASA |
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
| 3D View and plots | Own code in C++ in the installers. From source: [three.js](https://www.npmjs.com/package/three/v/0.187.0), [Plotly](https://plotly.com/python/), [Matplotlib](https://matplotlib.org/) |
| Calculation | [NumPy](https://numpy.org/), [pandas](https://pandas.pydata.org/), [sgp4](https://pypi.org/project/sgp4/), [PyERFA](https://pypi.org/project/pyerfa/) (from the SOFA library of the IAU) |
| Files | [PyYAML](https://pyyaml.org/); [cascadio](https://pypi.org/project/cascadio/) with Open CASCADE for STEP files (optional, not in the installers) |
| In Basilisk | [CSPICE](https://naif.jpl.nasa.gov/naif/toolkit.html), [MuJoCo](https://github.com/google-deepmind/mujoco), [Eigen](https://gitlab.com/libeigen/eigen), [OpenCV](https://github.com/opencv/opencv), [Protocol Buffers](https://github.com/protocolbuffers/protobuf) with its part `utf8_range`, [Abseil](https://github.com/abseil/abseil-cpp), [ZeroMQ](https://github.com/zeromq/libzmq), [CFITSIO](https://heasarc.gsfc.nasa.gov/fitsio/) of NASA, [nalgebra](https://nalgebra.rs/) and the [Rust](https://www.rust-lang.org/) standard library (both on Linux only) |
| The app's own parts in C++ | Built with [GCC](https://gcc.gnu.org/), Basilisk's [bsk-sdk](https://pypi.org/project/bsk-sdk/), [Eigen](https://gitlab.com/libeigen/eigen) and [SWIG](https://www.swig.org/) (a build tool only) |
| Compiler for your flight software | [Zig](https://ziglang.org/), with LLVM and Clang |

## A source is missing

Did we forget a source, or is a credit wrong? Tell us with a
[form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose).
We correct it.
