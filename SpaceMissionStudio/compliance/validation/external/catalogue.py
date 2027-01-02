#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""What the page of the validation (docs/validation.md) says beside the
measured numbers: the cases, the outside programs, the features of the app
with the cases that compare them, and the faults that were found.
``compliance/tools/build_validation_report.py`` makes the page;
``tests/test_validation_report.py`` checks that nothing here is left over
or missing."""

from __future__ import annotations

#: The parts of the page: {title: {case: what the app calculates in it}}.
AREAS: dict[str, dict[str, str]] = {
    "Time, the Earth and the planets": {
        "V-01": "Leap seconds and the time scales UTC, TAI, TT and TDB",
        "V-02": "How the Earth turns, from 1990 to 2026",
        "TIM-01": "Leap seconds, against a second program",
        "TIM-02": "How the Moon, Mercury, Venus, Mars and Jupiter turn",
    },
    "Orbits": {
        "V-04": "Orbits of the Earth: gravity, Sun and Moon, sunlight and drag, one at a time",
        "ORB-01": "Low orbits around the Moon, Mars, Venus, Mercury and Jupiter for a day",
        "ORB-02": "The Earth's field cut at a chosen degree and order",
        "ORB-03": "An orbit around the Sun for 100 days",
        "ORB-04": "A geostationary orbit for 30 days, all forces together",
        "ORB-05": "A very elliptical orbit for 7 days",
        "ORB-06": "Drag in the Jacchia-Roberts atmosphere with the observed Sun",
        "ORB-11": "When eclipses start and end",
        "ORB-25": "The push of the Earth's own light",
        "ORB-34": "The five integrators against Kepler's exact solution",
        "ORB-35": "An orbit around the asteroid Eros, with the pull of its shape",
        "ORB-36": "The drag and sunlight coefficients, and constant air",
    },
    "Burns and the Mission Sequence": {
        "ORB-07": "Impulsive burns in the inertial, VNB and RTN frames",
        "ORB-08": "A burn of 15 minutes, with a fixed or a turning direction",
        "ORB-09": "A small thrust for two days, and its propellant",
        "ORB-10": "The events that stop a step: nodes, apsides, distances, latitudes",
        "ORB-24": "A Lambert transfer, also with whole turns on the way",
        "SOL-01": "A solve that finds two burns for a wanted orbit",
    },
    "Orbit tools": {
        "ORB-12": "Classical elements to a position, and back",
        "ORB-13": "Mean elements",
        "ORB-20": "Two-line elements (SGP4)",
        "ORB-21": "A Walker constellation",
        "ORB-22": "Halo and Lyapunov orbits around L1 and L2",
        "ORB-23": "Two spacecraft, one seen from the other",
        "ORB-30": "Repeating, Sun-synchronous and frozen orbits",
        "ORB-31": "The lifetime of an orbit until re-entry",
        "ORB-32": "How well an orbit can be known from its tracking",
        "ORB-33": "Two-line elements made from a path",
        "SKP-01": "Station keeping of a geostationary satellite for a year",
        "SKP-02": "Station keeping against drag at 400 km",
    },
    "Ground stations, links and coverage": {
        "V-05": "Passes over Berlin",
        "LNK-01": "Elevation, distance and passes of a second station",
        "LNK-02": "A link budget",
        "LNK-03": "The loss in the gases of the air",
        "LNK-04": "A link between two spacecraft, with the change of its frequency",
        "LNK-05": "Sun outages",
        "LNK-06": "The data that a pass brings to the ground",
        "COV-01": "Coverage and revisit times of 46 places",
        "COV-02": "Coverage by two cameras, a radar and a receiver, with the Sun for one of them",
    },
    "Attitude and moving parts": {
        "ATT-01": "A rigid body that tumbles",
        "ATT-02": "A flexible panel",
        "ATT-03": "Propellant that sloshes, as a mass on a spring",
        "ATT-04": "Propellant that sloshes, as a pendulum",
        "ATT-05": "An arm with joints",
        "ATT-06": "A boom that moves out",
        "ATT-07": "A hinge that opens with a spring and latches",
        "ATT-08": "A turn with reaction wheels",
        "ATT-09": "The same with wheels at their limit of torque",
        "ATT-10": "The same with an integral term in the control",
        "ATT-11": "A turn with control moment gyros",
        "ATT-12": "A swing that the gravity gradient holds",
        "ATT-13": "A tumble in the gravity gradient",
        "ATT-14": "The spin mode",
        "ATT-15": "The momentum bias mode, with one wheel",
        "ATT-16": "Detumbling with torque rods in the Earth's magnetic field",
        "ATT-17": "The pointing modes: orbit frames, Sun, Moon, ground station",
        "ATT-18": "Force and torque of the sunlight and the air on flat faces",
        "ATT-19": "The torque on a magnetic moment",
        "ATT-20": "An attitude timeline with four entries",
        "ATT-21": "Two booms, one with a motor and one with a spring and a latch",
        "ATT-22": "Solar arrays that follow the Sun, with one axis and with two",
        "DOC-01": "Two docked spacecraft, and their separation",
        "CON-01": "Contact: a cube that bounces",
        "SHP-01": "Mass, centre of mass and inertia from the parts of a 3D model",
        "SHP-02": "What a part of the 3D model hides or shades",
        "SHP-03": "The same as SHP-01 for hollow parts, groups of parts and a joint that is turned",
    },
    "Sensors": {
        "SEN-01": "The noise of star tracker, gyro, accelerometer and magnetometer",
        "SEN-02": "Coarse Sun sensors",
        "SEN-03": "Fine Sun sensors",
        "SEN-04": "Accelerometers",
        "SEN-05": "GNSS receivers",
        "SEN-06": "When the Sun, the Earth and the Moon blind a star tracker",
        "SEN-07": "The errors of the navigation that the flight software reads",
        "ENV-06": "A magnetometer along an orbit (World Magnetic Model)",
    },
    "Control design, pointing and statistics": {
        "CTL-01": "The filters of a controller",
        "CTL-02": "Margins and step response of a control loop",
        "CTL-03": "Margins that are found with runs",
        "CTL-04": "Jitter from an unbalanced wheel",
        "CTL-05": "A controller given as matrices, on a body whose axes act on each other",
        "PNT-01": "The factors of a pointing error budget",
        "STA-01": "The statistics of a Monte Carlo batch",
        "STA-02": "The random draws of a Monte Carlo batch",
        "STA-03": "Latin hypercube samples, as McKay, Beckman and Conover defined them in 1979",
    },
    "Space environment and re-entry": {
        "ENV-01": "Density of the air, NRLMSISE-00",
        "ENV-02": "Magnetic field, IGRF-14",
        "ENV-03": "Magnetic shells of the radiation belts",
        "ENV-04": "Protons of the radiation belts, AP8",
        "ENV-05": "Radiation dose behind a shield",
        "ENV-07": "US Standard Atmosphere 1976",
        "REE-01": "The fall of a part to the ground, and the heat that it takes",
    },
    "Power and heat": {
        "PWR-01": "Solar panel, load and battery through eclipses",
        "THM-01": "A thermal network with a heater, a heat pipe and sunlight",
        "THM-02": "Conduction in a meshed box",
        "THM-03": "View factors between two plates",
        "THM-04": "Two plates that heat each other",
        "THM-05": "View factor of a planet",
        "THM-06": "The angle of the Sun to an orbit (beta)",
        "THM-07": "A power schedule",
        "THM-08": "Heaters with a duty, a backup or a sensor elsewhere, and a blanket of foils",
    },
    "Operations": {
        "OPS-01": "The windows in which a target can be seen",
        "OPS-02": "The plan, against the best one possible",
    },
    "Files and firmware": {
        "V-06": "Orbit files (CCSDS OEM) between the app and GMAT",
        "FIL-01": "CCSDS OPM, OEM and AEM files, written and read",
        "FIL-02": "CCSDS OMM files and two-line elements",
        "FIL-03": "CCSDS packets and their XTCE description",
        "FIL-04": "3D models as glTF and OBJ files",
        "FIL-05": "The circuits of coils and motors on the firmware bench",
    },
}

#: The outside programs and sources, by the words that name them in a reference file: what it is and who makes it, licence, home.
TOOLS: dict[str, tuple[str, str, str]] = {
    "GMAT": ("General Mission Analysis Tool, NASA Goddard Space Flight Center and contributors", "Apache-2.0",
             "https://sourceforge.net/projects/gmat/"),
    "Orekit": ("Orbit library, CS GROUP and contributors. Used through orekit-jpype by Petrus Hyvönen", "Apache-2.0",
               "https://www.orekit.org/"),
    "Tudat": ("Astrodynamics toolbox, Delft University of Technology", "BSD-3-Clause", "https://docs.tudat.space/"),
    "TAT-C": ("Tradespace Analysis Tool for Constellations, Paul T. Grogan and contributors", "BSD-3-Clause",
              "https://github.com/code-lab-org/tatc"),
    "Pinocchio": ("Dynamics of bodies with joints, CNRS, Inria and contributors", "BSD-2-Clause",
                  "https://github.com/stack-of-tasks/pinocchio"),
    "MuJoCo": ("Physics engine, Google DeepMind", "Apache-2.0", "https://github.com/google-deepmind/mujoco"),
    "CalculiX": ("Finite elements, Guido Dhondt and Klaus Wittig", "GPL-2.0-or-later", "https://www.calculix.de/"),
    "ngspice": ("Circuit simulator, the ngspice team", "BSD-3-Clause", "https://ngspice.sourceforge.io/"),
    "pyViewFactor": ("View factors, Mateusz Bogdan and Edouard Walther, AREP", "MIT", "https://gitlab.com/arep-dev/pyViewFactor/"),
    "VTK": ("Visualization Toolkit, Kitware and contributors. Used also through PyVista by the PyVista developers", "BSD-3-Clause; PyVista: MIT", "https://vtk.org/"),
    "python-control": ("Control systems library, the python-control developers", "BSD-3-Clause", "https://python-control.org/"),
    "R 4": ("Statistics, the R Core Team", "GPL-2.0-or-later", "https://www.r-project.org/"),
    "HiGHS": ("Optimisation solver, the HiGHS team, University of Edinburgh. Used through SciPy", "MIT", "https://highs.dev/"),
    "SciPy": ("Scientific computing, the SciPy developers", "BSD-3-Clause", "https://scipy.org/"),
    "IRBEM": ("Library of the radiation belts with AP8 and SHIELDOSE-2, the IRBEM team. Used through SpacePy, Triad National "
              "Security and the SpacePy team", "LGPL-3.0; SpacePy: its own, like Python's", "https://github.com/PRBEM/IRBEM"),
    "NRLMSISE-00": ("Model of the US Naval Research Laboratory. Used through pymsis by Greg Lucas", "MIT (pymsis)",
                    "https://github.com/swxtrec/pymsis"),
    "ppigrf": ("The IGRF field, Karl M. Laundal, for the IAGA", "MIT", "https://github.com/IAGA-VMOD/ppigrf"),
    "ITU-Rpy": ("The ITU-R recommendations, Inigo del Portillo", "MIT", "https://github.com/inigodelportillo/ITU-Rpy"),
    "polyhedral-gravity": ("Gravity of a shape, Jonas Schuhmacher and others, with ESA. The turn of Eros is from NAIF's SPICE "
                           "through SpiceyPy by Andrew Annex", "GPL-3.0; SpiceyPy: MIT",
                           "https://github.com/esa/polyhedral-gravity-model"),
    "python-sgp4": ("SGP4, Brandon Rhodes, after Vallado and others", "MIT", "https://github.com/brandon-rhodes/python-sgp4"),
    "oem": ("Reader of orbit files, Brad Sease", "MIT", "https://github.com/bradsease/oem"),
    "space_packet_parser": ("Reader of CCSDS packets, LASP, University of Colorado Boulder", "BSD-3-Clause",
                            "https://github.com/lasp/space_packet_parser"),
    "ERFA": ("Essential Routines for Fundamental Astronomy, from the IAU's SOFA library, with the Earth orientation data of "
             "the IERS", "BSD-3-Clause", "https://github.com/liberfa/erfa"),
    "Vallado": ("Fundamentals of Astrodynamics and Applications, D. A. Vallado: a worked example", "a book",
                "https://celestrak.org/software/vallado-sw.php"),
}

#: The features of the app, by the requirements of the SRS: (feature, its requirements, its cases, what no outside program
#: compares). A case may stand in several features.
FEATURES: tuple[tuple[str, str, str, str], ...] = (
    ("Scenario files, and the change of older ones", "F-01", "", "A format of this project. Only the project's own tests"),
    ("Start of an orbit: elements, position, two-line elements", "F-02", "ORB-12 ORB-13 ORB-20 FIL-02", ""),
    ("Orbits", "F-03 F-04 F-23", "V-04 ORB-01 ORB-02 ORB-03 ORB-04 ORB-05 ORB-06 ORB-11 ORB-25 ORB-34 ORB-35 ORB-36 ENV-01", ""),
    ("Solar activity", "F-05", "ENV-01 ORB-06 ORB-31", "The forecast for later years is NASA's. Nobody can compare it yet"),
    ("The Earth's rotation, and time", "F-06 F-07", "V-01 V-02 TIM-01 TIM-02", ""),
    ("Ground stations and passes", "F-08", "V-05 LNK-01", ""),
    ("Attitude control, sensors and actuators", "F-09 F-26",
     "ATT-01 ATT-02 ATT-03 ATT-04 ATT-05 ATT-06 ATT-07 ATT-08 ATT-09 ATT-10 ATT-11 ATT-12 ATT-13 ATT-14 ATT-15 ATT-16 ATT-17 "
     "ATT-18 ATT-19 ATT-20 ATT-21 ATT-22 SEN-01 SEN-02 SEN-03 SEN-04 SEN-05 SEN-06 SEN-07 ENV-06 CTL-01 CTL-02 CTL-03 CTL-05",
     "Momentum dumping, and the Sun search of the safe mode"),
    ("Station keeping", "F-10", "SKP-01 SKP-02", "Phasing along the orbit"),
    ("Formations", "F-21", "ORB-23", "The controller that holds a formation. The motion that it acts on is compared"),
    ("Mission Sequence, burns and solve", "F-11", "ORB-07 ORB-08 ORB-09 ORB-10 ORB-24 SOL-01", ""),
    ("Results and their export", "F-12", "V-06 FIL-01", "Tables in CSV, and the record of a run"),
    ("Lifetime, propellant and design of orbits", "F-13", "ORB-21 ORB-22 ORB-30 ORB-31 ORB-32 ORB-33 COV-01 COV-02 LNK-05",
     "The propellant budget and the sweep of launch delays. Hand calculations check them"),
    ("CCSDS files", "F-14", "V-06 FIL-01 FIL-02 FIL-03", ""),
    ("Docking, contact and arms", "", "DOC-01 CON-01 ATT-05 ATT-07 ATT-21", "The latch of a docking port, and the approach path. Hand "
     "calculations check them"),
    ("Links, data and power", "", "LNK-02 LNK-03 LNK-04 LNK-06 PWR-01", ""),
    ("3D models of spacecraft", "F-20 F-25 F-28", "SHP-01 SHP-02 SHP-03 FIL-04",
     "Reading IDM-CIC files, with another reader"),
    ("Re-entry", "F-27", "REE-01 ENV-07", "Which parts melt, and the casualty area. DRAMA of ESA and DAS of NASA were not at hand"),
    ("Thermal analysis", "F-29", "THM-01 THM-02 THM-03 THM-04 THM-05 THM-06 THM-07 THM-08",
     "ESATAN-TMS and Thermal Desktop were not at hand"),
    ("Operations planning", "F-30", "OPS-01 OPS-02", "The calendar file, with a calendar program"),
    ("Payloads: cameras, radar, altimeters and others", "", "", "Another program. They are compared with the published "
     "figures of real instruments (see below)"),
    ("Radiation belts and dose", "", "ENV-02 ENV-03 ENV-04 ENV-05", "Electrons (AE8): the map is not in the package, and it was not here"),
    ("Pointing budget, jitter and Monte Carlo", "F-32", "PNT-01 CTL-04 STA-01 STA-02 STA-03", ""),
    ("System budgets: mass, power, data, propellant", "F-31", "", "Sums with margins. Hand calculations check them"),
    ("Optical navigation", "F-22", "", "The estimate from pictures. Only the project's own tests, against the true position of the run"),
    ("Sunlight from the planet on Sun sensors and cells", "F-24", "", "Only the project's own tests. The push of the same light is "
     "compared in ORB-25"),
    ("Flight software in C, and firmware benches", "F-18 F-19", "FIL-05", "The C code must give the same numbers as the run, bit by bit. "
     "The models of the devices on a bench have only the project's own tests"),
    ("NASA's cFS and ground tools", "F-33 F-34", "FIL-03", "Flown with the real cFS, and read by the real Yamcs and AIT-Core, as tests of "
     "the exchange and not of numbers"),
    ("Windows, plots and the 3D View", "F-15 F-16 F-17", "", "They show numbers and do not calculate them. Only the project's own tests"),
)

#: The faults of the app that the comparison found: number, what was wrong, how far off, what is done.
FINDINGS: tuple[tuple[str, str, str, str], ...] = (
    ("EV-1", "Eclipses take the Earth as a sphere", "An eclipse in a low orbit starts up to 6 s early and ends up to 6 s late",
     "A limitation. The comparison with a sphere agrees within 0.5 s"),
    ("EV-2", "A Lambert transfer with whole turns flew the first of two solutions", "A burn of 3.78 km/s in place of 1.05 km/s", "Fixed"),
    ("EV-3", "An orbit around Jupiter also felt the mass of its moons", "1480 km after a day in a low orbit", "Fixed"),
    ("EV-4", "Rounded gravity constants of Mercury, Mars and Venus", "4.6, 0.8 and 0.03 km after a day", "Fixed"),
    ("EV-5", "The recorded angles and speeds of control moment gyros are one step late", "0.07° of attitude at a step of 0.01 s",
     "A limitation: Basilisk writes them before the step"),
    ("EV-6", "The design page said that some control loops have no limit of their gain", "The true limit was 12 to 28 dB", "Fixed"),
    ("EV-7", "The Sun for the eclipses of an imported orbit, and for a thermal case at a beta angle, stood in the axes of the date",
     "0.37° in 2026", "Fixed"),
    ("EV-8", "The planner's windows of a target were too short", "Up to half a step at each end, 5 s at a step of 10 s", "Fixed"),
    ("EV-9", "Orbit files with more than 16 digits in a number are refused", "No number is wrong. The standard allows 16",
     "Unchanged"),
    ("EV-10", "The heights of the US Standard Atmosphere 1976 were geopotential altitudes", "Air too thin by 1 % at 20 km and 15 % at "
     "80 km", "Fixed"),
    ("EV-11", "The NRLMSISE-00 atmosphere takes the magnetic index of the day, and not that of the last hours", "In the storm of "
     "2024-05-11, up to 8 % of the density at 400 km and 33 % at 800 km", "A limitation. It is the model's standard setting, and "
     "Orekit's"),
)
