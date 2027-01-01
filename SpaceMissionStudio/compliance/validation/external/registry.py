"""Which outside program or published source each setting was compared with,
and why some have none (docs/validation.md).

The settings are the fields of the scenario (compliance/docs/ICD_scenario_fields.md).
Three groups are measured, not claimed: ``compliance/tools/validation_recorder.py``
notes which settings had a value of their own in a test that compares a
result with an outside program (``tests/validation``) or with published
values (:data:`PUBLISHED_TESTS`). The settings that no such test uses are
in :data:`REST`, each with one of these answers:

``standard``  took part in a comparison with published values, with its first value;
``record``    changes no result: a name, a file, a note, a colour;
``run``       says how runs are carried out or repeated, not what they compute;
``own``       only this project's own tests check it: no outside program or value was found.

``tests/test_validation_report.py`` checks that every setting has exactly
one answer, so a new setting needs a line here or a comparison."""

from __future__ import annotations

#: Tests that compare results with values that others published: whose values, and the settings that they are about. A test
#: often opens a whole example with many other settings, which it does not check.
PUBLISHED_TESTS = {
    "tests/test_payloads.py": ("Sentinel-2 MSI and Pléiades HiRI (ESA, CNES)", "OpticalConfig OpticalBandConfig"),
    "tests/test_payload_infrared.py": ("Landsat 8 TIRS (USGS, NASA) and CIRC (JAXA)", "InfraredConfig InfraredBandConfig"),
    "tests/test_payload_radar.py": ("TerraSAR-X (DLR) and Sentinel-1 (ESA)", "RadarConfig"),
    "tests/test_payload_receiver.py": ("ITU-R M.2084 and M.2413", "ReceiverConfig TrafficRegionConfig"),
    "tests/test_payload_occultation.py": ("Foelsche et al. 2011 and Kursinski et al. 1997", "OccultationConfig"),
    "tests/test_payload_altimeter.py": ("Jason-3, Poseidon-3B and ICESat-2", "AltimeterConfig"),
    "tests/test_payload_surveillance.py": ("the Space-Based Visible sensor of MSX (Harrison and Chow 1996, Stokes et al. 1998)",
                                           "SurveillanceConfig SpaceTargetConfig"),
    "tests/test_payload_broadband.py": ("del Portillo et al. 2019 and ITU-R S.1528", "BroadbandConfig UserPlaceConfig"),
    "tests/test_link_tables.py": ("Proakis, \"Digital Communications\", and CCSDS 130.1-G",
                                  "EbnoRequirementConfig AttenuationTableConfig LinkTablesConfig"),
    "tests/test_gaseous_attenuation.py": ("the ITU's validation examples of ITU-R P.676-13", ""),
    "tests/test_shielding_dose.py": ("NIST SHIELDOSE-2", ""),
    "tests/test_radiation_dose.py": ("NIST SHIELDOSE-2", ""),
    "tests/test_trapped_radiation.py": ("the AP8 and AE8 models of the NSSDC", ""),
    "tests/test_coverage.py": ("Iridium, Globalstar, Galileo and Sentinel-2 as their operators describe them", ""),
}
#: Comparisons with an outside program that open a whole example, and the settings that they are about.
ONLY_ABOUT = {"test_a_year_of_geostationary_station_keeping_costs_what_the_orbit_needs": "GeoStationKeepingConfig",
              "test_the_draws_of_a_batch_have_the_distribution_that_was_set": "DispersionConfig MonteCarloConfig"}


def about(test: str) -> set[str] | None:
    """The classes that a test's comparison is about; None for all that it uses."""
    file, _, name = test.partition("::")
    named = ONLY_ABOUT.get(name.split("[")[0]) if file.startswith("tests/validation/") else PUBLISHED_TESTS[file][1]
    return None if named is None else set(named.split())


