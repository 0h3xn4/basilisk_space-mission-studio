# Validation: all differences and settings

<!-- Made by compliance/tools/build_validation_report.py. Change compliance/validation/external/catalogue.py, registry.py or the tool. -->

This page has the details of [Validation against other programs](../validation.md): each measured difference, and the answer for each setting of a scenario. The [disclaimer](../disclaimer.md) applies.

## Each difference

A difference in percent is relative to the other program's value.

### Time, the Earth and the planets

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| V-01 time scales | TAI minus UTC | 1.5e-7 s | 2.0e-6 s | GMAT |
| V-01 time scales | TDB minus TT | 3.4e-5 s | 5.0e-5 s | GMAT |
| V-01 time scales | TT minus TAI | 1.1e-7 s | 2.0e-6 s | GMAT |
| V-02 turning Earth | a worked example of a textbook | 0.365 m | 1 m | Vallado |
| V-02 turning Earth | place on the ground at 882 times from 1990 to 2026 | 0.425 m | 1 m | ERFA |
| TIM-01 | TAI minus UTC | 0 s | 1.0e-9 s | Orekit |
| TIM-02 | axes of jupiter barycenter | 2.3e-5° | 0.05° | Orekit |
| TIM-02 | axes of mars | 4.8e-5° | 0.05° | Orekit |
| TIM-02 | axes of mercury | 2.7e-5° | 0.05° | Orekit |
| TIM-02 | axes of moon | 4.8e-5° | 0.05° | Orekit |
| TIM-02 | axes of venus | 0° | 0.05° | Orekit |

### Orbits

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| V-04 propagation | position, 400 km orbit, drag in the air of NRLMSISE-00, 1 day | 780 m | 1600 m | GMAT |
| V-04 propagation | position, 400 km orbit, the Earth as a point | 0.00358 m | 0.05 m | GMAT |
| V-04 propagation | position, 400 km orbit, the Earth's field to degree 20 | 0.136 m | 1 m | GMAT |
| V-04 propagation | position, geostationary height, also the push of the sunlight, 7 days | 0.0131 m | 10 m | GMAT |
| V-04 propagation | position, geostationary height, pull of the Sun and the Moon, 7 days | 0.00898 m | 1 m | GMAT |
| ORB-01 | position, Jupiter's field JUP365 to degree 10, 3500 km near-polar orbit | 4.52 m | 10 m | Orekit |
| ORB-01 | position, Mars's field GGM2B to degree and order 50, 400 km near-polar orbit | 0.0125 m | 1 m | GMAT |
| ORB-01 | position, Mercury's field HgM008 to degree and order 50, 400 km near-polar orbit | 11.6 m | 50 m | Orekit |
| ORB-01 | position, Venus's field MGNP180U to degree and order 50, 300 km near-polar orbit | 0.0289 m | 1 m | GMAT |
| ORB-01 | position, the Moon's field GRGM900C to degree and order 60, 100 km near-polar orbit | 2.56 m | 10 m | GMAT |
| ORB-02 | position, the Earth's field GGM03S to degree 12 and order 4, 400 km orbit | 0.114 m | 1 m | GMAT |
| ORB-03 | position, a 100-day orbit around the Sun with the pull of Venus, the Earth, Mars and Jupiter | 98.7 m | 1000 m | GMAT |
| ORB-04 | position, a geostationary orbit without control for 30 days: field 10 x 10, Sun, Moon and sunlight pressure | 0.274 m | 100 m | GMAT |
| ORB-05 | position, a very elliptical orbit for 7 days: field 20 x 20, Sun and Moon | 16.2 m | 30 m | GMAT |
| ORB-06 | position, drag with the Jacchia-Roberts atmosphere and the observed Sun of 2024, 400 km | 500 m | 1600 m | GMAT |
| ORB-11 | start and end of eclipses, geo, Earth as a sphere | 2.36 s | 5.1 s | Orekit |
| ORB-11 | start and end of eclipses, geo, GMAT's Earth an ellipsoid | 2.35 s | 10 s | GMAT |
| ORB-11 | start and end of eclipses, leo, Earth as a sphere | 0.5 s | 1.1 s | Orekit |
| ORB-11 | start and end of eclipses, leo, GMAT's Earth an ellipsoid | 5.62 s | 10 s | GMAT |
| ORB-25 | force of the Earth's light at each time (relative to the largest) | 15.9 % | 25 % | Orekit |
| ORB-25 | mean force of the Earth's light over an orbit | 0.188 % | 15 % | Orekit |
| ORB-34 integrators | order of euler, less 1 | 0.0982 % | 10 % | Orekit |
| ORB-34 integrators | order of rk2, less 2 | 0.000602 | 0.1 | Orekit |
| ORB-34 integrators | position after six hours, dp87, step of 10 s | 5.1e-5 m | 0.01 m | Orekit |
| ORB-34 integrators | position after six hours, rkf45, step of 10 s | 0.00297 m | 0.01 m | Orekit |
| ORB-34 integrators | position after six hours, rkf78, step of 10 s | 5.1e-5 m | 0.01 m | Orekit |
| ORB-35 orbit of Eros | position in six hours, 30 km from the centre | 2.3e-5 m | 1 m | polyhedral-gravity |
| ORB-36 drag | position after a day | 0.0872 m | 50 m | Orekit |
| ORB-36 sunlight | position after a day | 19.9 m | 50 m | Orekit |

### Burns and the Mission Sequence

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| ORB-07 | position after impulses in three frames | 0.0026 m | 1 m | GMAT |
| ORB-07 | speed one coast after the last impulse | 3.7e-7 m/s | 0.001 m/s | GMAT |
| ORB-08 | position, 100 min after the burn, thrust frame | 72.2 m | 300 m | GMAT |
| ORB-08 | position, 100 min after the burn, thrust inertial | 5.09 m | 300 m | GMAT |
| ORB-09 | position with a small thrust for two days | 254 m | 1500 m | GMAT |
| ORB-09 | propellant left | 3.2e-10 kg | 0.001 kg | GMAT |
| ORB-10 | stop time, apoapsis | 0.365 s | 0.55 s | GMAT |
| ORB-10 | stop time, ascending node | 0.295 s | 0.55 s | GMAT |
| ORB-10 | stop time, descending node | 0.0942 s | 0.55 s | GMAT |
| ORB-10 | stop time, distance falling | 0.496 s | 0.55 s | GMAT |
| ORB-10 | stop time, distance rising | 0.233 s | 0.55 s | GMAT |
| ORB-10 | stop time, latitude northbound | 0.306 s | 0.55 s | GMAT |
| ORB-10 | stop time, latitude southbound | 0.244 s | 0.55 s | GMAT |
| ORB-10 | stop time, periapsis | 0.195 s | 0.55 s | GMAT |
| ORB-10 | stop time, true anomaly | 0.261 s | 0.55 s | GMAT |
| ORB-24 | distance from the target at arrival | 1.2e-6 m | 10 m | Orekit, Tudat |
| ORB-24 | speed after the burn | 5.3e-9 m/s | 0.01 m/s | Orekit, Tudat |
| SOL-01 solve | size of the two burns | 8.9e-7 m/s | 0.001 m/s | GMAT |

