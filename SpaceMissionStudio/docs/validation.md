# Validation against other programs

<!-- Made by compliance/tools/build_validation_report.py. Change compliance/validation/external/catalogue.py, registry.py or the tool. -->

SpaceMissionStudio was compared with established programs that other people wrote, and with published values. This page shows each comparison, its result, and what could not be compared.

**In short:**

- 111 comparisons with 24 outside programs and sources, for example GMAT of NASA, Orekit, Tudat, CalculiX and ngspice. They measure 356 differences. All are within their limits.
- 14 groups of tests compare with published values, such as the data sheets of real cameras and radars.
- The comparisons found 11 faults and limits of the app. 7 are fixed. [The list](#faults-that-were-found) has all of them.
- A scenario has 1,370 settings. 373 of them change no result. Of the other 997, 520 took part in a comparison, and 477 have only the project's own tests.

**What this does not mean:** a comparison shows that two programs agree in the cases that were run. It is no proof for every case, and no certificate. The makers of the other programs did not check or approve SpaceMissionStudio. The [disclaimer](disclaimer.md) applies. Check your own results before you use them for a real mission.

## How a comparison is done

1. Both programs get the same inputs: the same orbit, spacecraft, constants and data files.
2. The outside program calculates its own result. SpaceMissionStudio and Basilisk, its engine, take no part in that.
3. The result is stored in the repository, with the program, its version and the inputs.
4. A test runs SpaceMissionStudio and measures the largest difference. It fails if the difference is above a limit that the case sets. The tests run again with each change of the app.

A comparison with Basilisk, or with the project's own code, does not count here. Both programs often read the same data, for example the same gravity field. So a comparison checks the calculation, and not the data.

## Each feature

| Feature | Compared in | Not compared with an outside program |
|---|---|---|
| Scenario files, and the change of older ones | - | A format of this project. Only the project's own tests |
| Start of an orbit: elements, position, two-line elements | [ORB-12, ORB-13, ORB-20](#orbit-tools), [FIL-02](#files-and-firmware) | - |
| Orbits | [V-04, ORB-01 to ORB-06, ORB-11, ORB-25, ORB-34 to ORB-36](#orbits), [ENV-01](#space-environment-and-re-entry) | - |
| Solar activity | [ENV-01](#space-environment-and-re-entry), [ORB-06](#orbits), [ORB-31](#orbit-tools) | The forecast for later years is NASA's. Nobody can compare it yet |
| The Earth's rotation, and time | [V-01, V-02, TIM-01, TIM-02](#time-the-earth-and-the-planets) | - |
| Ground stations and passes | [V-05, LNK-01](#ground-stations-links-and-coverage) | - |
| Attitude control, sensors and actuators | [ATT-01 to ATT-22](#attitude-and-moving-parts), [SEN-01 to SEN-07, ENV-06](#sensors), [CTL-01 to CTL-03, CTL-05](#control-design-pointing-and-statistics) | Momentum dumping, and the Sun search of the safe mode |
| Station keeping | [SKP-01, SKP-02](#orbit-tools) | Phasing along the orbit |
| Formations | [ORB-23](#orbit-tools) | The controller that holds a formation. The motion that it acts on is compared |
| Mission Sequence, burns and solve | [ORB-07 to ORB-10, ORB-24, SOL-01](#burns-and-the-mission-sequence) | - |
| Results and their export | [V-06, FIL-01](#files-and-firmware) | Tables in CSV, and the record of a run |
| Lifetime, propellant and design of orbits | [ORB-21, ORB-22, ORB-30 to ORB-33](#orbit-tools), [COV-01, COV-02, LNK-05](#ground-stations-links-and-coverage) | The propellant budget and the sweep of launch delays. Hand calculations check them |
| CCSDS files | [V-06, FIL-01 to FIL-03](#files-and-firmware) | - |
| Docking, contact and arms | [DOC-01, CON-01, ATT-05, ATT-07, ATT-21](#attitude-and-moving-parts) | The latch of a docking port, and the approach path. Hand calculations check them |
| Links, data and power | [LNK-02 to LNK-04, LNK-06](#ground-stations-links-and-coverage), [PWR-01](#power-and-heat) | - |
| 3D models of spacecraft | [SHP-01 to SHP-03](#attitude-and-moving-parts), [FIL-04](#files-and-firmware) | Reading IDM-CIC files, with another reader |
| Re-entry | [REE-01, ENV-07](#space-environment-and-re-entry) | Which parts melt, and the casualty area. DRAMA of ESA and DAS of NASA were not at hand |
| Thermal analysis | [THM-01 to THM-08](#power-and-heat) | ESATAN-TMS and Thermal Desktop were not at hand |
| Operations planning | [OPS-01, OPS-02](#operations) | The calendar file, with a calendar program |
| Payloads: cameras, radar, altimeters and others | - | Another program. They are compared with the published figures of real instruments (see below) |
| Radiation belts and dose | [ENV-02 to ENV-05](#space-environment-and-re-entry) | Electrons (AE8): the map is not in the package, and it was not here |
| Pointing budget, jitter and Monte Carlo | [PNT-01, CTL-04, STA-01 to STA-03](#control-design-pointing-and-statistics) | - |
| System budgets: mass, power, data, propellant | - | Sums with margins. Hand calculations check them |
| Optical navigation | - | The estimate from pictures. Only the project's own tests, against the true position of the run |
| Sunlight from the planet on Sun sensors and cells | - | Only the project's own tests. The push of the same light is compared in ORB-25 |
| Flight software in C, and firmware benches | [FIL-05](#files-and-firmware) | The C code must give the same numbers as the run, bit by bit. The models of the devices on a bench have only the project's own tests |
| NASA's cFS and ground tools | [FIL-03](#files-and-firmware) | Flown with the real cFS, and read by the real Yamcs and AIT-Core, as tests of the exchange and not of numbers |
| Windows, plots and the 3D View | - | They show numbers and do not calculate them. Only the project's own tests |

## Results

Each line gives the quantity that came nearest to its limit. [All measured differences](reference/validation-details.md) are on a page of their own.

### Time, the Earth and the planets

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| V-01 | Leap seconds and the time scales UTC, TAI, TT and TDB | GMAT | TDB minus TT | 3.4e-5 s | 5.0e-5 s |
| V-02 | How the Earth turns, from 1990 to 2026 | ERFA, Vallado | place on the ground at 882 times from 1990 to 2026 | 0.425 m | 1 m |
| TIM-01 | Leap seconds, against a second program | Orekit | TAI minus UTC | 0 s | 1.0e-9 s |
| TIM-02 | How the Moon, Mercury, Venus, Mars and Jupiter turn | Orekit | axes of mars | 4.8e-5° | 0.05° |

### Orbits

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| V-04 | Orbits of the Earth: gravity, Sun and Moon, sunlight and drag, one at a time | GMAT | position, 400 km orbit, drag in the air of NRLMSISE-00, 1 day | 780 m | 1600 m |
| ORB-01 | Low orbits around the Moon, Mars, Venus, Mercury and Jupiter for a day | GMAT, Orekit | position, Jupiter's field JUP365 to degree 10, 3500 km near-polar orbit | 4.52 m | 10 m |
| ORB-02 | The Earth's field cut at a chosen degree and order | GMAT | position, the Earth's field GGM03S to degree 12 and order 4, 400 km orbit | 0.114 m | 1 m |
| ORB-03 | An orbit around the Sun for 100 days | GMAT | position, a 100-day orbit around the Sun with the pull of Venus, the Earth, Mars and Jupiter | 98.7 m | 1000 m |
| ORB-04 | A geostationary orbit for 30 days, all forces together | GMAT | position, a geostationary orbit without control for 30 days: field 10 x 10, Sun, Moon and sunlight pressure | 0.274 m | 100 m |
| ORB-05 | A very elliptical orbit for 7 days | GMAT | position, a very elliptical orbit for 7 days: field 20 x 20, Sun and Moon | 16.2 m | 30 m |
| ORB-06 | Drag in the Jacchia-Roberts atmosphere with the observed Sun | GMAT | position, drag with the Jacchia-Roberts atmosphere and the observed Sun of 2024, 400 km | 500 m | 1600 m |
| ORB-11 | When eclipses start and end | GMAT, Orekit | start and end of eclipses, leo, GMAT's Earth an ellipsoid | 5.62 s | 10 s |
| ORB-25 | The push of the Earth's own light | Orekit | force of the Earth's light at each time (relative to the largest) | 15.9 % | 25 % |
| ORB-34 | The five integrators against Kepler's exact solution | Orekit | position after six hours, rkf45, step of 10 s | 0.00297 m | 0.01 m |
| ORB-35 | An orbit around the asteroid Eros, with the pull of its shape | polyhedral-gravity | position in six hours, 30 km from the centre | 2.3e-5 m | 1 m |
| ORB-36 | The drag and sunlight coefficients, and constant air | Orekit | position after a day | 19.9 m | 50 m |

### Burns and the Mission Sequence

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| ORB-07 | Impulsive burns in the inertial, VNB and RTN frames | GMAT | position after impulses in three frames | 0.0026 m | 1 m |
| ORB-08 | A burn of 15 minutes, with a fixed or a turning direction | GMAT | position, 100 min after the burn, thrust frame | 72.2 m | 300 m |
| ORB-09 | A small thrust for two days, and its propellant | GMAT | position with a small thrust for two days | 254 m | 1500 m |
| ORB-10 | The events that stop a step: nodes, apsides, distances, latitudes | GMAT | stop time, distance falling | 0.496 s | 0.55 s |
| ORB-24 | A Lambert transfer, also with whole turns on the way | Orekit, Tudat | speed after the burn | 5.3e-9 m/s | 0.01 m/s |
| SOL-01 | A solve that finds two burns for a wanted orbit | GMAT | size of the two burns | 8.9e-7 m/s | 0.001 m/s |

### Orbit tools

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| ORB-12 | Classical elements to a position, and back | GMAT | semi-major axis and eccentricity | 8.3e-11 % | 1.0e-5 % |
| ORB-13 | Mean elements | GMAT | mean perigee height | 0.808 km | 1 km |
| ORB-20 | Two-line elements (SGP4) | Orekit | speed from two-line elements | 0.000299 m/s | 0.001 m/s |
| ORB-21 | A Walker constellation | Orekit | node and argument of latitude of 24 satellites | 0° | 1.0e-6° |
| ORB-22 | Halo and Lyapunov orbits around L1 and L2 | Orekit | period of a halo orbit | 6.9e-6 % | 1.0e-5 % |
| ORB-23 | Two spacecraft, one seen from the other | Orekit | position in the chief's frame | 1.9e-7 m | 0.1 m |
| ORB-30 | Repeating, Sun-synchronous and frozen orbits | Orekit | eccentricity that holds the perigee | 7.8e-7 | 2.0e-5 |
| ORB-31 | The lifetime of an orbit until re-entry | Orekit | days to re-entry, eccentric, of 88.7 days | 0.689 % | 1 % |
| ORB-32 | How well an orbit can be known from its tracking | Orekit | standard deviation of the position, range and rate | 0.515 % | 2 % |
| ORB-33 | Two-line elements made from a path | Orekit | drag term B* | 0.0169 % | 2 % |
| SKP-01 | Station keeping of a geostationary satellite for a year | Orekit | east-west, 1.95 m/s in a year, more than the least | 45 % | 75 % |
| SKP-02 | Station keeping against drag at 400 km | Orekit | speed given in 14 days | 0.549 % | 2 % |

### Ground stations, links and coverage

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| V-05 | Passes over Berlin | GMAT | start and end of 5 passes over Berlin in a day | 0.0805 s | 1 s |
| LNK-01 | Elevation, distance and passes of a second station | Orekit | start and end of passes | 4.82 s | 10.1 s |
| LNK-02 | A link budget | TAT-C | carrier to noise density | 0.000833 dB | 0.001 dB |
| LNK-03 | The loss in the gases of the air | ITU-Rpy | loss in the gases of the air | 3.7e-10 % | 1.0e-4 % |
| LNK-04 | A link between two spacecraft, with the change of its frequency | Orekit | start and end of the view between two spacecraft | 8.66 s | 10.1 s |
| LNK-05 | Sun outages | Orekit | start and end of Sun outages | 0.106 s | 1 s |
| LNK-06 | The data that a pass brings to the ground | Orekit | data sent to the ground (relative to the rate times the passes) | 0.294 % | 1 % |
| COV-01 | Coverage and revisit times of 46 places | TAT-C | time in view of each place in 5 days | 0.613 s | 5 s |
| COV-02 | Coverage by two cameras, a radar and a receiver, with the Sun for one of them | Orekit | time in view of each place in 10 days | 0.735 s | 2 s |

### Attitude and moving parts

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| ATT-01 | A rigid body that tumbles | Pinocchio | attitude | 2.0e-10° | 0.0001° |
| ATT-02 | A flexible panel | Pinocchio | body rate | 8.4e-11 deg/s | 0.0002 deg/s |
| ATT-03 | Propellant that sloshes, as a mass on a spring | Pinocchio | attitude | 1.6e-10° | 0.001° |
| ATT-04 | Propellant that sloshes, as a pendulum | Pinocchio | attitude | 1.0e-10° | 0.001° |
| ATT-05 | An arm with joints | Pinocchio | attitude | 0.0249° | 0.1° |
| ATT-06 | A boom that moves out | Pinocchio | attitude | 0.0487° | 0.1° |
| ATT-07 | A hinge that opens with a spring and latches | Pinocchio | attitude | 0.0498° | 0.3° |
| ATT-08 | A turn with reaction wheels | Pinocchio | attitude | 9.0e-11° | 0.01° |
| ATT-09 | The same with wheels at their limit of torque | Pinocchio | attitude | 7.1e-11° | 0.01° |
| ATT-10 | The same with an integral term in the control | Pinocchio | attitude | 0.00398° | 0.01° |
| ATT-11 | A turn with control moment gyros | Pinocchio | attitude | 0.0687° | 0.1° |
| ATT-12 | A swing that the gravity gradient holds | Tudat | attitude | 2.0e-10° | 0.05° |
| ATT-13 | A tumble in the gravity gradient | Tudat | attitude | 2.2e-10° | 0.05° |
| ATT-14 | The spin mode | Pinocchio | attitude | 7.5e-11° | 0.01° |
| ATT-15 | The momentum bias mode, with one wheel | Pinocchio | speed of the wheel | 4.9e-10 rad/s | 0.1 rad/s |
| ATT-16 | Detumbling with torque rods in the Earth's magnetic field | Orekit, Pinocchio | size of the body's rate | 0.00304 deg/s | 0.05 deg/s |
| ATT-17 | The pointing modes: orbit frames, Sun, Moon, ground station | Orekit | direction | 0.000139° | 0.05° |
| ATT-18 | Force and torque of the sunlight and the air on flat faces | Orekit | torque of the air | 0.155 % | 1 % |
| ATT-19 | The torque on a magnetic moment | Orekit | torque on the magnetic moment | 0.000607 % | 1 % |
| ATT-20 | An attitude timeline with four entries | Orekit | attitude at 9 times in four entries | 5.2e-5° | 0.05° |
| ATT-21 | Two booms, one with a motor and one with a spring and a latch | Pinocchio | attitude | 0.0369° | 0.1° |
| ATT-22 | Solar arrays that follow the Sun, with one axis and with two | Orekit | direction of the array with two axes | 0.297° | 0.5° |
| DOC-01 | Two docked spacecraft, and their separation | Pinocchio | attitude until the release | 0.00262° | 0.05° |
| CON-01 | Contact: a cube that bounces | SciPy | height over three seconds with 16 touches | 0.00221 m | 0.004 m |
| SHP-01 | Mass, centre of mass and inertia from the parts of a 3D model | MuJoCo | inertia, of the largest | 8.4e-7 % | 0.01 % |
| SHP-02 | What a part of the 3D model hides or shades | VTK | area toward each side, of the largest | 1.94 % | 3 % |
| SHP-03 | The same as SHP-01 for hollow parts, groups of parts and a joint that is turned | MuJoCo | inertia, of the largest | 1.0e-7 % | 0.01 % |

### Sensors

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| SEN-01 | The noise of star tracker, gyro, accelerometer and magnetometer | R | mean of the noise in units of its spread | 0.0331 | 0.0809 |
| SEN-02 | Coarse Sun sensors | Orekit | reading | 1.9e-8 | 0.0001 |
| SEN-03 | Fine Sun sensors | Orekit | angles | 4.4e-6° | 0.01° |
| SEN-04 | Accelerometers | Orekit | specific force, sensor acc | 8.1e-13 m/s^2 | 2.0e-10 m/s^2 |
| SEN-05 | GNSS receivers | R | mean of the noise in units of its spread | 0.037 | 0.0817 |
| SEN-06 | When the Sun, the Earth and the Moon blind a star tracker | Orekit | when the Earth starts and stops to blind them | 0.978 s | 2 s |
| SEN-07 | The errors of the navigation that the flight software reads | Orekit, R | samples outside the limits at the deciles | 0 samples | 0 samples |
| ENV-06 | A magnetometer along an orbit (World Magnetic Model) | Orekit | magnetic field along an orbit | 0.0124 nT | 50 nT |

### Control design, pointing and statistics

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| CTL-01 | The filters of a controller | python-control | numbers of the filter lead | 3.5e-12 | 1.0e-9 |
| CTL-02 | Margins and step response of a control loop | python-control | phase margin | 0.0074° | 0.2° |
| CTL-03 | Margins that are found with runs | python-control | predicted delay margin | 5.5e-11 % | 1.0e-4 % |
| CTL-04 | Jitter from an unbalanced wheel | Pinocchio | swing from the static imbalance | 0.0142 % | 2 % |
| CTL-05 | A controller given as matrices, on a body whose axes act on each other | python-control | phase margin | 0.0104° | 0.2° |
| PNT-01 | The factors of a pointing error budget | R | share of a sinusoid in a window | 0.000161 % | 0.01 % |
| STA-01 | The statistics of a Monte Carlo batch | R | sample and population standard deviation | 3.3e-12 | 1.0e-9 |
| STA-02 | The random draws of a Monte Carlo batch | R | mean of the noise in units of its spread | 0.0355 | 0.0798 |
| STA-03 | Latin hypercube samples, as McKay, Beckman and Conover defined them in 1979 | its definition | parts of the range without exactly one run | 0 parts | 0 parts |

### Space environment and re-entry

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| ENV-01 | Density of the air, NRLMSISE-00 | NRLMSISE-00, Orekit | density at 18 places, against Orekit | 1.02 % | 2 % |
| ENV-02 | Magnetic field, IGRF-14 | ppigrf | magnetic field IGRF-14 at 54 places and times | 0.108 nT | 1 nT |
| ENV-03 | Magnetic shells of the radiation belts | IRBEM, ppigrf | McIlwain's L | 0.368 % | 1 % |
| ENV-04 | Protons of the radiation belts, AP8 | IRBEM | flux of protons in the belts, solar maximum | 4.2e-10 % | 5 % |
| ENV-05 | Radiation dose behind a shield | IRBEM | dose of protons in four materials, shield shape sphere | 6.38 % | 10 % |
| ENV-07 | US Standard Atmosphere 1976 | Tudat | density of the US Standard Atmosphere 1976, 0 to 85 km | 0.0781 % | 1 % |
| REE-01 | The fall of a part to the ground, and the heat that it takes | Tudat | speed at the ground | 0.00252 % | 0.1 % |

### Power and heat

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| PWR-01 | Solar panel, load and battery through eclipses | TAT-C | charge of the battery over 12 hours (share of its capacity) | 0.0812 % | 1 % |
| THM-01 | A thermal network with a heater, a heat pipe and sunlight | ngspice | temperature of node battery | 0.995 K | 1.5 K |
| THM-02 | Conduction in a meshed box | CalculiX | temperature of each element, steady | 0.425 K | 0.5 K |
| THM-03 | View factors between two plates | pyViewFactor | view factors between two plates | 0.00502 | 0.01 |
| THM-04 | Two plates that heat each other | CalculiX | temperature of two plates that heat each other | 0.0572 K | 1 K |
| THM-05 | View factor of a planet | pyViewFactor | view factor from a plate to a planet | 0.000442 | 0.005 |
| THM-06 | The angle of the Sun to an orbit (beta) | Orekit | angle of the Sun to the orbit over a year | 0.984° | 1° |
| THM-07 | A power schedule | ngspice | temperature with a schedule of the power | 0.0642 K | 0.1 K |
| THM-08 | Heaters with a duty, a backup or a sensor elsewhere, and a blanket of foils | ngspice | temperature of node radiator | 0.361 K | 0.5 K |

### Operations

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| OPS-01 | The windows in which a target can be seen | Orekit | start and end of the windows of a target | 0.159 s | 0.5 s |
| OPS-02 | The plan, against the best one possible | HiGHS, SciPy | all pictures below the best possible plan | 0 pictures | 0 pictures |

### Files and firmware

| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |
|---|---|---|---|---|---|
| V-06 | Orbit files (CCSDS OEM) between the app and GMAT | GMAT | position that GMAT reads from the app's file | 0.00836 m | 0.01 m |
| FIL-01 | CCSDS OPM, OEM and AEM files, written and read | Orekit, oem | states of the OEM | 0.000211 m, m/s | 0.001 m, m/s |
| FIL-02 | CCSDS OMM files and two-line elements | Orekit, python-sgp4 | characters that differ in the second line | 0 characters | 0 characters |
| FIL-03 | CCSDS packets and their XTCE description | space_packet_parser | 246 values | 4.2e-11 | 1.0e-9 |
| FIL-04 | 3D models as glTF and OBJ files | VTK | boxes around the parts | 1.1e-7 m | 1.0e-6 m |
| FIL-05 | The circuits of coils and motors on the firmware bench | ngspice | mean current of each step | 3.1e-6 A | 0.001 A |

## Published values

These tests compare with numbers that others published. The documents of the payloads give the numbers side by side.

| Whose values | Test |
|---|---|
| Sentinel-2 MSI and Pléiades HiRI (ESA, CNES) | [`test_payloads.py`](../tests/test_payloads.py) |
| Landsat 8 TIRS (USGS, NASA) and CIRC (JAXA) | [`test_payload_infrared.py`](../tests/test_payload_infrared.py) |
| TerraSAR-X (DLR) and Sentinel-1 (ESA) | [`test_payload_radar.py`](../tests/test_payload_radar.py) |
| ITU-R M.2084 and M.2413 | [`test_payload_receiver.py`](../tests/test_payload_receiver.py) |
| Foelsche et al. 2011 and Kursinski et al. 1997 | [`test_payload_occultation.py`](../tests/test_payload_occultation.py) |
| Jason-3, Poseidon-3B and ICESat-2 | [`test_payload_altimeter.py`](../tests/test_payload_altimeter.py) |
| The Space-Based Visible sensor of MSX (Harrison and Chow 1996, Stokes et al. 1998) | [`test_payload_surveillance.py`](../tests/test_payload_surveillance.py) |
| Del Portillo et al. 2019 and ITU-R S.1528 | [`test_payload_broadband.py`](../tests/test_payload_broadband.py) |
| Proakis, "Digital Communications", and CCSDS 130.1-G | [`test_link_tables.py`](../tests/test_link_tables.py) |
| The ITU's validation examples of ITU-R P.676-13 | [`test_gaseous_attenuation.py`](../tests/test_gaseous_attenuation.py) |
| NIST SHIELDOSE-2 | [`test_shielding_dose.py`](../tests/test_shielding_dose.py) |
| NIST SHIELDOSE-2 | [`test_radiation_dose.py`](../tests/test_radiation_dose.py) |
| The AP8 and AE8 models of the NSSDC | [`test_trapped_radiation.py`](../tests/test_trapped_radiation.py) |
| Iridium, Globalstar, Galileo and Sentinel-2 as their operators describe them | [`test_coverage.py`](../tests/test_coverage.py) |

## Each setting

[The list of all settings](reference/validation-details.md#each-setting) gives the answer for each one.

| Answer | Settings |
|---|---|
| Used in a comparison with an outside program, with a value of its own | 321 |
| Used in a comparison with published values, with a value of its own | 129 |
| Took part in such a comparison with its first value | 70 |
| Changes no result: a name, a note, a colour, a section | 321 |
| Says how a run is carried out, not what it computes | 52 |
| Only the project's own tests check it. No outside comparison | 477 |

## Faults that were found

| Number | What was wrong | How much | Now |
|---|---|---|---|
| EV-1 | Eclipses take the Earth as a sphere | An eclipse in a low orbit starts up to 6 s early and ends up to 6 s late | A limitation. The comparison with a sphere agrees within 0.5 s |
| EV-2 | A Lambert transfer with whole turns flew the first of two solutions | A burn of 3.78 km/s in place of 1.05 km/s | Fixed |
| EV-3 | An orbit around Jupiter also felt the mass of its moons | 1480 km after a day in a low orbit | Fixed |
| EV-4 | Rounded gravity constants of Mercury, Mars and Venus | 4.6, 0.8 and 0.03 km after a day | Fixed |
| EV-5 | The recorded angles and speeds of control moment gyros are one step late | 0.07° of attitude at a step of 0.01 s | A limitation: Basilisk writes them before the step |
| EV-6 | The design page said that some control loops have no limit of their gain | The true limit was 12 to 28 dB | Fixed |
| EV-7 | The Sun for the eclipses of an imported orbit, and for a thermal case at a beta angle, stood in the axes of the date | 0.37° in 2026 | Fixed |
| EV-8 | The planner's windows of a target were too short | Up to half a step at each end, 5 s at a step of 10 s | Fixed |
| EV-9 | Orbit files with more than 16 digits in a number are refused | No number is wrong. The standard allows 16 | Unchanged |
| EV-10 | The heights of the US Standard Atmosphere 1976 were geopotential altitudes | Air too thin by 1 % at 20 km and 15 % at 80 km | Fixed |
| EV-11 | The NRLMSISE-00 atmosphere takes the magnetic index of the day, and not that of the last hours | In the storm of 2024-05-11, up to 8 % of the density at 400 km and 33 % at 800 km | A limitation. It is the model's standard setting, and Orekit's |

[Changes to computed results](changes.md) gives the values before and after each fix.

## The outside programs

Thank you to the people who made these programs and made them public. SpaceMissionStudio does not contain them. Only their results are in the repository. Names and trademarks belong to their owners.

| Program | What it is, and who makes it | Used here as | Licence |
|---|---|---|---|
| [GMAT](https://sourceforge.net/projects/gmat/) | General Mission Analysis Tool, NASA Goddard Space Flight Center and contributors | GMAT R2026a | Apache-2.0 |
| [Orekit](https://www.orekit.org/) | Orbit library, CS GROUP and contributors. Used through orekit-jpype by Petrus Hyvönen | Orekit 13.1.9.1; Pinocchio 4.1.0 in the field of Orekit | Apache-2.0 |
| [Tudat](https://docs.tudat.space/) | Astrodynamics toolbox, Delft University of Technology | Tudat (tudatpy) 1.1.0 | BSD-3-Clause |
| [TAT-C](https://github.com/code-lab-org/tatc) | Tradespace Analysis Tool for Constellations, Paul T. Grogan and contributors | TAT-C 3.13.0 | BSD-3-Clause |
| [Pinocchio](https://github.com/stack-of-tasks/pinocchio) | Dynamics of bodies with joints, CNRS, Inria and contributors | Pinocchio 4.1.0; Pinocchio 4.1.0 in the field of Orekit | BSD-2-Clause |
| [MuJoCo](https://github.com/google-deepmind/mujoco) | Physics engine, Google DeepMind | MuJoCo 4.2.0 | Apache-2.0 |
| [CalculiX](https://www.calculix.de/) | Finite elements, Guido Dhondt and Klaus Wittig | CalculiX 2.24 | GPL-2.0-or-later |
| [ngspice](https://ngspice.sourceforge.io/) | Circuit simulator, the ngspice team | ngspice 41 | BSD-3-Clause |
| [pyViewFactor](https://gitlab.com/arep-dev/pyViewFactor/) | View factors, Mateusz Bogdan and Edouard Walther, AREP | pyViewFactor 1.1.1 | MIT |
| [VTK](https://vtk.org/) | Visualization Toolkit, Kitware and contributors. Used also through PyVista by the PyVista developers | VTK 9.7.3 | BSD-3-Clause; PyVista: MIT |
| [python-control](https://python-control.org/) | Control systems library, the python-control developers | python-control 0.10.2 | BSD-3-Clause |
| [R](https://www.r-project.org/) | Statistics, the R Core Team | R 4.6.2 | GPL-2.0-or-later |
| [HiGHS](https://highs.dev/) | Optimisation solver, the HiGHS team, University of Edinburgh. Used through SciPy | HiGHS in SciPy 1.18.1 | MIT |
| [SciPy](https://scipy.org/) | Scientific computing, the SciPy developers | HiGHS in SciPy 1.18.1; SciPy 1.18.1 | BSD-3-Clause |
| [IRBEM](https://github.com/PRBEM/IRBEM) | Library of the radiation belts with AP8 and SHIELDOSE-2, the IRBEM team. Used through SpacePy, Triad National Security and the SpacePy team | AP8 and AE8 of IRBEM, in SpacePy 0.8.0; IRBEM, in SpacePy 0.8.0; SHIELDOSE-2 of IRBEM, in SpacePy 0.8.0 | LGPL-3.0; SpacePy: its own, like Python's |
| [NRLMSISE-00](https://github.com/swxtrec/pymsis) | Model of the US Naval Research Laboratory. Used through pymsis by Greg Lucas | NRLMSISE-00 of the NRL, in pymsis 0.13.0 | MIT (pymsis) |
| [ppigrf](https://github.com/IAGA-VMOD/ppigrf) | The IGRF field, Karl M. Laundal, for the IAGA | ppigrf 2.2.0 (IGRF-14) | MIT |
| [ITU-Rpy](https://github.com/inigodelportillo/ITU-Rpy) | The ITU-R recommendations, Inigo del Portillo | ITU-Rpy 0.5.1, Recommendation ITU-R P.676-13, Annex 2 | MIT |
| [polyhedral-gravity](https://github.com/esa/polyhedral-gravity-model) | Gravity of a shape, Jonas Schuhmacher and others, with ESA. The turn of Eros is from NAIF's SPICE through SpiceyPy by Andrew Annex | polyhedral-gravity 3.4.1 with SpiceyPy 8.5.0 | GPL-3.0; SpiceyPy: MIT |
| [python-sgp4](https://github.com/brandon-rhodes/python-sgp4) | SGP4, Brandon Rhodes, after Vallado and others | python-sgp4 2.27 | MIT |
| [oem](https://github.com/bradsease/oem) | Reader of orbit files, Brad Sease | oem 1.0.1 | MIT |
| [space_packet_parser](https://github.com/lasp/space_packet_parser) | Reader of CCSDS packets, LASP, University of Colorado Boulder | space_packet_parser 6.2.0 | BSD-3-Clause |
| [ERFA](https://github.com/liberfa/erfa) | Essential Routines for Fundamental Astronomy, from the IAU's SOFA library, with the Earth orientation data of the IERS | pyerfa, and the IERS 20 C04 series | BSD-3-Clause |
| [Vallado](https://celestrak.org/software/vallado-sw.php) | Fundamentals of Astrodynamics and Applications, D. A. Vallado: a worked example | the example of 2004-04-06 | a book |

Programs that could not be used here:

- ESATAN-TMS and Thermal Desktop (SINDA), for heat: they need a licence that the project does not have.
- DRAMA of ESA and DAS of NASA, for re-entry: one gets them on request only.
- STK and FreeFlyer, for missions: they need a licence that the project does not have.
- Horizons of JPL, for the places of planets: its server could not be reached.

## Do it again

- To run the comparisons: `python -m pytest tests/validation` in the folder `SpaceMissionStudio`. The stored results of the other programs are enough for that.
- To make the results of the other programs again, see [the guide of the reference programs](../compliance/validation/external/README.md).

The differences on this page were measured on 2027-01-02 with Basilisk 2.13.0.