OWN, RECORD, RUN, STANDARD = "own", "record", "run", "standard"
#: Reasons that many classes share.
LABEL = "its name, what it belongs to, or where it came from"
SECTIONS = "sections and lists; their own settings have their own answer"
SUMS = "sums of masses and powers with their margins, against hand calculations (compliance/validation/budgets-vv.md)"
FIRST = "a first value of the same published comparison"
DEVICE = "a model of a device on the firmware bench; no outside model of the same device was found"

#: Fields that only name or describe something, in every class that has them (unless :data:`REST` names them).
LABELS = frozenset("name title label description version source source_id path sha256 color visible".split())
#: The settings that no comparison above uses: {class: {answer: {reason: fields}}}. "*" are all others of the class.
REST: dict[str, dict[str, dict[str, str]]] = {
    "Scenario": {
        RECORD: {"the scenario's identity and its history": "name description config_file configuration scenario_id schema_version value_marks presets imports "
                 "fsw_exports",
                 SECTIONS: "spacecraft ground_stations links "
                 "gravity space_weather sim_settings mission_sequence payloads operations dockings contact_studies solve "
                 "monte_carlo sweep firmware"},
        RUN: {"the program's own rules, changed by hand": "overrides"}},
    "ActuatorConfig": {RECORD: {"a section; see MountConfig": "mount"}},
    "AltimeterConfig": {STANDARD: {FIRST: "*"}},
    "ApproachConfig": {OWN: {"the path and its force against the equations of Clohessy and Wiltshire and the rocket equation "
                             "(tests/test_approach.py)": "*"}},
    "AttenuationTableConfig": {OWN: {"how a table of the user is read": "includes_gases"}},
    "AttitudeEntryConfig": {OWN: {"the passes that start an entry (tests/test_attitude_timeline.py)": "ground_station"}},
    "AttitudeTargetConfig": {OWN: {"the same geometry with the place of a named target (tests/test_attitude_timeline.py)": "name"}},
    "BenchFault": {OWN: {"a fault put into a signal of the firmware bench; a rule, not a model of nature": "*"}},
    "BroadbandConfig": {STANDARD: {FIRST: "*"}},
    "BudgetBusConfig": {OWN: {SUMS: "*"}},
    "BudgetEquipmentConfig": {RECORD: {"what it is called, and where it is counted": "subsystem mass_column bus mass_in_model "
                                       "power_modes"}, OWN: {SUMS: "*"}},
    "BudgetModeConfig": {OWN: {SUMS: "*"}},
    "BudgetPowerModeConfig": {OWN: {SUMS: "*"}},
    "BudgetsConfig": {RECORD: {SECTIONS: "buses power_margins equipment modes link_tables pointing run"}, OWN: {SUMS: "*"}},
    "BuildCommands": {RUN: {"how the user's firmware is built": "*"}},
    "BusConfig": {OWN: {"how values are packed for the bus of a firmware bench; the CCSDS packets of a run are read by "
                        "space_packet_parser": "*"}},
    "CaseConfig": {RECORD: {"its name and its text": "id title requirement"},
                   RUN: {"how long, how often and with which seed a firmware case runs": "kind duration_s runs seed between_runs"},
                   OWN: {"what a firmware case does and what it must meet": "*"}},
    "CfsConfig": {OWN: {"flown against NASA's real cFS in cpp/tests/test_cfs_real.py; a run of this project, not a comparison "
                        "of numbers": "*"}},
    "CfsLimitsConfig": {OWN: {"flown against NASA's real cFS (LC and SC) in cpp/tests/test_cfs_real.py": "*"}},
    "CfsMessageConfig": {OWN: {"flown against NASA's real cFS in cpp/tests/test_cfs_real.py": "*"}},
    "CfsMissionConfig": {OWN: {"the time that cFS gets; read back in cpp/tests/test_cfs_real.py": "*"}},
    "CoilParameters": {OWN: {DEVICE + " beyond its circuit": "*"}},
    "Command": {RECORD: {"its label, and the steps in it": "label children enabled"}},
    "CommandArgumentConfig": {RECORD: {"the description of a command of the ground link; Yamcs and AIT-Core read it in "
                                       "cpp/tests/test_ground_tools.py": "*"}},
    "CommsPointingConfig": {OWN: {"when the antenna turns to a station; the direction to it is compared in ATT-17": "*"}},
    "ConstantThrustConfig": {OWN: {"the same thrust model as in ORB-09, with another direction or specific impulse "
                                   "(tests/test_constant_thrust.py)": "*"}},
    "ContactStudyConfig": {RECORD: {LABEL: "name docking"},
                           OWN: {"friction, tilt and the latch against hand calculations (tests/test_contact.py)": "*"}},
    "ControlDesignConfig": {OWN: {"the gains of a second-order system by hand calculation": "*"}},
    "CriterionConfig": {OWN: {"how a firmware case is judged: a rule on a signal": "*"}},
    "DataHandlingConfig": {OWN: {"the power that the transmitter takes": "transmitter_power_w"}},
    "DataHandlingParameters": {OWN: {"how full the store is, in a firmware bench": "*"}},
    "DesignedControllerConfig": {OWN: {"the other forms and limits of the controller; the frequency response of the same engine "
                                       "is compared in CTL-01 to CTL-04": "*"}},
    "DetumbleConfig": {OWN: {"how long the rate must stay low": "hold_s"}},
    "DeviceGroup": {RECORD: {"the list of devices that a firmware bench offers; not typed by a user": "*"}},
    "DispersionConfig": {RECORD: {LABEL: "target"},
                         OWN: {"the spread of an element or an angle: the same draws as in STA-02": "*"}},
    "DispersionSpec": {OWN: {"the spread of a firmware case's settings": "*"}},
    "DockingConfig": {RECORD: {LABEL: "name"},
                      OWN: {"the capture, the push and a port on an arm against hand calculations (tests/test_docking.py, "
                            "tests/test_arm_docking.py)": "*"}},
    "DriveParameters": {OWN: {DEVICE + " beyond its circuit": "*"}},
    "EntryConfig": {RECORD: {"names of functions of the user's firmware": "*"}},
    "FacePropertyConfig": {RECORD: {"which face, and the name of its material": "part face material"},
                           OWN: {"how a face reflects; the force on such a face is compared in ATT-18": "*"}},
    "FacetConfig": {OWN: {"the drag of a face in place of the spacecraft's; the force is compared in ATT-18": "drag_coeff"}},
    "FirmwareConfig": {RECORD: {"its version and its sections": "*"}},
    "FirmwareProject": {RECORD: {"names and files of a project": "id name interface spacecraft source last_build bus cases"},
                        RUN: {"how often the firmware is called": "rate_hz"}, OWN: {DEVICE: "*"}},
    "FlightSoftwareConfig": {OWN: {"chains of Basilisk's own modules; their control laws are compared in ATT-08 to ATT-17": "*"}},
    "FswExportRecord": {RECORD: {"what was exported, and when": "*"}},
    "FswModeConfig": {RECORD: {"a name for a mode": "name"},
                      OWN: {"a mode that a transition starts; the modes themselves are compared in ATT-08 to ATT-17": "*"}},
    "FswModuleConfig": {OWN: {"settings of Basilisk's own modules in a chain (tests/test_fsw_chain.py)": "*"}},
    "FuelTankConfig": {OWN: {"Basilisk's own tank, against the rocket equation": "*"}},
    "GeoStationKeepingConfig": {STANDARD: {"held at its first value in SKP-01": "*"}},
    "GravityConfig": {OWN: {"sunlight that the planet sends back onto solar cells": "albedo"}},
    "GroundLinkConfig": {RUN: {"how often packets go out; Yamcs and AIT-Core read them in cpp/tests/test_ground_tools.py": "*"}},
    "HeaterParameters": {OWN: {DEVICE: "*"}},
    "HingedSegmentConfig": {OWN: {"the damping of the latch, and solar cells on a segment (tests/test_arms.py)": "*"}},
    "ImportRecord": {RECORD: {LABEL: "*"}},
    "ImuParameters": {OWN: {DEVICE: "*"}},
    "InfraredConfig": {STANDARD: {FIRST: "*"}},
    "InstrumentConfig": {OWN: {"the power that the instrument takes": "power_w"}},
    "InterfaceFacts": {RECORD: {"what an interface of the firmware bench allows; not typed by a user": "*"}},
    "InterfaceRef": {RECORD: {LABEL: "*"}},
    "LandmarkNavigationConfig": {RUN: {"the seed of its noise": "seed"},
                                 OWN: {"the filter finds the orbit of a run again (tests/test_landmarks.py); no outside "
                                       "program with the same filter was found": "*"}},
    "LastBuild": {RECORD: {LABEL: "*"}},
    "LauncherConfig": {RECORD: {LABEL: "envelope source"},
                       OWN: {"whether the model fits into a volume that the user types, against hand calculations": "*"}},
    "LibrationStationKeepingConfig": {OWN: {"the burns that hold an orbit near L1 or L2, by this project's method "
                                            "(tests/test_libration_station_keeping.py); the orbits are compared in ORB-22": "*"}},
    "Limit": {OWN: {"a limit that NASA's cFS LC watches, flown in cpp/tests/test_cfs_real.py": "*"}},
    "LinkPacketConfig": {RUN: {"which packets go out, and how often": "*"}},
    "MagneticMomentumManagementConfig": {OWN: {"the gain of Basilisk's own module": "*"}},
    "MagnetometerParameters": {OWN: {DEVICE: "*"}},
    "MassBudgetConfig": {RECORD: {LABEL: "limit_source"},
                         OWN: {"sums with the margins of ECSS or AIAA S-120A, against hand calculations": "*"}},
    "MaterialConfig": {RECORD: {LABEL: "name source library"},
                       OWN: {"values that the user types, or the library's own, which name their source "
                             "(docs/models/materials.md)": "*"}},
    "ModeTransitionConfig": {OWN: {"a rule that changes the mode at a value of a signal": "*"}},
    "ModelAnalysesConfig": {RUN: {"how many rays": "samples"}, RECORD: {"a list of places": "observers"},
                            OWN: {"brightness, exposure, blinding and shading over a run against published formulas and hand "
                                  "calculations (compliance/validation/model-analyses-vv.md); the rays themselves are compared in "
                                  "SHP-02": "*"}},
    "ModelGroupConfig": {OWN: {"how a group of parts is placed: the same turn and move as for a part, which SHP-01 compares": "*"}},
    "ModelJointConfig": {OWN: {"the angle that a joint of the drawing has": "*"}},
    "ModelMassPropertiesConfig": {RECORD: {"values that the user types or reads from a file": "*"}},
    "ModelMeshConfig": {RECORD: {LABEL: "path sha256"},
                        OWN: {"the unit and the up axis of a 3D file that is read": "*"}},
    "ModelPartConfig": {RECORD: {LABEL: "source_id material maturity mesh_index mesh_group"},
                        OWN: {"another number of sides, or a scale": "*"}},
    "MomentumDumpingConfig": {OWN: {"Basilisk's own module for dumping wheels with thrusters": "*"}},
    "MonteCarloConfig": {RUN: {"how many runs, with which seed": "enabled num_runs thread_count verbose seed"},
                         RECORD: {SECTIONS: "dispersions requirements outcomes"},
                         OWN: {"how the draws are spread; the statistics of the draws are compared in STA-02": "sampling"}},
    "MonteCarloOutcomeConfig": {RECORD: {"which series is reduced to one number": "*"}},
    "MonteCarloRequirementConfig": {RECORD: {LABEL: "name spacecraft outcome"},
                                    STANDARD: {"the limits of a probability are compared with R in STA-01, by a direct call": "*"}},
    "MountConfig": {RECORD: {"the part that it is on": "part"},
                    OWN: {"angles to the Sun, the Earth and the Moon, and the cone of a plume, against hand calculations": "*"}},
    "MountedEquipmentConfig": {RECORD: {LABEL: "kind mount mass_kg maturity subsystem source_id"},
                               OWN: {"the torques of a layout of thrusters against a hand calculation": "thrust_n"}},
    "NavigationErrorConfig": {RUN: {"the seed of its noise": "seed"},
                              OWN: {"the random walk of Basilisk's own module, held within its bounds, and the drift while a "
                                    "sensor is blinded": "*"}},
    "ObserverSiteConfig": {RECORD: {LABEL: "name"},
                           OWN: {"a place on the Earth; the same geometry as a ground station in LNK-01": "*"}},
    "OccultationConfig": {STANDARD: {FIRST: "*"}},
    "OpticalConfig": {STANDARD: {FIRST: "*"}},
    "OpticalNavigationConfig": {RUN: {"the seed of its noise": "seed"},
                                OWN: {"the filter finds the orbit of a run again (tests/test_optical_navigation_run.py); no "
                                      "outside program with the same filter was found": "*"}},
    "OrbitIC": {STANDARD: {"the state that these settings give is compared with Orekit in ORB-22, by a direct call":
                           "libration_system libration_point libration_family libration_branch libration_amplitude_km "
                           "libration_phase_deg libration_y_amplitude_km libration_z_phase_deg"},
                OWN: {"the axes that the elements refer to": "element_frame"}},
    "PartPoseConfig": {RECORD: {"how the drawing looks when it is stowed": "*"}},
    "PayloadConfig": {RECORD: {LABEL: "kind spacecraft equipment", SECTIONS: "optical radar infrared receiver occultation "
                                "altimeter surveillance broadband"},
                      OWN: {"where it looks, and a height in place of the orbit's, against hand calculations": "boresight_b along_b "
                            "off_nadir_deg altitude_km",
                            "the power and the data that a payload hands on to the budgets": "power_w standby_power_w duty_cycle"}},
    "PayloadsConfig": {RECORD: {SECTIONS: "items"}},
    "PhasingKeepingConfig": {RECORD: {LABEL: "chief_spacecraft"},
                             OWN: {"the distance that two spacecraft keep along one orbit, by this project's method "
                                   "(tests/test_orbit_maintenance.py); their motion is compared in ORB-23": "*"}},
    "PointingConfig": {RECORD: {SECTIONS: "requirements contributors"},
                       OWN: {"what the budget is about": "*"}},
    "PointingContributorConfig": {RECORD: {LABEL: "name group equipment sensor"},
                                  OWN: {"how errors add up, by the ESA Pointing Error Engineering Handbook; its factors are "
                                        "compared with R in PNT-01": "*"}},
    "PointingLoadConfig": {OWN: {"power that is used in one pointing mode": "*"}},
    "PointingRequirementConfig": {RECORD: {LABEL: "name modes"},
                                  OWN: {"the limits; their factors are compared with R in PNT-01": "*"}},
    "PowerMarginConfig": {OWN: {SUMS: "*"}},
    "PowerParameters": {OWN: {DEVICE: "*"}},
    "PresetRecord": {RECORD: {LABEL: "*"}},
    "ProgramCommandConfig": {RECORD: {"a command of the user's flight software": "*"}},
    "PropellantBudgetConfig": {OWN: {"sums with the rocket equation against hand calculations "
                                     "(compliance/validation/budgets-vv.md)": "*"}},
    "RFLinkConfig": {OWN: {"a pattern that the user types, and the level behind the antenna; ITU-R S.1528 is compared in the "
                           "broadband payload": "*"}},
    "RadarConfig": {STANDARD: {FIRST: "*"}},
    "ReceiverConfig": {STANDARD: {FIRST: "*"}},
    "RoeFormationConfig": {RECORD: {LABEL: "chief_spacecraft targets"},
                           OWN: {"a formation in relative orbital elements, by the method of D'Amico and others "
                                 "(tests/test_roe_formation.py); the motion is compared in ORB-23": "*"}},
    "RoeTargetConfig": {OWN: {"the formation that is wanted, and when": "*"}},
    "RunPowerConfig": {OWN: {"which loads a run has": "*"}},
    "SegmentConfig": {OWN: {"a signal that a firmware case plays": "*"}},
    "SensorConfig": {RECORD: {"a section; see MountConfig": "mount"}},
    "SilCommand": {RUN: {"commands to the user's flight software in a run": "*"}},
    "SilFault": {OWN: {"a fault put into a signal": "*"}},
    "SilSetup": {RECORD: {"its sections": "*"}},
    "SimSettings": {RUN: {"the steps of the tasks, and the seed": "seed environment_task_rate_s fsw_task_rate_s"},
                    STANDARD: {"DE430 through SPICE, held at its first value in every comparison with GMAT": "ephemeris"}},
    "SlidingSegmentConfig": {OWN: {"its speed, its drive, its latch and its cells; the same equations as for a hinge in ATT-05 to "
                                   "ATT-07": "*"}},
    "SloshConfig": {OWN: {"the damping typed in another unit": "damping_n_s_m"}},
    "SolarArrayConfig": {OWN: {"the array's drive that follows the Sun, against hand calculations": "*"}},
    "SolveConfig": {RUN: {"how long the solve tries": "max_iterations"}},
    "SourcedValue": {RECORD: {"a number of a budget with its source": "*"}},
    "SourceConfig": {RUN: {"how the user's firmware is built": "*"}},
    "SpaceWeatherConfig": {RECORD: {"where its files are": "local_file_path cache_dir msfc_file_path atmosphere_table_file"},
                           OWN: {"the order of the sources of the solar activity, and a table of the air; the table of the US "
                                 "Standard Atmosphere is compared in ENV-07": "*"}},
    "SpacecraftConfig": {RECORD: {SECTIONS: "orbit sensors actuators facets power rf_link data_handling solar_arrays slosh "
                                  "hinged_segments sliding_segments station_keeping geo_station_keeping constant_thrust detumble "
                                  "propellant_budget model model_analyses budgets comms_pointing magnetic_momentum_management "
                                  "navigation_error thermal attitude_timeline control_design flight_software ground_link cfs libration_station_keeping phasing_keeping "
                                  "roe_formation optical_navigation landmark_navigation momentum_dumping fuel_tank"},
                         OWN: {"which faces shade each other from the sunlight; the rays are compared in SHP-02": "*"}},
    "SpacecraftModelConfig": {RECORD: {"sections and lists; their own settings have their own answer": "*"}},
    "StarTrackerParameters": {OWN: {DEVICE: "*"}},
    "StateSpaceConfig": {OWN: {"a controller as matrices; the same frequency response as in CTL-01 to CTL-04": "*"}},
    "StationKeepingConfig": {OWN: {"when a burn may start, and how it is split (tests/test_orbit_maintenance.py)": "*"}},
    "SunSensorParameters": {OWN: {DEVICE: "*"}},
    "SurveillanceConfig": {STANDARD: {FIRST: "*"}},
    "SweepConfig": {RUN: {"which values a sweep flies": "*"}},
    "SweepVariableConfig": {RUN: {"which values a sweep flies": "*"}},
    "ThermalCaseConfig": {OWN: {"how a case changes the environment (compliance/validation/thermal-vv.md)": "*"}},
    "ThermalConductorConfig": {RECORD: {"a material's name": "material"},
                               OWN: {"one conductivity in place of a table, which THM-01 compares": "*"}},
    "ThermalConfig": {RECORD: {"its version, its sections, and what the editor keeps": "*"}},
    "ThermalDissipationConfig": {RECORD: {"where a power comes from": "source"}},
    "ThermalDispersionConfig": {OWN: {"the spread of a thermal value: the same draws as in STA-02": "*"}},
    "ThermalElementMoveConfig": {RECORD: {"an element that the user gives to another node": "*"}},
    "ThermalEnvironmentConfig": {OWN: {"the flux of the Sun and of the planet, against hand calculations; what a plate sees of "
                                       "a planet is compared in THM-05": "*"}},
    "ThermalFaceConfig": {RECORD: {"which face, its node and the name of its coating": "part face node coating"},
                          OWN: {"a factor on an area, a blanket of foils, and which faces count as a radiator": "area_scale "
                                  "mli_effective_emittance radiator"}},
    "ThermalGenerationConfig": {OWN: {"how the app proposes a mesh; the solution on a mesh is compared in THM-02": "*"}},
    "ThermalGenerationPartConfig": {OWN: {"how the app proposes a mesh; the solution on a mesh is compared in THM-02": "*"}},
    "ThermalHeaterConfig": {OWN: {"a heater that is off, and its control by duty or by mode": "*"}},
    "ThermalHeaterControlConfig": {OWN: {"a heater with a duty, a second thermostat or set points for each mode; a simple "
                                         "thermostat is compared in THM-01": "*"}},
    "ThermalMarginsConfig": {OWN: {"the margins of ECSS-E-ST-31C that are taken from a limit": "*"}},
    "ThermalMeshConfig": {OWN: {"triangles, and other sizes on some faces; a mesh of rectangles is compared in THM-02": "*"}},
    "ThermalMonteCarloConfig": {RUN: {"how many runs, with which seed": "runs seed"},
                                RECORD: {"sections": "case dispersions"},
                                OWN: {"the confidence of a percentile; compared with R in STA-01 by a direct call": "*"}},
    "ThermalNodeConfig": {RECORD: {"its parts and the name of its material": "parts material", "limits that results are held against":
                                   "operating_c survival_c"},
                          OWN: {"one specific heat in place of a table, which THM-01 compares": "specific_heat_j_kg_k",
                                "its first temperature": "initial_c"}},
    "ThermalParameterConfig": {RECORD: {"a name for a value that is used more than once": "*"}},
    "ThermalProfileConfig": {OWN: {"factors by eclipse, mode or contact in place of a table, which THM-07 compares": "*"}},
    "ThermalRadiationConfig": {OWN: {"which shading and exchange a solve has; the view factors are compared in THM-03 and "
                                     "THM-04": "*"}},
    "ThermalSensorConfig": {RECORD: {"a name for a node that is read": "*"}},
    "ThermalSolverConfig": {OWN: {"how a solve starts": "*"}},
    "TorqueFilterConfig": {OWN: {"which axes a filter acts on": "axes"}},
    "ValueMark": {RECORD: {LABEL: "*"}},
    "ValveParameters": {OWN: {DEVICE: "*"}},
}