### Orbit tools

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| ORB-12 | angles of the classical elements | 5.1e-10° | 0.001° | GMAT |
| ORB-12 | semi-major axis and eccentricity | 8.3e-11 % | 1.0e-5 % | GMAT |
| ORB-13 | mean inclination and node | 0.0016° | 0.003° | GMAT |
| ORB-13 | mean perigee height | 0.808 km | 1 km | GMAT |
| ORB-13 | mean semi-major axis | 0.52 km | 1 km | GMAT |
| ORB-20 | position from two-line elements | 0.2 m | 1 m | Orekit |
| ORB-20 | speed from two-line elements | 0.000299 m/s | 0.001 m/s | Orekit |
| ORB-21 | node and argument of latitude of 24 satellites | 0° | 1.0e-6° | Orekit |
| ORB-22 | mass ratio of the primaries | 2.2e-5 % | 0.002 % | Orekit |
| ORB-22 | period of a Lyapunov orbit | 4.9e-9 % | 1.0e-5 % | Orekit |
| ORB-22 | period of a halo orbit | 6.9e-6 % | 1.0e-5 % | Orekit |
| ORB-22 | speed at the start of a halo orbit (part of the primaries' speed) | 2.2e-8 | 1.0e-7 | Orekit |
| ORB-22 | start of a Lyapunov orbit (part of the primaries' distance and speed) | 2.2e-11 | 1.0e-7 | Orekit |
| ORB-22 | start of a halo orbit (part of the primaries' distance) | 4.9e-9 | 1.0e-8 | Orekit |
| ORB-23 | position in the chief's frame | 1.9e-7 m | 0.1 m | Orekit |
| ORB-23 | speed in the chief's frame | 1.0e-10 m/s | 0.001 m/s | Orekit |
| ORB-30 orbit design | Sun-synchronous inclination | 6.9e-5° | 0.002° | Orekit |
| ORB-30 orbit design | eccentricity that holds the perigee | 7.8e-7 | 2.0e-5 | Orekit |
| ORB-30 orbit design | mean semi-major axis of a track that repeats | 0.000557 km | 0.05 km | Orekit |
| ORB-31 lifetime | days to re-entry, circular, of 17.0 days | 0.0926 % | 1 % | Orekit |
| ORB-31 lifetime | days to re-entry, eccentric, of 88.7 days | 0.689 % | 1 % | Orekit |
| ORB-31 lifetime | days to re-entry, observed sun, of 48.3 days | 0.0479 % | 1 % | Orekit |
| ORB-32 orbit knowledge | standard deviation of the position, angles | 0.359 % | 2 % | Orekit |
| ORB-32 orbit knowledge | standard deviation of the position, gnss | 0.00135 % | 2 % | Orekit |
| ORB-32 orbit knowledge | standard deviation of the position, range and rate | 0.515 % | 2 % | Orekit |
| ORB-33 two-line elements fitted to a path | drag term B* | 0.0169 % | 2 % | Orekit |
| ORB-33 two-line elements fitted to a path | eccentricity | 1.6e-9 | 1.0e-6 | Orekit |
| ORB-33 two-line elements fitted to a path | inclination and node | 3.6e-7° | 0.0001° | Orekit |
| ORB-33 two-line elements fitted to a path | mean motion | 9.2e-11 | 1.0e-7 | Orekit |
| ORB-33 two-line elements fitted to a path | perigee and anomaly together | 3.4e-7° | 0.0001° | Orekit |
| SKP-01 geostationary station keeping | east-west, 1.95 m/s in a year, more than the least | 45 % | 75 % | Orekit |
| SKP-01 geostationary station keeping | north-south, 44.1 m/s in a year | 2.56 % | 5 % | Orekit |
| SKP-02 station keeping at 400 km | speed given in 14 days | 0.549 % | 2 % | Orekit |

### Ground stations, links and coverage

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| V-05 passes | start and end of 5 passes over Berlin in a day | 0.0805 s | 1 s | GMAT |
| LNK-01 | elevation seen from a ground station | 0.000167° | 0.02° | Orekit |
| LNK-01 | slant range seen from a ground station | 1.22 m | 200 m | Orekit |
| LNK-01 | start and end of passes | 4.82 s | 10.1 s | Orekit |
| LNK-02 | carrier to noise density | 0.000833 dB | 0.001 dB | TAT-C |
| LNK-02 | energy per bit to noise density | 0.000833 dB | 0.001 dB | TAT-C |
| LNK-02 | free-space loss | 4.4e-10 dB | 0.001 dB | TAT-C |
| LNK-03 | loss in the gases of the air | 3.7e-10 % | 1.0e-4 % | ITU-Rpy |
| LNK-04 | data sent between two spacecraft (relative to the rate times the view) | 0.0147 % | 0.5 % | Orekit |
| LNK-04 | doppler between two spacecraft | 0.00383 Hz | 0.01 Hz | Orekit |
| LNK-04 | light time between two spacecraft | 5.0e-13 s | 1.0e-8 s | Orekit |
| LNK-04 | range between two spacecraft | 5.0e-5 m | 1 m | Orekit |
| LNK-04 | start and end of the view between two spacecraft | 8.66 s | 10.1 s | Orekit |
| LNK-05 | smallest angle to the Sun | 1.0e-5° | 0.01° | Orekit |
| LNK-05 | start and end of Sun outages | 0.106 s | 1 s | Orekit |
| LNK-06 | data left on board | 0.059 % | 1 % | Orekit |
| LNK-06 | data sent to the ground (relative to the rate times the passes) | 0.294 % | 1 % | Orekit |
| COV-01 | longest gap of each place | 0.0424 s | 2 s | TAT-C |
| COV-01 | mean gap of each place | 0.0384 s | 2 s | TAT-C |
| COV-01 | number of accesses of each place | 0 | 0 | TAT-C |
| COV-01 | time in view of each place in 5 days | 0.613 s | 5 s | TAT-C |
| COV-02 | accesses missed or too many, of all places and payloads | 0 | 0 | Orekit |
| COV-02 | first access of each place | 0.0675 s | 2 s | Orekit |
| COV-02 | longest gap of each place | 0.0669 s | 2 s | Orekit |
| COV-02 | mean gap of each place | 0.0404 s | 2 s | Orekit |
| COV-02 | time in view of each place in 10 days | 0.735 s | 2 s | Orekit |

### Attitude and moving parts

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| ATT-01 rigid | attitude | 2.0e-10° | 0.0001° | Pinocchio |
| ATT-01 rigid | body rate | 5.2e-12 deg/s | 2.0e-5 deg/s | Pinocchio |
| ATT-02 flexible panel | attitude | 1.3e-10° | 0.001° | Pinocchio |
| ATT-02 flexible panel | body rate | 8.4e-11 deg/s | 0.0002 deg/s | Pinocchio |
| ATT-03 slosh spring | attitude | 1.6e-10° | 0.001° | Pinocchio |
| ATT-03 slosh spring | body rate | 3.6e-12 deg/s | 0.0002 deg/s | Pinocchio |
| ATT-04 slosh pendulum | attitude | 1.0e-10° | 0.001° | Pinocchio |
| ATT-04 slosh pendulum | body rate | 3.1e-12 deg/s | 0.0002 deg/s | Pinocchio |
| ATT-05 arm | attitude | 0.0249° | 0.1° | Pinocchio |
| ATT-05 arm | body rate | 0.00119 deg/s | 0.02 deg/s | Pinocchio |
| ATT-06 boom | attitude | 0.0487° | 0.1° | Pinocchio |
| ATT-06 boom | body rate | 0.00143 deg/s | 0.02 deg/s | Pinocchio |
| ATT-07 spring latch | attitude | 0.0498° | 0.3° | Pinocchio |
| ATT-07 spring latch | body rate | 0.00784 deg/s | 0.06 deg/s | Pinocchio |
| ATT-08 wheels | attitude | 9.0e-11° | 0.01° | Pinocchio |
| ATT-08 wheels | speeds of the wheels | 4.3e-10 rad/s | 0.1 rad/s | Pinocchio |
| ATT-09 wheels limited | attitude | 7.1e-11° | 0.01° | Pinocchio |
| ATT-09 wheels limited | speeds of the wheels | 5.3e-11 rad/s | 0.1 rad/s | Pinocchio |
| ATT-10 wheels integral | attitude | 0.00398° | 0.01° | Pinocchio |
| ATT-10 wheels integral | speeds of the wheels | 0.0203 rad/s | 0.1 rad/s | Pinocchio |
| ATT-11 cmg | angles of the gimbals | 0.114° | 0.3° | Pinocchio |
| ATT-11 cmg | attitude | 0.0687° | 0.1° | Pinocchio |
| ATT-12 gradient swing | attitude | 2.0e-10° | 0.05° | Tudat |
| ATT-13 gradient tumble | attitude | 2.2e-10° | 0.05° | Tudat |
| ATT-14 spin | attitude | 7.5e-11° | 0.01° | Pinocchio |
| ATT-15 momentum bias | attitude | 1.9e-10° | 0.05° | Pinocchio |
| ATT-15 momentum bias | speed of the wheel | 4.9e-10 rad/s | 0.1 rad/s | Pinocchio |
| ATT-16 detumble | size of the body's rate | 0.00304 deg/s | 0.05 deg/s | Orekit, Pinocchio |
| ATT-17 pointing hillPoint | direction | 3.2e-5° | 0.05° | Orekit |
| ATT-17 pointing moon | direction | 1.2e-5° | 0.05° | Orekit |
| ATT-17 pointing station | direction | 0.000117° | 0.05° | Orekit |
| ATT-17 pointing sun | direction | 0.000139° | 0.05° | Orekit |
| ATT-17 pointing velocityPoint | direction | 2.0e-5° | 0.05° | Orekit |
| ATT-18 faces | force of the air | 0.038 % | 1 % | Orekit |
| ATT-18 faces | force of the sunlight | 5.1e-6 % | 1 % | Orekit |
| ATT-18 faces | torque of the air | 0.155 % | 1 % | Orekit |
| ATT-18 faces | torque of the sunlight | 1.1e-5 % | 1 % | Orekit |
| ATT-19 magnetic moment | torque on the magnetic moment | 0.000607 % | 1 % | Orekit |
| ATT-20 attitude timeline | attitude at 9 times in four entries | 5.2e-5° | 0.05° | Orekit |
| ATT-21 two booms | attitude | 0.0369° | 0.1° | Pinocchio |
| ATT-21 two booms | body rate | 0.000461 deg/s | 0.02 deg/s | Pinocchio |
| ATT-22 solar array drives | direction of the array with one axis | 0.000652° | 0.01° | Orekit |
| ATT-22 solar array drives | direction of the array with two axes | 0.297° | 0.5° | Orekit |
| DOC-01 docked pair | attitude until the release | 0.00262° | 0.05° | Pinocchio |
| DOC-01 docked pair | speed of the two from each other after the release | 1.2e-6 m/s | 0.0005 m/s | Pinocchio |
| CON-01 contact | height over three seconds with 16 touches | 0.00221 m | 0.004 m | SciPy |
| SHP-01 parts put together | center of mass | 7.0e-11 m | 1.0e-5 m | MuJoCo |
| SHP-01 parts put together | inertia, of the largest | 8.4e-7 % | 0.01 % | MuJoCo |
| SHP-01 parts put together | mass | 0 kg | 1.0e-9 kg | MuJoCo |
| SHP-02 rays and shadows | area toward each side, of the largest | 1.94 % | 3 % | VTK |
| SHP-02 rays and shadows | distance to the part | 1.7e-5 m | 0.001 m | VTK |
| SHP-02 rays and shadows | hidden share of a cone of view | 0.116 % | 0.5 % | VTK |
| SHP-02 rays and shadows | rays that meet another part | 0 rays | 0 rays | VTK |
| SHP-02 rays and shadows | shaded share of the top of the bus | 0.0469 % | 0.5 % | VTK |
| SHP-03 groups on a joint | center of mass | 1.6e-13 m | 1.0e-5 m | MuJoCo |
| SHP-03 groups on a joint | inertia, of the largest | 1.0e-7 % | 0.01 % | MuJoCo |
| SHP-03 groups on a joint | mass | 0 kg | 1.0e-9 kg | MuJoCo |

### Sensors

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| SEN-01 accelerometer | mean of the noise in units of its spread | 0.0226 | 0.0806 | R |
| SEN-01 accelerometer | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-01 accelerometer | spread of the noise over its setting, less 1 | 1.36 % | 5.75 % | R |
| SEN-01 gyro | mean of the noise in units of its spread | 0.022 | 0.0802 | R |
| SEN-01 gyro | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-01 gyro | spread of the noise over its setting, less 1 | 1.53 % | 5.75 % | R |
| SEN-01 magnetometer | mean of the noise in units of its spread | 0.0331 | 0.0809 | R |
| SEN-01 magnetometer | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-01 magnetometer | spread of the noise over its setting, less 1 | 1.85 % | 5.75 % | R |
| SEN-01 star tracker | mean of the noise in units of its spread | 0.0131 | 0.0806 | R |
| SEN-01 star tracker | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-01 star tracker | spread of the noise over its setting, less 1 | 1.8 % | 5.75 % | R |
| SEN-02 coarse sun sensor | reading | 1.9e-8 | 0.0001 | Orekit |
| SEN-02 coarse sun sensor | reading away from the Sun | 0 | 1.0e-12 | Orekit |
| SEN-03 fine sun sensor | angles | 4.4e-6° | 0.01° | Orekit |
| SEN-03 fine sun sensor | angles in steps of 0.1 deg | 0° | 0.1° | Orekit |
| SEN-04 accelerometer | specific force, sensor acc | 8.1e-13 m/s^2 | 2.0e-10 m/s^2 | Orekit |
| SEN-04 accelerometer | specific force, sensor imu | 8.1e-13 m/s^2 | 2.0e-10 m/s^2 | Orekit |
| SEN-05 GNSS position | mean of the noise in units of its spread | 0.0327 | 0.0827 | R |
| SEN-05 GNSS position | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-05 GNSS position | spread of the noise over its setting, less 1 | 2.35 % | 5.75 % | R |
| SEN-05 GNSS velocity | mean of the noise in units of its spread | 0.037 | 0.0817 | R |
| SEN-05 GNSS velocity | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| SEN-05 GNSS velocity | spread of the noise over its setting, less 1 | 1.12 % | 5.75 % | R |
| SEN-06 blinding of star trackers | when the Earth starts and stops to blind them | 0.978 s | 2 s | Orekit |
| SEN-06 blinding of star trackers | when the Moon starts and stops to blind them | 0.976 s | 2 s | Orekit |
| SEN-06 blinding of star trackers | when the Sun starts and stops to blind them | 0.929 s | 2 s | Orekit |
| SEN-07 navigation errors | samples outside the limits at the deciles | 0 samples | 0 samples | Orekit, R |
| ENV-06 | magnetic field along an orbit | 0.0124 nT | 50 nT | Orekit |

### Control design, pointing and statistics

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| CTL-01 filters | numbers of the filter lag | 4.0e-13 | 1.0e-9 | python-control |
| CTL-01 filters | numbers of the filter lead | 3.5e-12 | 1.0e-9 | python-control |
| CTL-01 filters | numbers of the filter low pass | 4.3e-13 | 1.0e-9 | python-control |
| CTL-01 filters | numbers of the filter low pass 2 | 1.7e-13 | 1.0e-9 | python-control |
| CTL-01 filters | numbers of the filter notch | 4.2e-13 | 1.0e-9 | python-control |
| CTL-02 loop pd | crossover | 0.00135 % | 0.5 % | python-control |
| CTL-02 loop pd | delay margin | 0.00551 % | 1 % | python-control |
| CTL-02 loop pd | gain margin | 3.6e-8 dB | 0.1 dB | python-control |
| CTL-02 loop pd | least gain | 0 dB | 0.2 dB | python-control |
| CTL-02 loop pd | overshoot | 0 | 1.0e-6 | python-control |
| CTL-02 loop pd | phase margin | 0.00354° | 0.2° | python-control |
| CTL-02 loop pd | settling time | 3.6e-15 s | 0.101 s | python-control |
| CTL-02 loop pid_filtered | crossover | 0.00133 % | 0.5 % | python-control |
| CTL-02 loop pid_filtered | delay margin | 0.0097 % | 1 % | python-control |
| CTL-02 loop pid_filtered | gain margin | 0.000755 dB | 0.1 dB | python-control |
| CTL-02 loop pid_filtered | least gain | 0.00181 dB | 0.2 dB | python-control |
| CTL-02 loop pid_filtered | overshoot | 4.3e-13 | 1.0e-6 | python-control |
| CTL-02 loop pid_filtered | phase margin | 0.00646° | 0.2° | python-control |
| CTL-02 loop pid_filtered | settling time | 1.4e-14 s | 0.101 s | python-control |
| CTL-02 loop slow_step | crossover | 0.00128 % | 0.5 % | python-control |
| CTL-02 loop slow_step | delay margin | 0.0112 % | 1 % | python-control |
| CTL-02 loop slow_step | gain margin | 0.000463 dB | 0.1 dB | python-control |
| CTL-02 loop slow_step | least gain | 0 dB | 0.2 dB | python-control |
| CTL-02 loop slow_step | overshoot | 0 | 1.0e-6 | python-control |
| CTL-02 loop slow_step | phase margin | 0.0074° | 0.2° | python-control |
| CTL-02 loop slow_step | settling time | 0 s | 0.303 s | python-control |
| CTL-03 margins of a run | delay margin | 0 steps | 1 steps | python-control |
| CTL-03 margins of a run | gain margin outside its two runs | 0 dB | 0.5 dB | python-control |
| CTL-03 margins of a run | predicted delay margin | 5.5e-11 % | 1.0e-4 % | python-control |
| CTL-03 margins of a run | predicted phase margin | 1.9e-11° | 0.0001° | python-control |
| CTL-04 wheel jitter | swing from the dynamic imbalance | 0.0134 % | 2 % | Pinocchio |
| CTL-04 wheel jitter | swing from the static imbalance | 0.0142 % | 2 % | Pinocchio |
| CTL-05 gain matrix | crossover | 0.00139 % | 0.5 % | python-control |
| CTL-05 gain matrix | delay margin | 0.00581 % | 1 % | python-control |
| CTL-05 gain matrix | gain margin | 5.7e-8 dB | 0.1 dB | python-control |
| CTL-05 gain matrix | least gain | 0 dB | 0.2 dB | python-control |
| CTL-05 gain matrix | overshoot | 0 | 1.0e-6 | python-control |
| CTL-05 gain matrix | phase margin | 0.00373° | 0.2° | python-control |
| CTL-05 gain matrix | settling time | 3.6e-15 s | 0.101 s | python-control |
| CTL-05 gain matrix integral | crossover | 0.00134 % | 0.5 % | python-control |
| CTL-05 gain matrix integral | delay margin | 0.00595 % | 1 % | python-control |
| CTL-05 gain matrix integral | gain margin | 5.7e-8 dB | 0.1 dB | python-control |
| CTL-05 gain matrix integral | least gain | 0.00244 dB | 0.2 dB | python-control |
| CTL-05 gain matrix integral | overshoot | 2.1e-13 | 1.0e-6 | python-control |
| CTL-05 gain matrix integral | phase margin | 0.00379° | 0.2° | python-control |
| CTL-05 gain matrix integral | settling time | 0 s | 0.101 s | python-control |
| CTL-05 sampled states | crossover | 0.000654 % | 0.5 % | python-control |
| CTL-05 sampled states | delay margin | 0.0163 % | 1 % | python-control |
| CTL-05 sampled states | gain margin | 0.00332 dB | 0.1 dB | python-control |
| CTL-05 sampled states | least gain | 0.00755 dB | 0.2 dB | python-control |
| CTL-05 sampled states | overshoot | 7.2e-15 | 1.0e-6 | python-control |
| CTL-05 sampled states | phase margin | 0.0104° | 0.2° | python-control |
| CTL-05 sampled states | settling time | 1.4e-14 s | 0.202 s | python-control |
| CTL-05 states | crossover | 0.000848 % | 0.5 % | python-control |
| CTL-05 states | delay margin | 0.00973 % | 1 % | python-control |
| CTL-05 states | gain margin | 0.000794 dB | 0.1 dB | python-control |
| CTL-05 states | least gain | 0.00607 dB | 0.2 dB | python-control |
| CTL-05 states | overshoot | 2.5e-14 | 1.0e-6 | python-control |
| CTL-05 states | phase margin | 0.00711° | 0.2° | python-control |
| CTL-05 states | settling time | 0 s | 0.101 s | python-control |
| PNT-01 pointing budget | factor about one axis | 3.4e-12 | 1.0e-9 | R |
| PNT-01 pointing budget | factor of a cone | 3.6e-12 | 1.0e-9 | R |
| PNT-01 pointing budget | share of a sinusoid in a window | 0.000161 % | 0.01 % | R |
| STA-01 statistics of a batch | Pearson's and Spearman's correlation | 3.1e-13 | 1.0e-9 | R |
| STA-01 statistics of a batch | percentiles | 1.8e-15 | 1.0e-9 | R |
| STA-01 statistics of a batch | runs needed to show a probability | 0 runs | 0 runs | R |
| STA-01 statistics of a batch | sample and population standard deviation | 3.3e-12 | 1.0e-9 | R |
| STA-01 statistics of a batch | upper Clopper-Pearson bound of a probability | 4.9e-13 | 1.0e-9 | R |
| STA-02 draws of angular_rate_bn_b (normal) | mean of the noise in units of its spread | 0.0215 | 0.0816 | R |
| STA-02 draws of angular_rate_bn_b (normal) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of angular_rate_bn_b (normal) | spread of the noise over its setting, less 1 | 1.01 % | 5.75 % | R |
| STA-02 draws of angular_rate_bn_b (uniform) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of center_of_mass_b_m (normal) | mean of the noise in units of its spread | 0.0215 | 0.0816 | R |
| STA-02 draws of center_of_mass_b_m (normal) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of center_of_mass_b_m (normal) | spread of the noise over its setting, less 1 | 1.01 % | 5.75 % | R |
| STA-02 draws of center_of_mass_b_m (uniform) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of drag_coeff (normal) | mean of the noise in units of its spread | 0.0355 | 0.0798 | R |
| STA-02 draws of drag_coeff (normal) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of drag_coeff (normal) | spread of the noise over its setting, less 1 | 1.23 % | 5.75 % | R |
| STA-02 draws of drag_coeff (uniform) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of dry_mass_kg (normal) | mean of the noise in units of its spread | 0.0355 | 0.0798 | R |
| STA-02 draws of dry_mass_kg (normal) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of dry_mass_kg (normal) | spread of the noise over its setting, less 1 | 1.23 % | 5.75 % | R |
| STA-02 draws of dry_mass_kg (uniform) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of srp_coeff (normal) | mean of the noise in units of its spread | 0.0355 | 0.0798 | R |
| STA-02 draws of srp_coeff (normal) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-02 draws of srp_coeff (normal) | spread of the noise over its setting, less 1 | 1.23 % | 5.75 % | R |
| STA-02 draws of srp_coeff (uniform) | samples outside the limits at the deciles | 0 samples | 0 samples | R |
| STA-03 Latin hypercube | parts of the range without exactly one run | 0 parts | 0 parts | its definition |

### Space environment and re-entry

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| ENV-01 | density at 18 places, against NRLMSISE-00 of the Naval Research Laboratory | 0.263 % | 2 % | NRLMSISE-00 |
| ENV-01 | density at 18 places, against Orekit | 1.02 % | 2 % | Orekit |
| ENV-02 | magnetic field IGRF-14 at 54 places and times | 0.108 nT | 1 nT | ppigrf |
| ENV-03 | McIlwain's L | 0.368 % | 1 % | IRBEM, ppigrf |
| ENV-03 | field strength | 0.0673 % | 1 % | IRBEM, ppigrf |
| ENV-04 | flux of protons in the belts, solar maximum | 4.2e-10 % | 5 % | IRBEM |
| ENV-04 | flux of protons in the belts, solar minimum | 3.2e-10 % | 5 % | IRBEM |
| ENV-04 | flux of protons where the map has nearly none, solar maximum | 2.9e-12 1/(cm^2 s) | 30 1/(cm^2 s) | IRBEM |
| ENV-04 | flux of protons where the map has nearly none, solar minimum | 2.9e-12 1/(cm^2 s) | 30 1/(cm^2 s) | IRBEM |
| ENV-05 | dose of electrons in four materials, shield shape medium | 0.232 % | 5 % | IRBEM |
| ENV-05 | dose of electrons in four materials, shield shape slab | 0.235 % | 5 % | IRBEM |
| ENV-05 | dose of electrons in four materials, shield shape sphere | 2.05 % | 10 % | IRBEM |
| ENV-05 | dose of protons in four materials, shield shape medium | 1.06 % | 5 % | IRBEM |
| ENV-05 | dose of protons in four materials, shield shape slab | 1.06 % | 5 % | IRBEM |
| ENV-05 | dose of protons in four materials, shield shape sphere | 6.38 % | 10 % | IRBEM |
| ENV-07 | density of the US Standard Atmosphere 1976, 0 to 85 km | 0.0781 % | 1 % | Tudat |
| REE-01 re-entry descent | heat that a part absorbs | 0.00124 % | 0.5 % | Tudat |
| REE-01 re-entry descent | speed at the ground | 0.00252 % | 0.1 % | Tudat |

### Power and heat

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| PWR-01 | charge of the battery over 12 hours (share of its capacity) | 0.0812 % | 1 % | TAT-C |
| THM-01 | share of the time that the heater is on | 0.0749 % | 1 % | ngspice |
| THM-01 | temperature of node battery | 0.995 K | 1.5 K | ngspice |
| THM-01 | temperature of node bus | 0.00807 K | 0.1 K | ngspice |
| THM-01 | temperature of node radiator | 0.0118 K | 0.1 K | ngspice |
| THM-01 | temperature of node tank | 0.00669 K | 0.1 K | ngspice |
| THM-02 | temperature of each element, steady | 0.425 K | 0.5 K | CalculiX |
| THM-02 | temperature of each element, transient | 0.332 K | 0.5 K | CalculiX |
| THM-03 | view factors between two plates | 0.00502 | 0.01 | pyViewFactor |
| THM-04 | temperature of two plates that heat each other | 0.0572 K | 1 K | CalculiX |
| THM-05 | view factor from a plate to a planet | 0.000442 | 0.005 | pyViewFactor |
| THM-06 | angle of the Sun to the orbit over 30 days | 0.0862° | 0.5° | Orekit |
| THM-06 | angle of the Sun to the orbit over a year | 0.984° | 1° | Orekit |
| THM-06 | largest angle in a year | 0.0382° | 0.5° | Orekit |
| THM-07 | temperature with a schedule of the power | 0.0642 K | 0.1 K | ngspice |
| THM-08 heaters and blankets | share of the time that a heater is on | 0.0264 % | 1 % | ngspice |
| THM-08 heaters and blankets | temperature of node battery | 0.148 K | 0.5 K | ngspice |
| THM-08 heaters and blankets | temperature of node bus | 0.0256 K | 0.5 K | ngspice |
| THM-08 heaters and blankets | temperature of node radiator | 0.361 K | 0.5 K | ngspice |

### Operations

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| OPS-01 | start and end of the windows of a target | 0.159 s | 0.5 s | Orekit |
| OPS-02 | all pictures below the best possible plan | 0 pictures | 0 pictures | HiGHS, SciPy |
| OPS-02 | pictures of the first priority below the best possible plan | 0 pictures | 0 pictures | HiGHS, SciPy |

### Files and firmware

| Case | Quantity | Largest difference | Limit | Compared with |
|---|---|---|---|---|
| V-06 orbit files | position that GMAT reads from the app's file | 0.00836 m | 0.01 m | GMAT |
| FIL-01 messages written by Orekit, read by the app | attitudes of the AEM, as direction cosines | 9.9e-13 | 1.0e-10 | its definition |
| FIL-01 messages written by Orekit, read by the app | state of the OPM | 0 km, km/s | 1.0e-9 km, km/s | its definition |
| FIL-01 messages written by Orekit, read by the app | time of the OPM | 0 s | 1.0e-6 s | its definition |
| FIL-01 messages written by the app, read by Orekit | attitudes of the AEM, as direction cosines | 1.1e-12 | 1.0e-10 | Orekit |
| FIL-01 messages written by the app, read by Orekit | mass, areas and coefficients of the OPM | 0 kg, m2, - | 1.0e-9 kg, m2, - | Orekit |
| FIL-01 messages written by the app, read by Orekit | state of the OPM | 1.0e-6 m, m/s | 1.0e-5 m, m/s | Orekit |
| FIL-01 messages written by the app, read by Orekit | states of the OEM | 0.000211 m, m/s | 0.001 m, m/s | Orekit |
| FIL-01 messages written by the app, read by Orekit | times | 0 s | 1.0e-6 s | Orekit |
| FIL-01 messages written by the app, read by oem | states of the OEM | 0.000211 m, m/s | 0.001 m, m/s | oem |
| FIL-02 OMM written by Orekit, read by the app | characters that differ in the second line | 0 characters | 0 characters | its definition |
| FIL-02 OMM written by the app | characters that differ in the lines Orekit makes | 0 characters | 0 characters | Orekit |
| FIL-02 OMM written by the app | numbers, against python-sgp4's | 0 | 1.0e-9 | python-sgp4 |
| FIL-02 OMM written by the app | words that differ from python-sgp4's | 0 words | 0 words | python-sgp4 |
| FIL-03 flight software packets | 246 values | 4.2e-11 | 1.0e-9 | space_packet_parser |
| FIL-03 flight software packets | packets found less packets sent | 0 packets | 0 packets | space_packet_parser |
| FIL-04 parts.glb | boxes around the parts | 1.1e-7 m | 1.0e-6 m | VTK |
| FIL-04 parts.glb | volumes of the parts | 1.3e-8 m3 | 1.0e-6 m3 | VTK |
| FIL-04 parts.obj | boxes around the parts | 2.0e-9 m | 1.0e-6 m | VTK |
| FIL-04 parts.obj | volumes of the parts | 1.7e-10 m3 | 1.0e-6 m3 | VTK |
| FIL-05 coil | current at the end of each step | 5.0e-8 A | 0.001 A | ngspice |
| FIL-05 coil | mean current of each step | 3.5e-7 A | 0.001 A | ngspice |
| FIL-05 motor | current at the end of each step | 2.4e-7 A | 0.001 A | ngspice |
| FIL-05 motor | mean current of each step | 3.1e-6 A | 0.001 A | ngspice |

## Each setting

The names are those of the scenario file. [The list of the fields](../../compliance/docs/ICD_scenario_fields.md) tells what each one is.

| Answer | What it means |
|---|---|
| program | Used in a comparison with an outside program, with a value of its own |
| published | Used in a comparison with published values, with a value of its own |
| standard | Took part in such a comparison with its first value |
| record | Changes no result: a name, a note, a colour, a section |
| run | Says how a run is carried out, not what it computes |
| own | Only the project's own tests check it. No outside comparison |

| Section | Answer | Settings | Why |
|---|---|---|---|
| `Scenario` | program | `epoch_utc`, `simulation_mode` | - |
| `Scenario` | record | `name`, `fsw_exports`, `description`, `schema_version`, `scenario_id`, `config_file`, `configuration`, `value_marks`, `presets`, `imports` | the scenario's identity and its history |
| `Scenario` | record | `gravity`, `spacecraft`, `ground_stations`, `space_weather`, `sim_settings`, `monte_carlo`, `mission_sequence`, `operations`, `links`, `dockings`, `contact_studies`, `payloads`, `sweep`, `solve`, `firmware` | sections and lists; their own settings have their own answer |
| `Scenario` | run | `overrides` | the program's own rules, changed by hand |
| `ActuatorConfig` | program | `kind`, `params` | - |
| `ActuatorConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ActuatorConfig` | record | `mount` | a section; see MountConfig |
| `AltimeterConfig` | published | `sensor`, `prf_hz`, `output_hz`, `pointing_arcsec`, `orbit_error_cm`, `other_error_cm`, `repeat_turns`, `bandwidth_mhz`, `peak_power_w`, `wave_height_m`, `pulse_energy_uj`, `slope_deg`, `beams` | - |
| `AltimeterConfig` | standard | `rate_kbps`, `frequency_ghz`, `pulse_us`, `antenna_diameter_m`, `antenna_efficiency`, `noise_figure_db`, `losses_db`, `backscatter_db`, `wavelength_nm`, `pulse_ns`, `divergence_urad`, `telescope_m`, `optics_efficiency`, `detector_efficiency`, `timing_ps`, `reflectance`, `air_transmission`, `beam_spacing_km` | a first value of the same published comparison |
| `ApproachConfig` | own | `start_s`, `standoff_m`, `transfer_speed_m_s`, `hold_s`, `closing_speed_m_s`, `frequency_hz`, `max_force_n`, `isp_s` | the path and its force against the equations of Clohessy and Wiltshire and the rocket equation (tests/test_approach.py) |
| `AttenuationTableConfig` | published | `rows`, `frequency_hz` | - |
| `AttenuationTableConfig` | record | `name`, `source` | its name, what it belongs to, or where it came from |
| `AttenuationTableConfig` | own | `includes_gases` | how a table of the user is read |
| `AttitudeEntryConfig` | program | `start`, `primary_axis_b`, `primary_target`, `secondary_axis_b`, `secondary_target`, `time_s` | - |
| `AttitudeEntryConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `AttitudeEntryConfig` | own | `ground_station` | the passes that start an entry (tests/test_attitude_timeline.py) |
| `AttitudeTargetConfig` | program | `kind`, `vector_n` | - |
| `AttitudeTargetConfig` | own | `name` | the same geometry with the place of a named target (tests/test_attitude_timeline.py) |
| `BenchFault` | own | `kind`, `start_s`, `end_s`, `value`, `signal`, `bit`, `unit` | a fault put into a signal of the firmware bench; a rule, not a model of nature |
| `BroadbandConfig` | published | `frequency_ghz`, `bandwidth_mhz`, `polarisations`, `colours`, `rings`, `beam_deg`, `sidelobe_db`, `power_w`, `terminal_g_t_db_k`, `air_loss_db`, `margin_db`, `other_disturbance_db`, `places` | - |
| `BroadbandConfig` | standard | `roll_off`, `spacing`, `antenna_efficiency`, `losses_db`, `min_elevation_deg`, `user_mbps` | a first value of the same published comparison |
| `BudgetBusConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `BudgetBusConfig` | own | `converter_efficiency` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `BudgetEquipmentConfig` | record | `name`, `source_id` | its name, what it belongs to, or where it came from |
| `BudgetEquipmentConfig` | record | `subsystem`, `mass_column`, `bus`, `mass_in_model`, `power_modes` | what it is called, and where it is counted |
| `BudgetEquipmentConfig` | own | `maturity`, `mass_kg` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `BudgetModeConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `BudgetModeConfig` | own | `duty_cycle`, `units` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `BudgetPowerModeConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `BudgetPowerModeConfig` | own | `average_w`, `peak_w`, `duty_cycle` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `BudgetsConfig` | record | `version` | its name, what it belongs to, or where it came from |
| `BudgetsConfig` | record | `buses`, `power_margins`, `equipment`, `modes`, `pointing`, `run`, `link_tables` | sections and lists; their own settings have their own answer |
| `BudgetsConfig` | own | `distribution_loss`, `system_power_margin_percent` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `BuildCommands` | run | `commands`, `program` | how the user's firmware is built |
| `BusConfig` | own | `kind`, `can_id`, `extended`, `apid` | how values are packed for the bus of a firmware bench; the CCSDS packets of a run are read by space_packet_parser |
| `CaseConfig` | record | `id`, `title`, `requirement` | its name and its text |
| `CaseConfig` | run | `kind`, `duration_s`, `runs`, `seed`, `between_runs` | how long, how often and with which seed a firmware case runs |
| `CaseConfig` | own | `criteria`, `profile`, `dispersions`, `initial_speed`, `initial_speed_scale`, `faults` | what a firmware case does and what it must meet |
| `CfsConfig` | own | `interval_s`, `telemetry_base`, `command_base`, `mission`, `messages`, `limits` | flown against NASA's real cFS in cpp/tests/test_cfs_real.py; a run of this project, not a comparison of numbers |
| `CfsLimitsConfig` | own | `decided_by`, `sample_s`, `sequences` | flown against NASA's real cFS (LC and SC) in cpp/tests/test_cfs_real.py |
| `CfsMessageConfig` | own | `message`, `id`, `interval_s`, `sent` | flown against NASA's real cFS in cpp/tests/test_cfs_real.py |
| `CfsMissionConfig` | own | `epoch`, `time_scale`, `leap_seconds` | the time that cFS gets; read back in cpp/tests/test_cfs_real.py |
| `CoilParameters` | program | `coil_resistance_ohm`, `coil_inductance_H`, `current_max_A`, `bus_voltage_V` | - |
| `CoilParameters` | own | `dipole_per_amp_Am2_per_A`, `resistance_tempco_per_K`, `duty_max`, `current_lag_s`, `current_noise_A`, `current_step_A`, `pwm_frequency_hz`, `temperature_degC` | a model of a device on the firmware bench; no outside model of the same device was found beyond its circuit |
| `Command` | program | `kind`, `params` | - |
| `Command` | record | `label`, `children`, `enabled` | its label, and the steps in it |
| `CommandArgumentConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `CommandArgumentConfig` | record | `unit`, `minimum`, `maximum` | the description of a command of the ground link; Yamcs and AIT-Core read it in cpp/tests/test_ground_tools.py |
| `CommsPointingConfig` | own | `target_ground_station`, `antenna_boresight_b`, `sun_pointing_axis_b`, `comms_power_w` | when the antenna turns to a station; the direction to it is compared in ATT-17 |
| `ConstantThrustConfig` | program | `thrust_n`, `propellant_kg` | - |
| `ConstantThrustConfig` | own | `frame`, `direction`, `isp_s` | the same thrust model as in ORB-09, with another direction or specific impulse (tests/test_constant_thrust.py) |
| `ContactStudyConfig` | program | `spacecraft`, `gravity_m_s2`, `distance_m`, `closing_speed_m_s`, `stiffness_n_m`, `restitution`, `duration_s` | - |
| `ContactStudyConfig` | record | `name`, `docking` | its name, what it belongs to, or where it came from |
| `ContactStudyConfig` | own | `down_b`, `slope_deg`, `offset_m`, `lateral_speed_m_s`, `tilt_deg`, `rate_deg_s`, `parts_1`, `parts_2`, `friction`, `latch` | friction, tilt and the latch against hand calculations (tests/test_contact.py) |
| `ControlDesignConfig` | own | `natural_frequency_hz`, `damping_ratio`, `inertia_axis` | the gains of a second-order system by hand calculation |
| `CriterionConfig` | own | `metric`, `signal`, `comparator`, `limit`, `unit`, `scale`, `window`, `options` | how a firmware case is judged: a rule on a signal |
| `DataHandlingConfig` | program | `storage_capacity_gbit`, `instruments` | - |
| `DataHandlingConfig` | own | `transmitter_power_w` | the power that the transmitter takes |
| `DataHandlingParameters` | own | `packet_size_bits`, `high_fill_fraction`, `low_fill_fraction` | how full the store is, in a firmware bench |
| `DesignedControllerConfig` | program | `law`, `kp`, `kd`, `ki`, `matrix`, `states`, `filters` | - |
| `DesignedControllerConfig` | own | `integral_limit_deg_s`, `deadband_deg`, `deadband_rate_deg_s`, `max_torque_n_m`, `gyroscopic`, `reference_acceleration`, `known_torque_n_m` | the other forms and limits of the controller; the frequency response of the same engine is compared in CTL-01 to CTL-05 |
| `DetumbleConfig` | program | `until_rate_deg_s`, `gain_n_m_s` | - |
| `DetumbleConfig` | own | `hold_s` | how long the rate must stay low |
| `DeviceGroup` | record | `device`, `actuator`, `unit`, `maximum`, `plant`, `fault_kinds`, `collection`, `axes`, `truth_signals`, `fault_unit` | the list of devices that a firmware bench offers; not typed by a user |
| `DispersionConfig` | program | `spacecraft`, `quantity`, `kind`, `bounds`, `mean`, `std_deviation` | - |
| `DispersionConfig` | record | `target` | its name, what it belongs to, or where it came from |
| `DispersionConfig` | own | `element_spread`, `angle_std_deg` | the spread of an element or an angle: the same draws as in STA-02 |
| `DispersionSpec` | own | `parameter`, `kind`, `std_deviation`, `bounds` | the spread of a firmware case's settings |
| `DockingConfig` | program | `spacecraft_1`, `spacecraft_2`, `port_1_b_m`, `port_2_b_m`, `release_at_s`, `frequency_hz`, `damping_ratio` | - |
| `DockingConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `DockingConfig` | own | `axis_1_b`, `up_1_b`, `axis_2_b`, `up_2_b`, `starts_docked`, `capture_distance_m`, `capture_angle_deg`, `separation_speed_m_s`, `approach`, `port_1_segment` | the capture, the push and a port on an arm against hand calculations (tests/test_docking.py, tests/test_arm_docking.py) |
| `DriveParameters` | program | `ke_V_s_per_rad`, `winding_resistance_ohm`, `winding_inductance_H`, `current_max_A`, `duty_max` | - |
| `DriveParameters` | own | `kt_Nm_per_A`, `current_lag_s`, `bus_voltage_V`, `current_noise_A`, `current_step_A`, `encoder_counts_per_rev`, `temperature_degC` | a model of a device on the firmware bench; no outside model of the same device was found beyond its circuit |
| `EbnoRequirementConfig` | published | `modulation`, `coding`, `error_rate`, `required_ebno_db`, `error_kind` | - |
| `EbnoRequirementConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `EntryConfig` | record | `init`, `reset`, `step`, `parse` | names of functions of the user's firmware |
| `FacePropertyConfig` | record | `part`, `face`, `material` | which face, and the name of its material |
| `FacePropertyConfig` | own | `diffuse_coeff`, `specular_coeff` | how a face reflects; the force on such a face is compared in ATT-18 |
| `FacetConfig` | program | `area_m2`, `normal_b`, `location_b`, `specular_coeff`, `diffuse_coeff` | - |
| `FacetConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `FacetConfig` | own | `drag_coeff` | the drag of a face in place of the spacecraft's; the force is compared in ATT-18 |
| `FirmwareConfig` | record | `version` | its name, what it belongs to, or where it came from |
| `FirmwareConfig` | record | `projects`, `sil` | its version and its sections |
| `FirmwareProject` | record | `id`, `name`, `interface`, `spacecraft`, `source`, `cases`, `last_build`, `bus` | names and files of a project |
| `FirmwareProject` | run | `rate_hz` | how often the firmware is called |
| `FirmwareProject` | own | `devices`, `plant` | a model of a device on the firmware bench; no outside model of the same device was found |
| `FlightSoftwareConfig` | own | `chain`, `modes`, `transitions` | chains of Basilisk's own modules; their control laws are compared in ATT-08 to ATT-17 |
| `FswExportRecord` | record | `spacecraft`, `config_digest`, `exported_utc`, `basilisk_revision`, `parts` | what was exported, and when |
| `FswExportRecord` | record | `path` | its name, what it belongs to, or where it came from |
| `FswModeConfig` | record | `name` | a name for a mode |
| `FswModeConfig` | own | `fsw_mode`, `fsw_params` | a mode that a transition starts; the modes themselves are compared in ATT-08 to ATT-17 |
| `FswModuleConfig` | own | `module`, `params`, `design` | settings of Basilisk's own modules in a chain (tests/test_fsw_chain.py) |
| `FuelTankConfig` | own | `propellant_mass_kg`, `max_propellant_mass_kg`, `tank_position_b_m` | Basilisk's own tank, against the rocket equation |
| `GeoStationKeepingConfig` | program | `target_longitude_deg`, `thrust_n`, `isp_s`, `propellant_kg` | - |
| `GeoStationKeepingConfig` | standard | `longitude_deadband_deg`, `inclination_max_deg` | held at its first value in SKP-01 |
| `GravityConfig` | program | `central_body`, `central_body_degree`, `central_body_order`, `third_body_perturbers`, `polyhedral_gravity` | - |
| `GravityConfig` | own | `albedo` | sunlight that the planet sends back onto solar cells |
| `GroundLinkConfig` | run | `interval_s`, `packets`, `commands` | how often packets go out; Yamcs and AIT-Core read them in cpp/tests/test_ground_tools.py |
| `GroundStationConfig` | program | `latitude_deg`, `longitude_deg`, `altitude_m`, `min_elevation_deg`, `rx_antenna_gain_dbi`, `system_noise_temp_k` | - |
| `GroundStationConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `HeaterParameters` | own | `noise_degC`, `bus_voltage_V`, `power_available_W`, `plausible_min_degC`, `plausible_max_degC`, `max_rate_degC_s`, `fail_safe_duty`, `current_fault_fraction`, `duty_min`, `stuck_steps`, `step_max_s` | a model of a device on the firmware bench; no outside model of the same device was found |
| `HingedSegmentConfig` | program | `attached_to`, `mass_kg`, `joint_position_b_m`, `joint_axis_b`, `center_of_mass_b_m`, `inertia_kg_m2`, `initial_angle_deg`, `max_rate_deg_s`, `max_acceleration_deg_s2`, `drive_frequency_hz`, `drive_damping_ratio`, `moves`, `drive`, `latch_frequency_hz`, `latch_damping_ratio` | - |
| `HingedSegmentConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `HingedSegmentConfig` | own | `cell_area_m2`, `cell_normal_b`, `cells_covered_until_move` | solar cells on a segment (tests/test_arms.py) |
| `ImportRecord` | record | `spacecraft`, `target`, `format`, `source`, `sha256`, `values`, `time_utc`, `author`, `details` | its name, what it belongs to, or where it came from |
| `ImuParameters` | own | `rate_lsb_rad_s`, `rate_range_rad_s`, `accel_lsb_m_s2`, `accel_range_m_s2`, `rate_bias_x_rad_s`, `rate_bias_y_rad_s`, `rate_bias_z_rad_s`, `accel_bias_x_m_s2`, `accel_bias_y_m_s2`, `accel_bias_z_m_s2`, `mount_yaw_deg`, `mount_pitch_deg`, `mount_roll_deg`, `stale_steps`, `noise_scale` | a model of a device on the firmware bench; no outside model of the same device was found |
| `InfraredBandConfig` | program | `center_um`, `width_um` | - |
| `InfraredBandConfig` | published | `quantum_efficiency`, `reads` | - |
| `InfraredBandConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `InfraredConfig` | program | `scan`, `focal_length_mm`, `pixel_pitch_um`, `pixels_across`, `pixels_along`, `integration_ms` | - |
| `InfraredConfig` | published | `detector`, `aperture_mm`, `transmission`, `detector_k`, `dark_current_e_s`, `optics_k`, `bits`, `scene_k`, `background_k`, `cold_load_w`, `cooler_efficiency`, `bands` | - |
| `InfraredConfig` | standard | `obscuration`, `read_noise_e`, `full_well_e`, `netd_mk`, `netd_f_number`, `time_constant_ms`, `compression`, `fire_k`, `reject_k` | a first value of the same published comparison |
| `InstrumentConfig` | program | `data_rate_bps`, `initial_data_gbit` | - |
| `InstrumentConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `InstrumentConfig` | own | `power_w` | the power that the instrument takes |
| `InterfaceFacts` | record | `min_rate_hz`, `max_rate_hz`, `default_rate_hz`, `inputs` | what an interface of the firmware bench allows; not typed by a user |
| `InterfaceRef` | record | `kind`, `version` | its name, what it belongs to, or where it came from |
| `LandmarkNavigationConfig` | run | `seed` | the seed of its noise |
| `LandmarkNavigationConfig` | own | `landmark_count`, `field_of_view_deg`, `resolution_px`, `camera_mrp_cb`, `measurement_interval_s`, `pixel_noise_px`, `min_sun_elevation_deg`, `initial_position_sigma_m`, `initial_velocity_sigma_mps`, `process_noise_mps2_per_sqrt_hz` | the filter finds the orbit of a run again (tests/test_landmarks.py); no outside program with the same filter was found |
| `LastBuild` | record | `key`, `program_sha256`, `time` | its name, what it belongs to, or where it came from |
| `LauncherConfig` | record | `envelope`, `source` | its name, what it belongs to, or where it came from |
| `LauncherConfig` | own | `shape`, `diameter_m`, `height_m`, `width_m`, `depth_m`, `profile`, `origin_b_m`, `axis_b`, `width_axis_b`, `mass_limit_kg`, `com_height_limit_m`, `com_lateral_limit_m` | whether the model fits into a volume that the user types, against hand calculations |
| `LibrationStationKeepingConfig` | own | `thrust_n`, `isp_s`, `propellant_kg`, `min_delta_v_m_s`, `maneuver_interval_days` | the burns that hold an orbit near L1 or L2, by this project's method (tests/test_libration_station_keeping.py); the orbits are compared in ORB-22 |
| `Limit` | own | `number`, `transition`, `from_mode`, `to_mode`, `count` | a limit that NASA's cFS LC watches, flown in cpp/tests/test_cfs_real.py |
| `LinkPacketConfig` | run | `packet`, `interval_s`, `sent` | which packets go out, and how often |
| `LinkTablesConfig` | published | `ebn0`, `attenuation`, `use_ebn0`, `use_attenuation` | - |
| `MagneticMomentumManagementConfig` | own | `wheel_speed_biases_rad_s`, `c_gain` | the gain of Basilisk's own module |
| `MagnetometerParameters` | own | `lsb_T`, `range_T`, `offset_x_T`, `offset_y_T`, `offset_z_T`, `mount_yaw_deg`, `mount_pitch_deg`, `mount_roll_deg`, `field_min_T`, `field_max_T`, `noise_scale` | a model of a device on the firmware bench; no outside model of the same device was found |
| `MassBudgetConfig` | record | `limit_source` | its name, what it belongs to, or where it came from |
| `MassBudgetConfig` | own | `policy`, `system_margin_percent`, `mass_limit_kg` | sums with the margins of ECSS or AIAA S-120A, against hand calculations |
| `MaterialConfig` | record | `name`, `source`, `library` | its name, what it belongs to, or where it came from |
| `MaterialConfig` | own | `density_kg_m3`, `melting_temperature_k`, `heat_of_fusion_j_kg`, `specific_heat_j_kg_k`, `emissivity`, `solar_absorptance`, `ao_erosion_yield_cm3_atom`, `conductivity_w_m_k`, `solar_absorptance_eol`, `emissivity_eol`, `eol_years` | values that the user types, or the library's own, which name their source (docs/models/materials.md) |
| `MaterialLibraryConfig` | record | `path`, `sha256` | its name, what it belongs to, or where it came from |
| `ModeTransitionConfig` | own | `from_mode`, `to_mode`, `signal`, `test`, `value`, `hold_s` | a rule that changes the mode at a value of a signal |
| `ModelAnalysesConfig` | program | `sensor_blinding`, `disturbance_torques`, `residual_dipole_a_m2` | - |
| `ModelAnalysesConfig` | record | `observers` | a list of places |
| `ModelAnalysesConfig` | run | `samples` | how many rays |
| `ModelAnalysesConfig` | own | `antenna_obstruction`, `array_shading`, `surface_exposure`, `brightness` | brightness, exposure, blinding and shading over a run against published formulas and hand calculations (compliance/validation/model-analyses-vv.md); the rays themselves are compared in SHP-02 |
| `ModelGroupConfig` | program | `position_b_m`, `rotation_deg`, `parent` | - |
| `ModelGroupConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ModelJointConfig` | program | `groups`, `origin_b_m`, `axis_b`, `angle_deg` | - |
| `ModelJointConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ModelJointConfig` | own | `parts`, `stowed_angle_deg`, `min_deg`, `max_deg`, `solar_array` | its angle when stowed, its limits, and its link to a solar array |
| `ModelMassPropertiesConfig` | record | `mass_kg`, `center_of_mass_b_m`, `inertia_kg_m2`, `source_file`, `source_sha256`, `source_path` | values that the user types or reads from a file |
| `ModelMeshConfig` | record | `path`, `sha256` | its name, what it belongs to, or where it came from |
| `ModelMeshConfig` | own | `units`, `up_axis` | the unit and the up axis of a 3D file that is read |
| `ModelPartConfig` | program | `shape`, `dimensions_m`, `sides`, `position_b_m`, `rotation_deg`, `mass_kg`, `distribution`, `counts_toward_mass`, `group` | - |
| `ModelPartConfig` | record | `name`, `mesh_index`, `mesh_group`, `color`, `visible`, `material`, `maturity`, `source_id` | its name, what it belongs to, or where it came from |
| `ModelPartConfig` | own | `segments`, `scale`, `in_surface_model`, `excluded_faces`, `drag_coeff`, `specular_coeff`, `diffuse_coeff`, `subsystem` | how it is drawn, which of its faces count for drag and sunlight, and the scale of a 3D file |
| `MomentumDumpingConfig` | own | `hs_max`, `thr_min_fire_time`, `max_counter_value` | Basilisk's own module for dumping wheels with thrusters |
| `MonteCarloConfig` | record | `dispersions`, `requirements`, `outcomes` | sections and lists; their own settings have their own answer |
| `MonteCarloConfig` | run | `enabled`, `num_runs`, `thread_count`, `verbose`, `seed` | how many runs, with which seed |
| `MonteCarloConfig` | own | `sampling` | how the draws are spread; the statistics of the draws are compared in STA-02 |
| `MonteCarloOutcomeConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `MonteCarloOutcomeConfig` | record | `spacecraft`, `series`, `reduction`, `column` | which series is reduced to one number |
| `MonteCarloRequirementConfig` | standard | `at_least`, `at_most`, `confidence`, `max_probability` | the limits of a probability are compared with R in STA-01, by a direct call |
| `MonteCarloRequirementConfig` | record | `name`, `spacecraft`, `outcome` | its name, what it belongs to, or where it came from |
| `MountConfig` | program | `boresight`, `exclusion_sun_deg`, `exclusion_earth_deg`, `exclusion_moon_deg`, `earth_atmosphere_km` | - |
| `MountConfig` | record | `part` | the part that it is on |
| `MountConfig` | own | `position_m`, `field_of_view_deg`, `plume_half_angle_deg` | where it is, its field of view, and the cone of a plume, against hand calculations |
| `MountedEquipmentConfig` | record | `name`, `kind`, `mount`, `mass_kg`, `maturity`, `subsystem`, `source_id` | its name, what it belongs to, or where it came from |
| `MountedEquipmentConfig` | own | `thrust_n` | the torques of a layout of thrusters against a hand calculation |
| `NavigationErrorConfig` | program | `attitude_step_deg`, `attitude_bound_deg`, `rate_step_deg_s`, `rate_bound_deg_s`, `sun_step_deg`, `sun_bound_deg`, `position_step_m`, `position_bound_m`, `velocity_step_m_s`, `velocity_bound_m_s`, `seed` | - |
| `NavigationErrorConfig` | own | `blinded_drift_deg_h` | the drift while every star tracker is blinded |
| `ObserverSiteConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ObserverSiteConfig` | own | `latitude_deg`, `longitude_deg`, `altitude_m`, `min_elevation_deg` | a place on the Earth; the same geometry as a ground station in LNK-01 |
| `OccultationConfig` | published | `gps`, `galileo`, `glonass`, `antennas`, `azimuth_deg`, `bottom_km` | - |
| `OccultationConfig` | standard | `beidou`, `top_km`, `rate_kbps` | a first value of the same published comparison |
| `OpticalBandConfig` | program | `center_nm`, `width_nm`, `radiance_w_m2_sr_um` | - |
| `OpticalBandConfig` | published | `quantum_efficiency`, `pixel_pitch_um`, `tdi_stages` | - |
| `OpticalBandConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `OpticalConfig` | program | `pixel_pitch_um`, `pixels_along`, `integration_ms`, `min_sun_elevation_deg` | - |
| `OpticalConfig` | published | `aperture_mm`, `focal_length_mm`, `obscuration`, `transmission`, `pixels_across`, `rate_error_deg_s`, `read_noise_e`, `full_well_e`, `bits`, `compression`, `bands` | - |
| `OpticalConfig` | standard | `scan`, `dark_current_e_s` | a first value of the same published comparison |
| `OpticalNavigationConfig` | run | `seed` | the seed of its noise |
| `OpticalNavigationConfig` | own | `field_of_view_deg`, `resolution_px`, `camera_mrp_cb`, `measurement_interval_s`, `center_noise_px`, `radius_noise_px`, `min_radius_px`, `max_phase_angle_deg`, `initial_position_sigma_m`, `initial_velocity_sigma_mps`, `process_noise_position_m`, `process_noise_velocity_mps` | the filter finds the orbit of a run again (tests/test_optical_navigation_run.py); no outside program with the same filter was found |
| `OrbitIC` | program | `type`, `semi_major_axis_km`, `eccentricity`, `inclination_deg`, `raan_deg`, `arg_periapsis_deg`, `anomaly_type`, `true_anomaly_deg`, `mean_anomaly_deg`, `position_km`, `velocity_km_s`, `tle_line1`, `tle_line2` | - |
| `OrbitIC` | standard | `libration_system`, `libration_point`, `libration_family`, `libration_branch`, `libration_amplitude_km`, `libration_phase_deg`, `libration_y_amplitude_km`, `libration_z_phase_deg` | the state that these settings give is compared with Orekit in ORB-22, by a direct call |
| `OrbitIC` | own | `element_frame` | the axes that the elements refer to |
| `PartPoseConfig` | record | `part`, `position_b_m`, `rotation_deg` | how the drawing looks when it is stowed |
| `PayloadConfig` | program | `boresight_b`, `along_b` | - |
| `PayloadConfig` | record | `name`, `kind`, `spacecraft`, `equipment` | its name, what it belongs to, or where it came from |
| `PayloadConfig` | record | `optical`, `radar`, `infrared`, `receiver`, `occultation`, `altimeter`, `surveillance`, `broadband` | sections and lists; their own settings have their own answer |
| `PayloadConfig` | own | `altitude_km`, `off_nadir_deg` | a tilt and a height in place of the orbit's, against hand calculations |
| `PayloadConfig` | own | `power_w`, `standby_power_w`, `duty_cycle` | the power and the data that a payload hands on to the budgets |
| `PayloadsConfig` | record | `version` | its name, what it belongs to, or where it came from |
| `PayloadsConfig` | record | `items` | sections and lists; their own settings have their own answer |
| `PhasingKeepingConfig` | record | `chief_spacecraft` | its name, what it belongs to, or where it came from |
| `PhasingKeepingConfig` | own | `target_separation_km`, `reconfiguration_interval_days`, `tolerance_fraction`, `restore_tolerance_fraction`, `correction_window_days`, `max_drift_days`, `max_delta_semi_major_axis_km`, `control_law`, `mean_oe_gain`, `hill_position_gain`, `hill_velocity_gain` | the distance that two spacecraft keep along one orbit, by this project's method (tests/test_orbit_maintenance.py); their motion is compared in ORB-23 |
| `PointingConfig` | record | `requirements`, `contributors` | sections and lists; their own settings have their own answer |
| `PointingConfig` | own | `line_of_sight`, `attitude_fix_interval_s` | what the budget is about |
| `PointingContributorConfig` | record | `name`, `group`, `equipment`, `sensor` | its name, what it belongs to, or where it came from |
| `PointingContributorConfig` | own | `kind`, `behaviour`, `distribution`, `mean_arcsec`, `spread_arcsec`, `period_s` | how errors add up, by the ESA Pointing Error Engineering Handbook; its factors are compared with R in PNT-01 |
| `PointingLoadConfig` | own | `attitude_mode`, `power_w`, `bus` | power that is used in one pointing mode |
| `PointingRequirementConfig` | record | `name`, `modes` | its name, what it belongs to, or where it came from |
| `PointingRequirementConfig` | own | `limit_arcsec`, `probability`, `index`, `kind`, `axis`, `interpretation`, `window_s`, `stability_s` | the limits; their factors are compared with R in PNT-01 |
| `PowerConfig` | program | `panel_area_m2`, `panel_efficiency`, `panel_normal_b`, `bus_idle_power_w`, `battery_capacity_wh`, `battery_initial_soc` | - |
| `PowerMarginConfig` | own | `maturity`, `percent` | sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md) |
| `PowerParameters` | own | `cells`, `cell_resistance_ohm`, `capacity_spread`, `sections`, `section_voltage_V`, `charge_current_max_A`, `cell_v_max_V`, `cell_v_min_V`, `charge_temp_min_degC`, `charge_temp_max_degC`, `imbalance_max_V`, `shunt_power_max_W` | a model of a device on the firmware bench; no outside model of the same device was found |
| `PresetRecord` | record | `spacecraft`, `preset`, `values`, `time_utc` | its name, what it belongs to, or where it came from |
| `ProgramCommandConfig` | record | `command`, `arguments` | a command of the user's flight software |
| `PropellantBudgetConfig` | own | `mission_years`, `dry_mass_includes_margin`, `system_margin_fraction`, `tank_capacity_kg`, `isp_s`, `thrust_angle_deg`, `misalignment_deg`, `plume_efficiency`, `modulation_efficiency`, `injection_sma_error_km`, `injection_eccentricity_error`, `injection_inclination_error_deg`, `injection_raan_delta_v_m_s`, `orbit_acquisition_delta_v_m_s`, `transfer_delta_v_m_s`, `in_plane_control_delta_v_m_s`, `out_of_plane_control_delta_v_m_s`, `formation_delta_v_m_s`, `collision_avoidance_count`, `attitude_thruster_propellant_kg`, `disposal`, `clearance_sma_drop_km`, `disposal_lifetime_years`, `controlled_reentry_delta_v_m_s`, `controlled_reentry_last_burn_m_s`, `hall_thruster_ignition_kg` | sums with the rocket equation against hand calculations (compliance/validation/budgets-vv.md) |
| `RFLinkConfig` | program | `tx_power_w`, `frequency_hz`, `data_rate_bps`, `tx_antenna_gain_dbi`, `implementation_loss_db`, `required_ebno_db` | - |
| `RFLinkConfig` | own | `antenna_beamwidth_deg`, `antenna_pattern`, `antenna_gain_table`, `antenna_front_to_back_db`, `antenna_boresight_b`, `antenna_mount` | a pattern that the user types, and the level behind the antenna; ITU-R S.1528 is compared in the broadband payload |
| `RadarConfig` | program | `antenna_length_m`, `antenna_height_m` | - |
| `RadarConfig` | published | `mode`, `frequency_ghz`, `peak_power_w`, `pulse_duty`, `bandwidth_mhz`, `prf_hz`, `processed_doppler_hz`, `weighting`, `noise_figure_db`, `scene_length_km` | - |
| `RadarConfig` | standard | `antenna_efficiency`, `losses_db`, `temperature_k`, `channels`, `bits`, `oversampling`, `compression`, `steering_deg` | a first value of the same published comparison |
| `ReceiverConfig` | program | `beam_deg`, `min_elevation_deg` | - |
| `ReceiverConfig` | published | `frequency_mhz`, `tx_power_w`, `message_ms`, `interval_s`, `channels`, `overlap`, `rx_gain_dbi`, `noise_k`, `bandwidth_khz`, `snr_db`, `losses_db`, `separable`, `density_per_mkm2`, `regions` | - |
| `ReceiverConfig` | standard | `tx_gain_dbi`, `message_bits` | a first value of the same published comparison |
| `RoeFormationConfig` | record | `chief_spacecraft`, `targets` | its name, what it belongs to, or where it came from |
| `RoeFormationConfig` | own | `control_law`, `tolerance_m`, `correction_window_days`, `max_drift_m`, `max_burn_fraction_of_orbit`, `differential_drag`, `drag_estimate_window_days`, `continuous_gain`, `target_refresh_s` | a formation in relative orbital elements, by the method of D'Amico and others (tests/test_roe_formation.py); the motion is compared in ORB-23 |
| `RoeTargetConfig` | own | `start_day`, `roe_m` | the formation that is wanted, and when |
| `RunPowerConfig` | own | `initial_mode`, `margins`, `pointing_loads` | which loads a run has |
| `SegmentConfig` | own | `signal`, `kind`, `start_s`, `end_s`, `value`, `start_value`, `amplitude`, `frequency_hz`, `phase_deg`, `scale` | a signal that a firmware case plays |
| `SensorConfig` | program | `kind`, `params` | - |
| `SensorConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SensorConfig` | record | `mount` | a section; see MountConfig |
| `SilCommand` | record | `name` | its name, what it belongs to, or where it came from |
| `SilCommand` | run | `time_s`, `arguments` | commands to the user's flight software in a run |
| `SilFault` | own | `kind`, `signal`, `start_s`, `end_s`, `value`, `steps`, `seed` | a fault put into a signal |
| `SilSetup` | record | `spacecraft`, `criteria`, `requirement`, `faults`, `commands` | its sections |
| `SimSettings` | program | `duration_days`, `dynamics_task_rate_s`, `integrator`, `record_interval_s` | - |
| `SimSettings` | standard | `ephemeris` | DE430 through SPICE, held at its first value in every comparison with GMAT |
| `SimSettings` | run | `seed`, `environment_task_rate_s`, `fsw_task_rate_s` | the steps of the tasks, and the seed |
| `SlidingSegmentConfig` | program | `attached_to`, `mass_kg`, `joint_axis_b`, `center_of_mass_b_m`, `inertia_kg_m2`, `initial_extension_m`, `max_speed_m_s`, `max_acceleration_m_s2`, `drive_frequency_hz`, `drive_damping_ratio`, `moves`, `drive`, `latch_frequency_hz`, `latch_damping_ratio` | - |
| `SlidingSegmentConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SlidingSegmentConfig` | own | `cell_area_m2`, `cell_normal_b`, `cells_covered_until_move` | solar cells on a segment (tests/test_arms.py) |
| `SloshConfig` | program | `model`, `mass_kg`, `position_b_m`, `axis_b`, `frequency_hz`, `damping_ratio`, `initial_displacement_m`, `length_m` | - |
| `SloshConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SloshConfig` | own | `damping_n_s_m` | the damping typed in another unit |
| `SolarArrayConfig` | program | `mass_kg`, `span_m`, `width_m`, `hinge_position_b`, `deploy_direction_b`, `normal_b`, `first_mode_hz`, `damping_ratio`, `initial_deflection_deg`, `drive`, `drive_initial_angle_deg`, `drive_initial_elevation_deg` | - |
| `SolarArrayConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SolarArrayConfig` | own | `initial_rate_deg_s`, `generates_power`, `drive_max_rate_deg_s`, `drive_min_angle_deg`, `drive_max_angle_deg`, `drive_elevation_limit_deg`, `drive_power_w` | the end stops of a drive, its highest rate and its power, against hand calculations |
| `SolveConfig` | program | `variables`, `goals`, `thread_count` | - |
| `SolveConfig` | run | `max_iterations` | how long the solve tries |
| `SolveGoalConfig` | program | `command`, `spacecraft`, `quantity`, `target`, `tolerance` | - |
| `SolveVariableConfig` | program | `value`, `target`, `perturbation`, `minimum`, `maximum`, `max_step` | - |
| `SourceConfig` | run | `folder`, `include`, `exclude`, `entry`, `include_dirs`, `defines`, `c_standard`, `warnings`, `warnings_as_errors`, `extra_flags`, `build` | how the user's firmware is built |
| `SourcedValue` | record | `value` | a number of a budget with its source |
| `SourcedValue` | record | `source` | its name, what it belongs to, or where it came from |
| `SpaceTargetConfig` | published | `size_m`, `altitude_km`, `inclination_deg`, `raan_deg`, `latitude_arg_deg` | - |
| `SpaceTargetConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SpaceWeatherConfig` | program | `atmosphere_model`, `constant_density_kg_m3` | - |
| `SpaceWeatherConfig` | record | `source` | its name, what it belongs to, or where it came from |
| `SpaceWeatherConfig` | record | `local_file_path`, `cache_dir`, `msfc_file_path`, `atmosphere_table_file` | where its files are |
| `SpaceWeatherConfig` | own | `atmosphere_table`, `forecast_percentile` | the order of the sources of the solar activity, and a table of the air; the table of the US Standard Atmosphere is compared in ENV-07 |
| `SpacecraftConfig` | program | `dry_mass_kg`, `inertia_kg_m2`, `center_of_mass_b_m`, `sigma_bn_init`, `omega_bn_b_init_rad_s`, `enable_drag`, `drag_coeff`, `drag_area_m2`, `enable_srp`, `srp_coeff`, `srp_area_m2`, `earth_radiation_pressure`, `enable_gravity_gradient`, `fsw_mode`, `fsw_params`, `control_params` | - |
| `SpacecraftConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `SpacecraftConfig` | record | `orbit`, `facets`, `sensors`, `actuators`, `control_design`, `attitude_timeline`, `flight_software`, `ground_link`, `cfs`, `power`, `rf_link`, `comms_pointing`, `data_handling`, `solar_arrays`, `slosh`, `hinged_segments`, `sliding_segments`, `station_keeping`, `geo_station_keeping`, `libration_station_keeping`, `phasing_keeping`, `roe_formation`, `optical_navigation`, `landmark_navigation`, `constant_thrust`, `momentum_dumping`, `magnetic_momentum_management`, `detumble`, `navigation_error`, `fuel_tank`, `propellant_budget`, `model`, `model_analyses`, `thermal`, `budgets` | sections and lists; their own settings have their own answer |
| `SpacecraftConfig` | own | `facet_shadowing` | which faces shade each other from the sunlight; the rays are compared in SHP-02 |
| `SpacecraftModelConfig` | program | `parts`, `groups`, `joints` | - |
| `SpacecraftModelConfig` | record | `meshes`, `mass_properties_source`, `mass_properties`, `apply_mass_properties`, `apply_facets`, `equipment`, `stowed`, `face_properties`, `materials`, `mass_budget`, `launcher`, `material_library` | sections and lists; their own settings have their own answer |
| `StarTrackerParameters` | own | `mount_yaw_deg`, `mount_pitch_deg`, `mount_roll_deg`, `max_age_s`, `norm_tolerance`, `max_jump_deg`, `noise_scale` | a model of a device on the firmware bench; no outside model of the same device was found |
| `StateSpaceConfig` | program | `a`, `b`, `c`, `d`, `sample_time_s` | - |
| `StationKeepingConfig` | program | `target_altitude_km`, `deadband_km`, `thrust_n`, `isp_s`, `propellant_kg` | - |
| `StationKeepingConfig` | own | `eclipse_sunlit_threshold`, `min_on_time_s`, `eccentricity_neutral_burns` | when a burn may start, and how it is split (tests/test_orbit_maintenance.py) |
| `SunSensorParameters` | own | `full_sun_current_A`, `noise_scale` | a model of a device on the firmware bench; no outside model of the same device was found |
| `SurveillanceConfig` | published | `tracking`, `aperture_mm`, `focal_length_mm`, `pixel_pitch_um`, `pixels_across`, `pixels_along`, `center_nm`, `width_nm`, `quantum_efficiency`, `energy_part`, `exposure_s`, `frame_time_s`, `frames`, `read_noise_e`, `dark_current_e_s`, `full_well_e`, `compression`, `min_limb_deg`, `min_sun_deg`, `target_size_m`, `target_range_km`, `target_rate_arcsec_s`, `targets` | - |
| `SurveillanceConfig` | standard | `obscuration`, `transmission`, `bits`, `snr`, `sky_mag_arcsec2`, `target_albedo`, `target_phase_deg` | a first value of the same published comparison |
| `SweepConfig` | run | `variables`, `design`, `thread_count`, `point_limit` | which values a sweep flies |
| `SweepVariableConfig` | run | `value`, `target`, `values`, `start`, `stop`, `count` | which values a sweep flies |
| `ThermalCaseConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalCaseConfig` | own | `preset`, `overrides`, `epoch_utc`, `beta_extreme`, `beta_target_deg`, `attitude` | how a case changes the environment (compliance/validation/thermal-vv.md) |
| `ThermalConductorConfig` | program | `a`, `b`, `kind`, `conductance_w_k`, `conductivity_w_m_k`, `length_m`, `section_m2`, `contact_area_m2`, `contact_coefficient_w_m2_k`, `conductivity_table` | - |
| `ThermalConductorConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalConductorConfig` | record | `material` | a material's name |
| `ThermalConfig` | program | `nodes`, `faces`, `conductors`, `heat_pipes`, `radiative_links`, `dissipations`, `heaters` | - |
| `ThermalConfig` | record | `version` | its name, what it belongs to, or where it came from |
| `ThermalConfig` | record | `environment`, `solver`, `cases`, `monte_carlo`, `margins`, `radiation`, `generation`, `sensors`, `parameters`, `element_moves` | its version, its sections, and what the editor keeps |
| `ThermalDispersionConfig` | record | `path` | its name, what it belongs to, or where it came from |
| `ThermalDispersionConfig` | own | `sigma`, `distribution`, `relative` | the spread of a thermal value: the same draws as in STA-02 |
| `ThermalDissipationConfig` | program | `node`, `power_w`, `profile` | - |
| `ThermalDissipationConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalDissipationConfig` | record | `source` | where a power comes from |
| `ThermalElementMoveConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalElementMoveConfig` | record | `from_node`, `node`, `elements`, `cut` | an element that the user gives to another node |
| `ThermalEnvironmentConfig` | own | `solar_flux_w_m2`, `albedo`, `planet_ir_w_m2`, `albedo_model`, `age_years` | the flux of the Sun and of the planet, against hand calculations; what a plate sees of a planet is compared in THM-05 |
| `ThermalFaceConfig` | program | `absorptance`, `emissivity`, `mli_effective_emittance`, `area_scale` | - |
| `ThermalFaceConfig` | record | `part`, `face`, `node`, `coating` | which face, its node and the name of its coating |
| `ThermalFaceConfig` | own | `radiator` | which faces count as a radiator |
| `ThermalGenerationConfig` | own | `element_size_m`, `element_type`, `contact_coefficient_w_m2_k`, `contacts`, `mounts`, `parts` | how the app proposes a mesh; the solution on a mesh is compared in THM-02 |
| `ThermalGenerationPartConfig` | own | `part`, `include`, `node`, `element_size_m`, `element_type`, `thickness_m`, `conductivity_w_m_k`, `material`, `coating` | how the app proposes a mesh; the solution on a mesh is compared in THM-02 |
| `ThermalHeatPipeConfig` | program | `a`, `b`, `conductance_w_k`, `operating_c`, `off_conductance_w_k` | - |
| `ThermalHeatPipeConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalHeaterConfig` | program | `node`, `power_w`, `on_c`, `off_c`, `enabled`, `control` | - |
| `ThermalHeaterConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalHeaterControlConfig` | program | `sensor_node`, `backup_c`, `failure`, `duty` | - |
| `ThermalHeaterControlConfig` | own | `mode_c` | set points for each pointing mode |
| `ThermalMarginsConfig` | own | `uncertainty_k`, `acceptance_k`, `qualification_k` | the margins of ECSS-E-ST-31C that are taken from a limit |
| `ThermalMeshConfig` | program | `element_size_m`, `thickness_m`, `conductivity_w_m_k` | - |
| `ThermalMeshConfig` | own | `element_type`, `face_sizes_m` | triangles, and other sizes on some faces; a mesh of rectangles is compared in THM-02 |
| `ThermalMonteCarloConfig` | record | `case`, `dispersions` | sections |
| `ThermalMonteCarloConfig` | run | `runs`, `seed` | how many runs, with which seed |
| `ThermalMonteCarloConfig` | own | `confidence` | the confidence of a percentile; compared with R in STA-01 by a direct call |
| `ThermalNodeConfig` | program | `capacitance_j_k`, `mass_kg`, `specific_heat_j_kg_k`, `specific_heat_table`, `initial_c`, `mesh` | - |
| `ThermalNodeConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalNodeConfig` | record | `parts`, `material` | its parts and the name of its material |
| `ThermalNodeConfig` | record | `operating_c`, `survival_c` | limits that results are held against |
| `ThermalParameterConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalParameterConfig` | record | `value`, `targets`, `unit` | a name for a value that is used more than once |
| `ThermalProfileConfig` | program | `kind`, `table`, `repeat_s` | - |
| `ThermalProfileConfig` | own | `factors` | factors by eclipse, mode or contact in place of a table, which THM-07 compares |
| `ThermalRadiationConfig` | own | `shading`, `exchange`, `shading_samples`, `view_factor_rays`, `planet_shading`, `arrays`, `inner_emissivity`, `driven_arrays` | which shading and exchange a solve has; the view factors are compared in THM-03 and THM-04 |
| `ThermalRadiativeLinkConfig` | program | `a`, `b`, `effective_area_m2` | - |
| `ThermalRadiativeLinkConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalSensorConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ThermalSensorConfig` | record | `node` | a name for a node that is read |
| `ThermalSolverConfig` | program | `time_step_s`, `start`, `initial_c` | - |
| `ThermalSolverConfig` | own | `tolerance_k`, `max_orbits` | how the start that repeats each orbit is found |
| `TorqueFilterConfig` | program | `kind`, `frequency_hz`, `damping`, `depth`, `pole_hz` | - |
| `TorqueFilterConfig` | own | `axes` | which axes a filter acts on |
| `TrafficRegionConfig` | published | `latitude_deg`, `longitude_deg`, `radius_km`, `transmitters` | - |
| `TrafficRegionConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `UserPlaceConfig` | published | `latitude_deg`, `longitude_deg` | - |
| `UserPlaceConfig` | record | `name` | its name, what it belongs to, or where it came from |
| `ValueMark` | record | `path`, `state`, `value`, `source`, `reason`, `author`, `time_utc` | its name, what it belongs to, or where it came from |
| `ValveParameters` | own | `open_delay_s`, `close_delay_s`, `on_ramp_s`, `off_ramp_s`, `min_on_time_s`, `pull_in_voltage_V`, `bus_voltage_V`, `tick_s` | a model of a device on the firmware bench; no outside model of the same device was found |