def rest() -> dict[str, dict[str, tuple[str, str]]]:
    """{class: {field or "*": (answer, reason)}} from :data:`REST`."""
    return {name: {field: (answer, reason) for answer, reasons in answers.items() for reason, fields in reasons.items()
                   for field in fields.split()} for name, answers in REST.items()}


def answers(icd: dict[str, list[str]], program: dict[str, set], published: dict[str, set]) -> dict[str, dict[str, tuple[str, str]]]:
    """{class: {field: (answer, reason)}} for every setting; raises ``ValueError`` with the settings that have no answer,
    and the lines of :data:`REST` that no setting needs."""
    told, out, problems = rest(), {}, []
    for name, fields in icd.items():
        mine, used, out[name] = told.pop(name, {}), set(), {}
        for field in fields:
            measured = "program" if field in program.get(name, ()) else "published" if field in published.get(name, ()) else ""
            if field in mine:
                used.add(field)
                out[name][field] = mine[field]
                if measured and mine[field][0] != RECORD:
                    problems.append(f"{name}.{field} is compared now: take it out of REST")
            elif field in LABELS:
                out[name][field] = (RECORD, LABEL)
            elif measured:
                out[name][field] = (measured, "")
            elif "*" in mine:
                used.add("*")
                out[name][field] = mine["*"]
            else:
                problems.append(f"{name}.{field} has no answer")
        problems += [f"{name}.{key} in REST is not needed" for key in mine.keys() - used]
    problems += [f"{name} in REST is not a class of the scenario" for name in told]
    if problems:
        raise ValueError("compliance/validation/external/registry.py: " + "; ".join(problems))
    return out
