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
"""The inputs of the external validation (docs/validation.md): plain data,
without SpaceMissionStudio or Basilisk, so the reference programs' own
environments can import it. The generators in
``compliance/validation/external/`` give these inputs to the reference
program, and the tests in ``tests/validation/`` give the same inputs to
SpaceMissionStudio."""

from __future__ import annotations

from dataclasses import dataclass, field




@dataclass(frozen=True)
class OrbitCase:
    """One orbit that a reference program and the app propagate from the same
    state (axes of EME2000, centred on the central body). ``changes`` are
    the other settings of the app's scenario, by dotted path."""

    name: str
    central_body: str  # the app's name
    epoch_utc: str
    r_km: tuple
    v_km_s: tuple
    hours: float
    output_step_s: float
    tolerance_m: float
    note: str
    degree: int = 0
    order: int | None = None
    third_bodies: tuple = ()
    step_s: float = 10.0
    changes: dict = field(default_factory=dict)


#: ORB-01: the gravity fields of bodies other than the Earth, each in a low near-polar orbit, where its terms are
#: largest. ORB-02: a field cut at an order. ORB-03: an orbit around the Sun with the pull of the planets.
GMAT_ORBITS = (
    OrbitCase("moon_grgm900c", "moon", "2026-03-01T00:00:00", (1838.0, 0.0, 0.0), (0.0, 0.17, 1.6242), 24.0, 1200.0,
              10.0, "the Moon's field GRGM900C to degree and order 60, 100 km near-polar orbit", 60),
    OrbitCase("mars_ggm2b", "mars barycenter", "2026-03-01T00:00:00", (3796.19, 0.0, 0.0), (0.0, -0.40, 3.3349), 24.0,
              1200.0, 1.0, "Mars's field GGM2B to degree and order 50, 400 km near-polar orbit", 50),
    OrbitCase("venus_mgnp180u", "venus", "2026-03-01T00:00:00", (6351.8, 0.0, 0.0), (0.0, 0.5, 7.134), 24.0, 1200.0,
              1.0, "Venus's field MGNP180U to degree and order 50, 300 km near-polar orbit", 50),
    OrbitCase("earth_order_cut", "earth", "2024-06-01T00:00:00", (6778.137, 0.0, 0.0), (0.0, 4.668322, 6.083876), 24.0,
              1200.0, 1.0, "the Earth's field GGM03S to degree 12 and order 4, 400 km orbit", 12, 4),
    OrbitCase("sun_planets", "sun", "2026-03-01T00:00:00", (-1.5e8, 3.0e7, 1.0e7), (-5.0, -27.0, -11.0), 2400.0, 86400.0,
              1000.0, "a 100-day orbit around the Sun with the pull of Venus, the Earth, Mars and Jupiter",
              third_bodies=("venus", "earth", "mars barycenter", "jupiter barycenter"), step_s=3600.0),
    OrbitCase("geo_month", "earth", "2026-03-01T00:00:00", (42164.17, 0.0, 0.0), (0.0, 3.07466, 0.005), 720.0, 21600.0,
              100.0, "a geostationary orbit without control for 30 days: field 10 x 10, Sun, Moon and sunlight pressure",
              10, third_bodies=("sun", "moon"), step_s=60.0,
              changes={"sat.enable_srp": True, "sat.srp_area_m2": 10.0, "sat.srp_coeff": 1.3}),
    OrbitCase("molniya", "earth", "2026-03-01T00:00:00", (-4000.0, 0.0, -5700.0), (0.0, -9.9, 0.0), 168.0, 3600.0, 30.0,
              "a very elliptical orbit for 7 days: field 20 x 20, Sun and Moon", 20, third_bodies=("sun", "moon")),
    OrbitCase("drag_jacchia_roberts", "earth", "2024-06-01T00:00:00", (6778.137, 0.0, 0.0), (0.0, 4.668322, 6.083876),
              24.0, 1200.0, 1600.0, "drag with the Jacchia-Roberts atmosphere and the observed Sun of 2024, 400 km",
              changes={"sat.enable_drag": True, "sat.drag_area_m2": 1.0, "sat.drag_coeff": 2.2,
                       "sat.dry_mass_kg": 100.0, "space_weather.atmosphere_model": "jacchia_roberts"}),
)
#: The tolerance of a drag case is 5 % of the distance that the drag moves the spacecraft in the arc (32 km), as in
#: V-04e: the models take the daily space weather in slightly different ways.

LEO_R_KM, LEO_V_KM_S = (6778.137, 0.0, 0.0), (0.0, 4.668322, 6.083876)

#: ORB-07: a run with three burns at once and in the three frames of a maneuver.
IMPULSES = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "coast_s": 3000.0,
            "burns": (("inertial", (10.0, -5.0, 20.0)), ("vnb", (30.0, 5.0, -8.0)), ("rtn", (-4.0, 12.0, 25.0)))}
#: ORB-08: burns with thrust over time: the thrust turns with the velocity, or keeps its direction.
FINITE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 500.0,
          "coast_s": 1200.0, "burn_s": 900.0, "thrust_n": 200.0, "isp_s": 300.0, "after_s": 6000.0,
          "directions": {"vnb_frame": (1.0, 0.1, -0.2), "vnb_inertial": (1.0, 0.0, 0.0)}}
#: ORB-09: a small thrust all the time.
LOW_THRUST = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 150.0,
              "thrust_n": 0.05, "isp_s": 1500.0, "propellant_kg": 5.0, "hours": 48.0, "output_step_s": 3600.0}
#: ORB-10: where a Mission Sequence step stops. Each event starts from the same state.
EVENTS = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 500.0, 300.0), "v_km_s": (-0.9, 5.2, 6.1)}
#: ORB-11: eclipses, by orbit: a low one with the longest eclipses and a geostationary one near the equinox.
ECLIPSES = {"leo": {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "hours": 24.0},
            "geo": {"epoch_utc": "2026-03-15T00:00:00", "r_km": (42164.17, 0.0, 0.0), "v_km_s": (0.0, 3.07466, 0.0),
                    "hours": 72.0}}
#: ORB-12: orbits given as states, for their classical elements.
STATES = (((7000.0, 500.0, 300.0), (-0.9, 5.2, 6.1)), ((-4000.0, 0.0, -5700.0), (0.0, -9.9, 0.0)),
          ((42164.17, 10.0, -20.0), (0.001, 3.0746, 0.01)), ((-2000.0, 6500.0, 1000.0), (-6.5, -2.5, -3.9)),
          ((12000.0, -9000.0, 4000.0), (3.0, 3.5, -2.0)))

# --- Cases for Orekit -----------------------------------------------------------------------------------------------

#: ORB-20: two-line elements (made up, in the format of the real ones), and the time after their epoch.
TLES = {"low": ("1 99001U 26001A   26060.50000000  .00002182  00000-0  40000-4 0  9998",
                "2 99001  97.6000  70.1000 0012000 120.3000 239.9000 15.05000000    15", "2026-03-04T06:00:00"),
        "geostationary": ("1 99002U 26002A   26060.25000000 -.00000120  00000-0  00000+0 0  9994",
                          "2 99002   0.0500  90.0000 0002000 200.0000  40.0000  1.00270000    15",
                          "2026-03-10T00:00:00"),
        "molniya": ("1 99003U 26003A   26060.75000000  .00000200  00000-0  10000-3 0  9994",
                    "2 99003  63.4000 150.0000 7200000 270.0000  15.0000  2.00600000    15", "2026-03-06T12:00:00")}
#: ORB-21: a Walker constellation (T/P/F).
WALKER = {"satellites": 24, "planes": 6, "phasing": 2, "altitude_km": 1200.0, "inclination_deg": 55.0}
#: ORB-22: halo orbits by their height above the plane at the start, as a part of the primaries' distance.
HALOS = {"sun_earth L1": (1.0e-3, 2.0e-3, 4.0e-3), "sun_earth L2": (1.0e-3, 2.0e-3, 4.0e-3),
         "earth_moon L1": (0.02, 0.05), "earth_moon L2": (0.02, 0.05)}
#: ORB-23: two spacecraft in near circular orbits.
RELATIVE = {"epoch_utc": "2026-03-01T00:00:00", "chief": (LEO_R_KM, LEO_V_KM_S),
            "deputy": ((6778.637, 1.2, -0.4), (0.0009, 4.6674, 6.0841)), "hours": 3.0, "step_s": 600.0}
#: LNK-01: a ground station and a spacecraft over two days.
STATION = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "hours": 48.0,
           "latitude_deg": 52.5, "longitude_deg": 13.4, "height_m": 120.0, "min_elevation_deg": 5.0,
           "frequency_hz": 8.2e9}
#: TIM-01: times for the time scales, and for the directions of bodies and their rotation.
TIMES = ("2001-01-01T00:00:00", "2012-07-01T00:00:00", "2016-12-31T23:59:59", "2020-02-29T12:34:56.789",
         "2026-03-01T06:00:00")
BODIES = ("moon", "mars", "venus", "mercury", "jupiter barycenter")
#: ORB-24: transfers to a point in a given time: state, target [km], time [s], whole turns before.
LAMBERT = {"raise": (LEO_R_KM, LEO_V_KM_S, (-3200.0, 4900.0, 5600.0), 2400.0, 0),
           "long_way": (LEO_R_KM, LEO_V_KM_S, (2500.0, -4700.0, -6100.0), 4300.0, 0),
           "one_turn": (LEO_R_KM, LEO_V_KM_S, (-3200.0, 4900.0, 5600.0), 9500.0, 1)}
#: ORB-25: the push of the sunlight that the Earth reflects and of its infrared, over one orbit.
EARTHSHINE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 100.0,
              "area_m2": 10.0, "coefficient": 1.3, "step_s": 120.0, "seconds": 5520.0}
#: ORB-01, for the two bodies whose fields GMAT cannot take.
OREKIT_ORBITS = (
    OrbitCase("mercury_hgm008", "mercury", "2026-03-01T00:00:00", (2839.7, 0.0, 0.0), (0.0, 0.3, 2.7695), 24.0, 1200.0,
              50.0, "Mercury's field HgM008 to degree and order 50, 400 km near-polar orbit", 50),
    OrbitCase("jupiter_jup365", "jupiter barycenter", "2026-03-01T00:00:00", (75000.0, 0.0, 0.0), (0.0, 10.0, 39.87),
              24.0, 1200.0, 10.0, "Jupiter's field JUP365 to degree 10, 3500 km near-polar orbit", 10),
)

# --- The environment ------------------------------------------------------------------------------------------------

#: ENV-01: the density at places in space: time, latitude and longitude [deg], height [km].
DENSITY_POINTS = tuple((when, lat, lon, height) for when in ("2024-05-11T03:00:00", "2019-12-15T15:30:00")
                       for lat, lon in ((0.0, 0.0), (52.0, 120.0), (-75.0, -60.0)) for height in (200.0, 400.0, 800.0))
#: ENV-02, ENV-03: the magnetic field at places in space: year, latitude and longitude [deg], height [km].
FIELD_POINTS = tuple((lat, lon, height) for lat, lon in ((0.0, 0.0), (52.0, 13.0), (-30.0, -45.0), (85.0, 100.0),
                                                         (-70.0, 140.0), (30.0, -100.0)) for height in (0.0, 500.0, 2000.0))
FIELD_YEARS = (1960.0, 1970.0, 2026.5)
#: ENV-04: the flux in the radiation belts at B/B0 and L, above energies [MeV].
BELT_POINTS = tuple((ratio, shell) for shell in (1.2, 1.5, 2.0, 3.0, 4.5, 6.0) for ratio in (1.0, 1.3, 2.5))
BELT_ENERGIES = {"proton": (0.5, 1.0, 10.0, 30.0, 100.0), "electron": (0.1, 0.5, 1.0, 2.0, 4.0)}
#: ENV-05: the dose behind aluminium of two spectra n(E) = A exp(-E / E0) [1/(cm^2 MeV)], E in MeV.
DOSE = {"electron": {"amplitude": 1e12, "folding_mev": 0.6, "low_mev": 0.05, "high_mev": 8.0},
        "proton": {"amplitude": 1e9, "folding_mev": 25.0, "low_mev": 1.0, "high_mev": 300.0},
        "depths_mm": tuple(0.3 * 10.0 ** (k / 20.0) for k in range(29)), "materials": {"silicon": 3, "aluminium": 1, "water": 11,
                                                                       "gallium_arsenide": 7}}
#: ENV-06: the magnetic field that a magnetometer measures along an orbit.
MAGNETOMETER = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "hours": 1.5, "step_s": 300.0}

#: ATT-01 to ATT-06: a spacecraft in free fall that tumbles, with one kind of moving part each. ``hub`` is the body
#: without the part. ``joints`` are the app's settings of the part; the reference program makes its own model of them.
BOX_INERTIA = (22.0, 1.5, -0.8, 1.5, 30.0, 0.6, -0.8, 0.6, 15.0)  # [kg m^2] about the body's centre of mass
MOVING_PARTS = {
    "rigid": {"kind": "none", "parts": ()},
    "flexible_panel": {"kind": "panel", "parts": (
        {"name": "wing", "mass_kg": 6.0, "span_m": 2.0, "width_m": 0.8, "hinge_position_b": (0.5, 0.0, 0.1),
         "deploy_direction_b": (1.0, 0.0, 0.0), "normal_b": (0.0, 0.0, 1.0), "first_mode_hz": 0.15, "damping_ratio": 0.01,
         "initial_deflection_deg": 4.0, "initial_rate_deg_s": 0.0},)},
    "slosh_spring": {"kind": "slosh", "parts": (
        {"name": "tank", "model": "spring_mass", "mass_kg": 8.0, "position_b_m": (0.1, 0.0, -0.3),
         "axis_b": (1.0, 0.0, 0.0), "frequency_hz": 0.05, "damping_ratio": 0.02, "initial_displacement_m": 0.05},)},
    "slosh_pendulum": {"kind": "slosh", "parts": (
        {"name": "tank", "model": "pendulum", "mass_kg": 8.0, "position_b_m": (0.0, 0.0, -0.4), "axis_b": (0.0, 0.0, -1.0),
         "length_m": 0.25, "damping_n_s_m": 0.0},)},
    "arm": {"kind": "hinged", "parts": (
        {"name": "upper", "mass_kg": 5.0, "joint_position_b_m": (0.5, 0.0, 0.0), "joint_axis_b": (0.0, 1.0, 0.0),
         "center_of_mass_b_m": (1.0, 0.0, 0.0), "inertia_kg_m2": (0.05, 0, 0, 0, 0.45, 0, 0, 0, 0.45),
         "initial_angle_deg": 20.0, "moves": ((20.0, 80.0),), "max_rate_deg_s": 1.0, "max_acceleration_deg_s2": 0.1,
         "drive_frequency_hz": 0.1, "drive_damping_ratio": 1.0},
        {"name": "lower", "attached_to": "upper", "mass_kg": 3.0, "joint_position_b_m": (1.5, 0.0, 0.0),
         "joint_axis_b": (0.0, 0.6, 0.8), "center_of_mass_b_m": (2.0, 0.0, 0.0),
         "inertia_kg_m2": (0.03, 0, 0, 0, 0.27, 0, 0, 0, 0.27), "initial_angle_deg": 0.0, "moves": ((40.0, -45.0),),
         "max_rate_deg_s": 1.5, "max_acceleration_deg_s2": 0.2, "drive_frequency_hz": 0.15, "drive_damping_ratio": 0.8})},
    "boom": {"kind": "sliding", "parts": (
        {"name": "stage1", "mass_kg": 4.0, "joint_axis_b": (1.0, 0.0, 0.0), "center_of_mass_b_m": (0.6, 0.1, 0.0),
         "inertia_kg_m2": (0.02, 0, 0, 0, 0.3, 0, 0, 0, 0.3), "moves": ((10.0, 1.0),), "max_speed_m_s": 0.05,
         "max_acceleration_m_s2": 0.005, "drive_frequency_hz": 0.1, "drive_damping_ratio": 1.0},
        {"name": "stage2", "attached_to": "stage1", "mass_kg": 2.0, "joint_axis_b": (1.0, 0.0, 0.0),
         "center_of_mass_b_m": (0.8, 0.1, 0.0), "inertia_kg_m2": (0.01, 0, 0, 0, 0.1, 0, 0, 0, 0.1),
         "initial_extension_m": 0.2, "moves": ((30.0, 1.1),), "max_speed_m_s": 0.05, "max_acceleration_m_s2": 0.005,
         "drive_frequency_hz": 0.1, "drive_damping_ratio": 1.0})},
    "spring_latch": {"kind": "hinged", "parts": (
        {"name": "wing", "mass_kg": 6.0, "joint_position_b_m": (0.5, 0.0, 0.0), "joint_axis_b": (0.0, 1.0, 0.0),
         "center_of_mass_b_m": (1.5, 0.0, 0.0), "inertia_kg_m2": (0.1, 0, 0, 0, 2.0, 0, 0, 0, 2.1),
         "initial_angle_deg": 90.0, "moves": ((10.0, 0.0),), "drive": "spring", "drive_frequency_hz": 0.02,
         "drive_damping_ratio": 0.3, "latch_frequency_hz": 0.3, "latch_damping_ratio": 0.05},)},
}
#: ATT-21: two booms on one body, one with a motor and one that a spring pushes out and a latch holds.
TWO_BOOMS = {"kind": "sliding", "parts": (
    {"name": "driven", "mass_kg": 5.0, "joint_axis_b": (0.0, 0.8, 0.6), "center_of_mass_b_m": (0.1, 0.5, 0.4),
     "inertia_kg_m2": (0.3, 0, 0, 0, 0.1, 0, 0, 0, 0.2), "initial_extension_m": 0.1, "moves": ((15.0, 1.3), (120.0, 0.4)),
     "max_speed_m_s": 0.03, "max_acceleration_m_s2": 0.002, "drive_frequency_hz": 0.2, "drive_damping_ratio": 0.7},
    {"name": "sprung", "mass_kg": 3.0, "joint_axis_b": (-0.6, 0.0, -0.8), "center_of_mass_b_m": (-0.3, 0.1, -0.5),
     "inertia_kg_m2": (0.2, 0, 0, 0, 0.25, 0, 0, 0, 0.1), "initial_extension_m": 0.0, "moves": ((30.0, 0.8),), "drive": "spring",
     "drive_frequency_hz": 0.03, "drive_damping_ratio": 0.4, "latch_frequency_hz": 0.25, "latch_damping_ratio": 0.06})}
TUMBLE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "hub_mass_kg": 80.0,
          "hub_inertia_kg_m2": BOX_INERTIA, "hub_center_of_mass_b_m": (0.05, -0.03, 0.08), "sigma0": (0.1, -0.2, 0.3),
          "omega0_rad_s": (0.010, -0.022, 0.015), "seconds": 300.0, "step_s": 0.1, "output_s": 5.0}

#: ATT-08 to ATT-11: a turn to a fixed attitude under control. The control laws are the published ones: Schaub and
#: Junkins, "Analytical Mechanics of Space Systems", 8.4 (MRP feedback with wheels) and 8.8 (CMGs).
PYRAMID = tuple((c, s, 0.7071067811865476) for c, s in ((0.7071067811865476, 0.0), (0.0, 0.7071067811865476),
                                                        (-0.7071067811865476, 0.0), (0.0, -0.7071067811865476)))
CONTROL = {"mass_kg": 100.0, "inertia_kg_m2": BOX_INERTIA, "sigma0": (0.1, -0.2, 0.3), "omega0_rad_s": (0.004, -0.006, 0.005),
           "target_sigma": (0.0, 0.1, 0.0), "K": 1.5, "P": 9.0, "step_s": 0.1, "seconds": 300.0, "output_s": 5.0}
CONTROLLED = {
    "wheels": {"wheels": [{"axis": axis, "inertia": 0.008, "speed_rpm": speed, "most_torque": 0.2} for axis, speed
                          in zip(PYRAMID, (500.0, -300.0, 200.0, 100.0), strict=True)]},
    "wheels_limited": {"wheels": [{"axis": axis, "inertia": 0.008, "speed_rpm": 0.0, "most_torque": 0.03} for axis in PYRAMID]},
    "wheels_integral": {"wheels": [{"axis": axis, "inertia": 0.008, "speed_rpm": 0.0, "most_torque": 0.2} for axis in PYRAMID],
                        "Ki": 0.02, "integral_limit": 0.1},
    "cmg": {"cmgs": [{"gimbal": (x, y, z), "spin": (-y * 2 ** 0.5, x * 2 ** 0.5, 0.0), "wheel_inertia": 0.01,
                      "gimbal_inertia": 0.01, "speed_rpm": 3000.0} for x, y, z in PYRAMID], "step_s": 0.01, "seconds": 60.0},
}

#: ATT-12: the swing of a long spacecraft that the gravity gradient holds, and ATT-13: the same with a fast turn.
GRADIENT = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 100.0,
            "inertia_kg_m2": (100.0, 0.0, 0.0, 0.0, 90.0, 0.0, 0.0, 0.0, 10.0), "seconds": 12000.0, "output_s": 300.0,
            "step_s": 5.0, "cases": {"swing": ((0.05, 0.3, 0.2), (0.0, 0.0011, 0.0)),
                                     "tumble": ((0.4, -0.1, 0.1), (0.002, -0.004, 0.01))}}
#: ATT-14: a spin about the axis of the largest inertia, turned to a fixed direction, and ATT-15: one wheel with a bias
#: momentum. The laws are on docs/models (after Wertz, 1978, and Sidi, 1997).
SPIN = {"mass_kg": 100.0, "inertia_kg_m2": (20.0, 0, 0, 0, 22.0, 0, 0, 0, 35.0), "sigma0": (0.1, -0.05, 0.2),
        "omega0_rad_s": (0.02, -0.03, 0.2), "spin_rate_rpm": 5.0, "target_n": (0.0, 0.0, 1.0), "precession_s": 400.0,
        "nutation_s": 60.0, "spin_s": 200.0, "most_torque": 0.0, "step_s": 0.1, "seconds": 900.0, "output_s": 30.0}
#: ATT-16: the B-dot detumble with three rods.
DETUMBLE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 12.0,
            "inertia_kg_m2": (0.10, 0, 0, 0, 0.13, 0, 0, 0, 0.08), "omega0_rad_s": (0.08, -0.10, 0.06), "gain": 4e-4,
            "most_dipole_a_m2": 0.1, "step_s": 1.0, "seconds": 6000.0, "output_s": 100.0, "field_step_s": 30.0}
#: ATT-17: where the pointing modes point.
GUIDANCE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "start_s": 1200.0,
            "seconds": 6000.0, "step_s": 300.0, "station": (52.0, 13.0, 50.0)}
#: ATT-18: the forces and torques of the air and the sunlight on flat faces, at a fixed attitude; ATT-19: the torque
#: of a magnetic moment in the Earth's field.
FACES = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (-6778.137, 0.0, 0.0), "v_km_s": (0.0, -4.668322, -6.083876),
         "mass_kg": 100.0, "sigma": (0.2, -0.3, 0.1), "center_of_mass_b_m": (0.05, -0.02, 0.1),
         "dipole_a_m2": (1.0, -2.0, 0.5), "seconds": 2400.0, "step_s": 200.0, "sunlight_n_m2": 1361.0 / 299792458.0,
         "faces": tuple({"area_m2": area, "normal_b": normal, "location_b": tuple(0.6 * x + 0.1 for x in normal),
                         "drag_coeff": 2.2, "specular_coeff": spec, "diffuse_coeff": diff}
                        for area, normal, spec, diff in ((1.0, (1.0, 0.0, 0.0), 0.3, 0.1), (1.2, (-1.0, 0.0, 0.0), 0.2, 0.3),
                                                         (0.8, (0.0, 1.0, 0.0), 0.0, 0.5), (1.5, (0.0, -1.0, 0.0), 0.6, 0.1),
                                                         (2.0, (0.0, 0.0, 1.0), 0.1, 0.1), (0.7, (0.0, 0.0, -1.0), 0.0, 0.0),
                                                         (1.0, (0.6, 0.0, 0.8), 0.25, 0.25)))}
BIAS = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 0.0, 0.0), "v_km_s": (0.0, 5.3358654138, 5.3358654138),
        "orbit_rate_rad_s": 1.078007605030e-03, "mass_kg": 100.0, "inertia_kg_m2": (12.0, 0, 0, 0, 15.0, 0, 0, 0, 10.0),
        "wheel_axis": (0.0, 1.0, 0.0), "wheel_inertia": 9.56e-3, "wheel_speed_rpm": 4000.0, "pitch_time_s": 60.0,
        "tilt_deg": (1.0, 20.0, -1.5), "step_s": 0.2, "seconds": 1800.0, "output_s": 60.0}

#: SEN-01: samples of each axis of a noisy sensor, and the chance [-] that a right sensor fails one check.
NOISE = {"samples": 3000, "chance": 1e-5, "levels": tuple(k / 10 for k in range(1, 10))}

#: ATT-22 and SEN-06: a spacecraft that turns at a fixed rate, with solar arrays that follow the Sun and star trackers
#: that the Sun, the Earth and the Moon blind (half-angles from the limb [deg]; the air [km] on top of the Earth).
SWEEP = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "sigma": (0.2, -0.3, 0.1),
         "omega_deg_s": (0.02, 0.1, 0.05), "seconds": 9000.0, "start_s": 1200.0, "step_s": 120.0,
         "arrays": {"one": {"drive": "sun_tracking", "deploy_direction_b": (1.0, 0.0, 0.0), "normal_b": (0.0, 0.6, 0.8),
                            "drive_initial_angle_deg": 50.0},
                    "two": {"drive": "sun_tracking_two_axis", "deploy_direction_b": (-1.0, 0.0, 0.0), "normal_b": (0.0, 0.0, 1.0),
                            "drive_initial_angle_deg": -30.0, "drive_initial_elevation_deg": 10.0}},
         "trackers": {"first": {"boresight": (0.0, -1.0, 0.0), "exclusion_sun_deg": 35.0, "exclusion_earth_deg": 20.0,
                                "exclusion_moon_deg": 30.0, "earth_atmosphere_km": 100.0},
                      "second": {"boresight": (-0.48, -0.36, -0.8), "exclusion_sun_deg": 25.0, "exclusion_earth_deg": 10.0,
                                 "exclusion_moon_deg": 25.0},
                      "third": {"boresight": (0.36, 0.8, 0.48), "exclusion_sun_deg": 40.0, "exclusion_earth_deg": 5.0,
                                "exclusion_moon_deg": 20.0}}}
#: SEN-07: an error that changes each step by a normal draw and is held within a bound of this many steps, and how many
#: steps lie between two samples, so that one tells nothing about the next.
WALK = {"bound_over_step": 2.0, "levels": tuple(k / 10.0 for k in range(1, 10)), "chains": 200000, "steps": 100, "apart": 12,
        "attitude_step_deg": 0.01, "rate_step_deg_s": 0.001, "sun_step_deg": 0.02, "position_step_m": 10.0,
        "velocity_step_m_s": 0.1}
#: CTL-01: the filters of a designed controller [kind, settings] at a step of 0.1 s.
FILTERS = {"low_pass": {"kind": "low_pass", "frequency_hz": 1.0},
           "low_pass_2": {"kind": "low_pass_2", "frequency_hz": 1.5, "damping": 0.6},
           "notch": {"kind": "notch", "frequency_hz": 2.0, "damping": 0.2, "depth": 0.05},
           "lead": {"kind": "lead_lag", "frequency_hz": 0.3, "pole_hz": 2.0},
           "lag": {"kind": "lead_lag", "frequency_hz": 1.0, "pole_hz": 0.2}}
#: CTL-02: loops about three axes of a rigid body, sampled at step_s.
LOOPS = {"pd": {"kp": (1.0, 2.0, 0.5), "kd": (8.0, 12.0, 5.0), "ki": (0.0, 0.0, 0.0), "filters": (), "step_s": 0.1},
         "pid_filtered": {"kp": (1.0, 2.0, 0.5), "kd": (8.0, 12.0, 5.0), "ki": (0.02, 0.05, 0.01),
                          "filters": ("low_pass_2", "notch"), "step_s": 0.1},
         "slow_step": {"kp": (1.0, 2.0, 0.5), "kd": (8.0, 12.0, 5.0), "ki": (0.0, 0.0, 0.0), "filters": ("low_pass",),
                       "step_s": 0.3}}
LOOP_INERTIA = (10.0, 15.0, 6.0)  # [kg m^2]
#: CTL-05: loops that couple the axes of a body: gains as a matrix (angles, rates, integrals of the angles), and a law
#: with states (angles and rates in, torques out) as continuous and as sampled matrices.
COUPLED_INERTIA = (10.0, 0.5, -0.3, 0.5, 15.0, 0.4, -0.3, 0.4, 6.0)  # [kg m^2]
COUPLED_LOOPS = {
    "gain_matrix": {"step_s": 0.1, "matrix": ((1.0, 0.1, 0.0, 8.0, 0.5, 0.0), (-0.1, 2.0, 0.2, 0.0, 12.0, 0.6),
                                              (0.05, 0.0, 0.5, 0.3, 0.0, 5.0))},
    "gain_matrix_integral": {"step_s": 0.1, "matrix": (
        (1.0, 0.1, 0.0, 8.0, 0.5, 0.0, 0.02, 0.0, 0.001), (-0.1, 2.0, 0.2, 0.0, 12.0, 0.6, 0.0, 0.05, 0.0),
        (0.05, 0.0, 0.5, 0.3, 0.0, 5.0, 0.0, 0.002, 0.01))},
    "states": {"step_s": 0.1, "a": ((-6.0, 0.5, 0.0, 0.0), (0.0, -8.0, 0.3, 0.0), (0.0, 0.0, -5.0, 0.0), (0.0, 0.0, 0.0, -0.02)),
               "b": ((6.0, 0.0, 0.0, 48.0, 0.0, 0.0), (0.0, 16.0, 0.0, 0.0, 96.0, 0.0), (0.0, 0.0, 2.5, 0.0, 0.0, 25.0),
                     (0.02, 0.0, 0.0, 0.0, 0.0, 0.0)),
               "c": ((1.0, 0.0, 0.0, 0.5), (0.0, 1.0, 0.1, 0.0), (0.0, 0.0, 1.0, 0.0)),
               "d": ((0.0, 0.0, 0.0, 0.5, 0.0, 0.0), (0.0, 0.1, 0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0, 0.0, 0.2))}}
COUPLED_LOOPS["sampled_states"] = {**COUPLED_LOOPS["states"], "step_s": 0.2, "method": "zoh"}
#: CTL-03: K and P of the MRP feedback of a run, whose margins the app finds in the time domain.
MARGIN_RUN = {"K": 4.0, "P": 10.0, "inertia_kg_m2": 10.0, "step_s": 0.5}
#: CTL-04: a wheel with an imbalance on a free body.
IMBALANCE = {"mass_kg": 60.0, "inertia_kg_m2": (8.0, 0.4, 0, 0.4, 10.0, 0, 0, 0, 6.0), "wheel_position_m": (0.3, -0.1, 0.2),
             "wheel_axis": (0.0, 0.6, 0.8), "wheel_mass_kg": 2.0, "static_kg_m": 2e-6, "dynamic_kg_m2": 1.5e-7, "speed_rpm": 3000.0}

#: LNK-02: link budgets (power [W], frequency [Hz], gains [dBi], range [m], noise [K], rate [bit/s]).
BUDGETS = tuple({"power_w": p, "frequency_hz": f, "tx_gain_dbi": gt, "rx_gain_dbi": gr, "range_m": r, "noise_k": t,
                 "rate_bps": b} for p, f, gt, gr, r, t, b in (
                     (2.0, 2.2e9, 3.0, 35.0, 1.5e6, 150.0, 2e6), (5.0, 8.2e9, 15.0, 45.0, 6e5, 120.0, 1.5e8),
                     (20.0, 1.2e10, 32.0, 40.0, 3.9e7, 200.0, 3e7), (1.0, 4.35e8, 0.0, 14.0, 2.4e6, 400.0, 9600.0)))
#: LNK-03: gases on a slant path: frequencies [GHz], elevations [deg], and the air at the ground [hPa, K, g/m^3].
GASES = {"frequencies_ghz": (2.2, 8.4, 12.0, 22.2, 26.0, 38.5, 75.0, 94.0), "elevations_deg": (5.0, 10.0, 30.0, 90.0),
         "air": ((1013.25, 288.15, 7.5), (1000.0, 303.15, 20.0), (850.0, 268.15, 2.0))}
#: LNK-04: a link between two spacecraft: the range, the change of the frequency and when the Earth is between them.
CROSSLINK = {"epoch_utc": "2026-03-01T00:00:00", "first": (LEO_R_KM, LEO_V_KM_S),
             "second": ((0.0, 26560.0, 0.0), (-2.2, 0.0, 3.1)), "frequency_hz": 2.2e9, "seconds": 43200.0, "step_s": 600.0}
#: LNK-05: the Sun behind a geostationary satellite, as two stations see it.
OUTAGE = {"epoch_utc": "2026-02-20T00:00:00", "days": 30.0, "longitude_deg": 19.2, "angle_deg": 1.0,
          "stations": {"berlin": (52.52, 13.4, 40.0), "nairobi": (-1.29, 36.82, 1795.0)}}
#: COV-01: places that see one spacecraft above an elevation (the centres of cells of 30 deg).
COVERAGE = {"tle": TLES["low"][:2], "epoch_utc": "2026-03-01T12:00:00", "days": 5.0, "elevation_deg": 10.0,
            "cell_deg": 30.0, "places": tuple((lat, -180.0 + (k + 0.5) * 360.0 / count) for lat, count in
                                              ((-75.0, 3), (-45.0, 8), (-15.0, 12), (15.0, 12), (45.0, 8), (75.0, 3))
                                              for k in range(count))}
#: COV-02: what payloads see from an orbit that crosses the equator at about 14:00, on a spacecraft that points
#: its z axis to the centre of the Earth. The directions are in its own axes: x along the flight, y to its right.
PAYLOAD_COVERAGE = {
    "tle": (TLES["low"][0], "2 99001  97.6000  15.0000 0012000 120.3000 239.9000 15.05000000    13"),
    "epoch_utc": "2026-03-01T12:00:00", "days": 10.0, "cell_deg": 10.0, "region": (20.0, 60.0, 0.0, 60.0),
    "places": tuple((lat, (k + 0.5) * 60.0 / count) for lat, count in ((25.0, 5), (35.0, 5), (45.0, 4), (55.0, 3)) for k in range(count)),
    "elevation_deg": 5.0,
    "payloads": {
        "line camera": {"pixels": (8000, 1), "pitch_um": 20.0, "focal_mm": 500.0, "look": (0.0, 0.2, 1.0), "along": (1.0, 0.0, 0.0),
                        "sun_deg": 15.0},
        "picture camera": {"pixels": (3000, 2000), "pitch_um": 20.0, "focal_mm": 150.0, "look": (0.3, -0.4, 1.0), "along": (1.0, 0.4, 0.0)},
        "radar": {"frequency_ghz": 9.65, "length_m": 1.2, "height_m": 0.3, "look": (0.0, 0.7, 1.0), "along": (1.0, 0.0, 0.0)},
        "receiver": {"beam_deg": 70.0, "look": (0.5, 0.3, 1.0), "along": (1.0, 0.0, 0.0), "elevation_deg": 12.0}}}
#: PWR-01: a panel that faces the Sun, a constant load and a battery.
ENERGY = {"tle": (TLES["low"][0], "2 99001  97.6000 342.0000 0012000 120.3000 239.9000 15.05000000    16"),
          "epoch_utc": "2026-03-01T12:00:00", "hours": 12.0, "area_m2": 0.5, "efficiency": 0.28,
          "load_w": 95.0, "battery_wh": 200.0, "initial": 0.7, "flux_w_m2": 1361.0}

#: THM-01: four boxes far from each other, with each kind of coupling between them. The sunlight is a half sine per orbit.
NETWORK = {
    "period_s": 5700.0, "seconds": 22800.0, "sample_s": 600.0, "start_k": 290.0, "flux_w_m2": 1361.0, "infrared_w_m2": 120.0,
    "boxes": {"bus": {"edge_m": 0.5, "capacity_j_k": 9000.0, "absorptance": 0.25, "emissivity": 0.6, "power_w": 90.0},
              "radiator": {"edge_m": 0.3, "capacity_j_k": 2500.0, "absorptance": 0.10, "emissivity": 0.85, "power_w": 0.0},
              "battery": {"edge_m": 0.1, "capacity_j_k": 1800.0, "absorptance": 0.30, "emissivity": 0.3, "power_w": 2.0},
              "tank": {"edge_m": 0.2, "mass_kg": 6.0, "cp_table": ((-100.0, 600.0), (100.0, 1200.0)), "absorptance": 0.4,
                       "emissivity": 0.5, "power_w": 0.0}},
    "value": ("bus", "battery", 0.3), "contact": ("bus", "radiator", 0.004, 200.0),
    "material": {"ends": ("bus", "tank"), "length_m": 0.2, "section_m2": 0.002, "table": ((-100.0, 100.0), (100.0, 180.0))},
    "pipe": {"ends": ("tank", "radiator"), "on_w_k": 4.0, "off_w_k": 0.02, "range_c": (-15.0, 90.0)},
    "link": ("battery", "tank", 0.01), "heater": {"node": "battery", "power_w": 30.0, "on_c": 5.0, "off_c": 12.0}}
#: THM-08: boxes with one specific heat and a first temperature each; one in a blanket of foils, one with a larger
#: radiator; heaters with a duty and a sensor elsewhere, with a stuck thermostat and a backup, and switched off.
CONTROLS = {
    "period_s": 5700.0, "seconds": 22800.0, "sample_s": 600.0, "flux_w_m2": 1361.0, "infrared_w_m2": 90.0,
    "boxes": {"bus": {"edge_m": 0.5, "mass_kg": 10.0, "cp": 900.0, "start_c": 12.0, "absorptance": 0.35, "emissivity": 0.8,
                      "blanket": 0.03, "power_w": 15.0},
              "radiator": {"edge_m": 0.2, "mass_kg": 3.0, "cp": 880.0, "start_c": -5.0, "absorptance": 0.12, "emissivity": 0.85,
                           "area_scale": 1.5, "power_w": 20.0},
              "battery": {"edge_m": 0.15, "mass_kg": 2.0, "cp": 1050.0, "start_c": 20.0, "absorptance": 0.3, "emissivity": 0.4,
                          "power_w": 0.0}},
    "rod": ("bus", "radiator", {"conductivity_w_m_k": 167.0, "length_m": 0.25, "section_m2": 3e-3}),
    "value": ("bus", "battery", 0.2),
    "heaters": {"elsewhere": {"node": "radiator", "sensor": "bus", "power_w": 400.0, "duty": 0.35, "on_c": 8.0, "off_c": 11.0},
                "stuck": {"node": "battery", "power_w": 40.0, "on_c": 0.0, "off_c": 3.0, "backup_c": (15.0, 22.0)},
                "unused": {"node": "bus", "power_w": 500.0, "on_c": 50.0, "off_c": 60.0, "enabled": False}}}
#: THM-02: a hollow box of aluminium sheet, with the Sun on one side.
SHELL = {"edges_m": (0.4, 0.3, 0.3), "thickness_m": 0.002, "conductivity_w_m_k": 167.0, "density_kg_m3": 2700.0,
         "specific_heat_j_kg_k": 896.0, "absorptance": 0.3, "emissivity": 0.8, "flux_w_m2": 1361.0, "element_m": 0.05,
         "fine_m": 0.0125, "start_k": 290.0, "seconds": 3000.0}
#: THM-03: pairs of plates of 10 mm that see each other whole: the edges [m], the place [m] and the turn [deg, about x].
PLATES = {"parallel": ((1.0, 1.0), (1.0, 1.0), (0.0, 0.0, 1.0), 0.0), "shifted": ((1.0, 0.6), (0.5, 0.5), (0.4, 0.3, 0.7), 0.0),
          "upright": ((1.0, 1.0), (1.0, 0.8), (0.0, 0.6, 0.5), -90.0), "tilted": ((0.8, 1.0), (0.6, 0.6), (0.1, 0.3, 0.8), 35.0)}
#: THM-04: two grey plates face to face in the dark, one of them heated.
EXCHANGE = {"edge_m": 1.0, "thickness_m": 0.01, "gap_m": 0.5, "emissivity": 0.7, "power_w": 400.0, "elements": 10}
#: THM-05: a small plate beside a sphere: the distance from the center in radii, and the angles to it [deg].
SPHERE = {"distances": (1.06, 1.3, 3.0, 6.6), "angles_deg": (0.0, 20.0, 45.0, 70.0, 90.0, 110.0, 130.0)}
#: THM-06: the angle of the Sun to the plane of an orbit over a year, and the dates of its extremes.
BETA = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "days": 365.25}
#: STA-01: two outcomes of twenty runs, with equal values, and the questions put to them.
STATISTICS = {"first": (1.2, 3.4, 2.2, 5.9, 2.2, 7.1, 0.4, 3.3, 8.8, 6.5, 4.1, 2.9, 3.4, 9.7, 1.1, 0.2, 5.5, 6.1, 4.9, 7.7),
              "second": (2.1, 3.0, 2.9, 4.4, 1.9, 9.1, 0.9, 2.0, 30.5, 7.7, 2.0, 4.1, 3.3, 41.0, 0.3, 0.3, 4.8, 8.0, 3.9, 12.2),
              "percents": (0.0, 1.0, 5.0, 12.5, 50.0, 84.13, 95.0, 99.0, 100.0),
              "counts": ((0, 20), (1, 20), (7, 50), (3, 300), (0, 1000), (999, 1000)), "confidences": (0.5, 0.9, 0.95, 0.997),
              "shows": ((0.01, 0.95, 0), (0.05, 0.9, 2), (0.0027, 0.9, 1), (0.1, 0.99, 5))}
#: OPS-01: when a camera can see twelve cities in 36 hours, with the Sun at least 10 deg high there; OPS-02: how many
#: pictures of 20 s, 10 s apart or more, can be taken of them.
CITIES = (("rotterdam", 51.92, 4.48, 1), ("munich", 48.14, 11.58, 2), ("lyon", 45.76, 4.84, 3), ("prague", 50.08, 14.44, 1),
          ("milan", 45.46, 9.19, 2), ("vienna", 48.21, 16.37, 3), ("zurich", 47.37, 8.54, 1), ("hamburg", 53.55, 9.99, 2),
          ("krakow", 50.06, 19.94, 3), ("turin", 45.07, 7.69, 1), ("leipzig", 51.34, 12.37, 2), ("graz", 47.07, 15.44, 3))
OPERATIONS = {"epoch_utc": "2030-01-01T08:30:00", "days": 1.5, "cities": CITIES, "off_nadir_deg": 45.0,
              "sun_elevation_deg": 10.0, "picture_s": 20.0, "apart_s": 10.0,
              "elements": {"axis_km": 6928.0, "inclination_deg": 97.59, "node_deg": 251.0}}
#: SHP-01: parts of each shape, solid or hollow: mass [kg], size [m], place [m] and turn [deg, roll, pitch, yaw].
PARTS = {"bus": ("box", False, 40.0, {"x": 0.6, "y": 0.5, "z": 0.8}, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
         "tank": ("sphere", True, 4.0, {"diameter": 0.4}, (0.1, -0.05, 0.7), (0.0, 0.0, 0.0)),
         "ball": ("sphere", False, 2.0, {"diameter": 0.15}, (0.5, 0.3, 0.2), (0.0, 0.0, 0.0)),
         "drum": ("cylinder", False, 6.0, {"diameter": 0.3, "height": 0.5}, (-0.6, 0.1, 0.1), (20.0, 70.0, -30.0)),
         "tube": ("cylinder", True, 3.0, {"diameter": 0.1, "height": 0.9}, (0.0, 0.7, 0.1), (80.0, 10.0, 40.0)),
         "cone": ("cone", False, 1.5, {"base_diameter": 0.4, "height": 0.3}, (0.2, -0.6, 0.0), (90.0, 0.0, 15.0)),
         "mast": ("prism", False, 2.5, {"width_across_flats": 0.12, "height": 0.7}, (0.0, 0.0, -0.9), (5.0, -12.0, 33.0)),
         "wing": ("panel", False, 5.0, {"width": 0.5, "length": 1.6, "thickness": 0.02}, (0.0, 1.9, 0.0), (0.0, 25.0, 3.0))}
#: SHP-03: parts in groups, one group in the other, on a joint that is turned: groups and parts as in SHP-01, a part also
#: with its number of sides and its group.
GROUPS = {
    "groups": {"deck": ((0.3, 0.1, 0.5), (10.0, -20.0, 30.0), ""), "boom": ((0.2, 0.0, 0.4), (0.0, 50.0, -15.0), "deck")},
    "parts": {"body": ("box", True, 30.0, {"x": 0.6, "y": 0.5, "z": 0.8}, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0, ""),
              "plate": ("panel", False, 3.0, {"width": 0.4, "length": 0.5, "thickness": 0.03}, (0.1, 0.0, 0.0), (0.0, 15.0, 0.0), 0, "deck"),
              "hexagon": ("prism", False, 4.0, {"width_across_flats": 0.3, "height": 0.6}, (0.0, 0.2, 0.1), (5.0, 0.0, 40.0), 6, "deck"),
              "stick": ("prism", False, 1.5, {"width_across_flats": 0.08, "height": 1.2}, (0.0, 0.0, 0.6), (0.0, 0.0, 10.0), 12, "boom"),
              "tip": ("sphere", False, 2.0, {"diameter": 0.2}, (0.0, 0.0, 1.3), (0.0, 0.0, 0.0), 0, "boom"),
              "drawn": ("sphere", False, 50.0, {"diameter": 0.4}, (2.0, 0.0, 0.0), (0.0, 0.0, 0.0), 0, "boom")},
    "left_out": ("drawn",), "joint": {"groups": ("deck",), "origin_b_m": (0.3, 0.0, 0.4), "axis_b": (0.6, 0.8, 0.0), "angle_deg": 35.0}}
#: SHP-02: rays from a place beside the parts, the part of a cone of view that they hide, and the shadow of the Sun on
#: the top of the bus.
VIEW = {"place_m": (0.0, 0.2, 1.6), "toward": (0.0, 0.3, -1.0), "half_angle_deg": 50.0, "rays": 400, "seed": 7,
        "sun": (0.3, 0.2, 0.8)}
#: FIL-01 and FIL-02: states [km, km/s] and attitudes (MRP) each 60 s for the files; FIL-03: the run whose packets are read.
FILES = {"epoch_utc": "2026-03-01T01:02:03.456789", "step_s": 60.0, "name": "SAT-1", "id": "2026-001A",
         "r_km": ((7000.123456789, -12.5, 0.001), (6985.1, 440.25, 30.5), (6940.7, 890.875, 61.25), (6867.3, 1337.0, 91.5)),
         "v_km_s": ((0.001234567, 7.5, 0.5), (-0.49, 7.48, 0.499), (-0.98, 7.43, 0.495), (-1.46, 7.34, 0.489)),
         "sigma": ((0.1, -0.2, 0.3), (0.12, -0.2, 0.28), (0.15, -0.21, 0.25), (0.9, 0.05, -0.02)),
         "mass_kg": 123.5, "drag": (2.5, 2.2), "srp": (3.5, 1.3), "tle": TLES["low"][:2]}
#: ORB-30: orbits whose track repeats [revolutions, nodal days, inclination or None for Sun-synchronous]: those of
#: Sentinel-2, Landsat 8, Envisat and Jason-3; and the frozen eccentricity at the height and inclination of four missions.
DESIGNS = {"repeat": ((143, 10, None), (233, 16, None), (501, 35, None), (127, 10, 66.04)),
           "frozen": ((786.0, 98.6), (705.0, 98.2), (1336.0, 66.04), (500.0, 40.0))}
#: ORB-31: orbits that decay: state [km, km/s], drag area times coefficient over mass [m2/kg], and the air.
DECAYS = {"circular": {"epoch_utc": "2026-03-01T00:00:00", "r_km": (6678.137, 0.0, 0.0), "v_km_s": (0.0, 4.798, 6.054),
                       "area_m2_kg": 0.03, "air": "exponential"},
          "eccentric": {"epoch_utc": "2026-03-01T00:00:00", "r_km": (6608.137, 0.0, 0.0), "v_km_s": (0.0, 6.9, 3.92),
                        "area_m2_kg": 0.03, "air": "exponential"},
          "observed_sun": {"epoch_utc": "2022-01-15T00:00:00", "r_km": (6698.137, 0.0, 0.0), "v_km_s": (0.0, 0.94, 7.656),
                           "area_m2_kg": 0.02, "air": "nrlmsise00"}}
#: The density [kg/m3] at a height [m], and the height [m] over which it falls by e.
AIR = {"density": 2.0e-11, "height_m": 300e3, "scale_m": 45e3}
#: ORB-32: what measures an orbit: one standard deviation of the range and of its bias [m], the range rate [m/s], two
#: angles [deg] or a satellite navigation receiver [m], each minute for a day; then six hours without.
KNOWLEDGE = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (6928.0, 0.0, 0.0), "v_km_s": (0.0, 2.6, 7.13),
             "tracked_s": 86400.0, "seconds": 108000.0, "step_s": 60.0, "position_m": 1000.0, "velocity_m_s": 1.0,
             "stations": (("svalbard", 78.23, 15.39, 450.0), ("santiago", -33.15, -70.67, 730.0), ("perth", -31.8, 115.89, 20.0)),
             "lowest_deg": 10.0,
             "tracking": {"range and rate": {"range_m": 10.0, "range_bias_m": 5.0, "range_rate_m_s": 0.001},
                          "angles": {"angle_deg": 0.05}, "gnss": {"gnss_m": 5.0}}}
#: ORB-33: two lines that the app finds again from a path of SGP4.
REFOUND = {"tle": "low", "seconds": 129600.0, "step_s": 300.0}
#: ORB-35: an orbit of Eros by its shape, of constant density; GM [m3/s2].
EROS = {"epoch_utc": "2030-01-01T00:00:00", "r_km": (30.0, 0.0, 2.0), "v_km_s": (0.0, -0.0035, 0.0012), "gm_m3_s2": 446300.0,
        "seconds": 21600.0, "step_s": 600.0}
#: ORB-34: the path of an eccentric orbit by Kepler's equation, for each integrator.
KEPLER = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 0.0, 0.0), "v_km_s": (0.0, 5.6, 6.3), "seconds": 21600.0,
          "step_s": 600.0}
#: ORB-22: planar periodic orbits about a libration point: their amplitude in units of the primaries' distance.
LYAPUNOVS = {"sun_earth L1": (1.0e-3,), "sun_earth L2": (1.0e-3,), "earth_moon L1": (0.02,), "earth_moon L2": (0.02,)}
#: ENV-07: heights [km] in the US Standard Atmosphere 1976.
STANDARD_KM = (0.0, 5.0, 20.0, 35.0, 50.0, 65.0, 80.0, 85.0)
#: REE-01: parts that fall from 78 km without melting: mass [kg] and whole surface [m2].
FALLS = {"light_panel": (0.5, 0.5), "box": (20.0, 1.5), "dense_wheel": (8.0, 0.12)}
#: SKP-01: a year over 10 deg east, held by the app, and left alone in Orekit; SKP-02: 14 days at 400 km against drag.
#: The orbit of SKP-02 starts with the mean axis that the app holds at that altitude.
GEO_YEAR = {"epoch_utc": "2030-01-01T00:00:00", "longitude_deg": 10.0, "days": 365.0, "fit_days": 20.0}
HOLD = {"epoch_utc": "2022-01-15T00:00:00", "altitude_km": 400.0, "axis_km": 6784.4,
        "inclination_deg": 97.03, "node_deg": 30.0, "days": 14.0,
        "mass_kg": 120.0, "drag_coeff": 2.2, "area_m2": 1.5}
#: FIL-05: the coil of a torque rod and the winding of a wheel motor, driven by steps of voltage [V] of 1 ms.
CIRCUITS = {"coil": {"ohm": 30.0, "henry": 0.012, "volts": (14.0, 14.0, -7.0, 0.0, 20.0)},
            "motor": {"ohm": 2.5, "henry": 0.0008, "ke": 0.03, "rad_s": 150.0, "volts": (10.0, 10.0, 2.0, 12.0, -3.0)},
            "period_s": 0.001}
#: PNT-01: probabilities, and lengths of a window in periods of a sinusoid.
POINTING = {"probabilities": (0.6827, 0.9, 0.95, 0.9973), "windows": (0.1, 0.3, 0.5, 0.8, 1.0, 1.3, 2.5)}
#: ATT-20: an attitude timeline: when an entry starts [s], the body axis that points at a target, and the one that comes
#: as near as it can to a second target. Each entry is checked from 900 s after its start until the next.
TIMELINE = (
    (0.0, (0.0, 0.0, 1.0), "sun", (1.0, 0.0, 0.0), "nadir"), (1500.0, (1.0, 0.0, 0.0), "velocity", (0.0, 0.0, 1.0), "orbit_normal"),
    (3000.0, (0.0, 1.0, 1.0), "nadir", (1.0, 0.0, 0.0), "velocity"),
    (4500.0, (0.0, 0.0, -1.0), "inertial", (0.0, 1.0, 0.0), "sun"))
TIMELINE_INERTIAL = (0.3, -0.5, 0.8)
#: SOL-01: two burns along the velocity, half an orbit apart, whose sizes are solved for.
TRANSFER = {"epoch_utc": "2026-03-01T00:00:00", "r_km": (7000.0, 0.0, 0.0), "v_km_s": (0.0, 7.546053290107541, 0.0),
            "first_coast_s": 1000.0, "between_s": 3100.0, "guess_m_s": (100.0, 100.0), "apoapsis_km": 7500.0,
            "axis_km": 7480.0}
#: ORB-36: air of one density, and sunlight, with coefficients that are not the app's first ones.
PUSHES = {"epoch_utc": "2026-03-01T00:00:00", "r_km": LEO_R_KM, "v_km_s": LEO_V_KM_S, "mass_kg": 100.0, "density_kg_m3": 2e-12,
          "drag_coeff": 1.7, "drag_area_m2": 2.0, "srp_coeff": 1.6, "srp_area_m2": 3.0, "hours": 24.0}
#: CON-01: a cube that falls on flat ground of the Moon and bounces. MuJoCo's spring does not give way under the weight
#: alone, as SciPy's does, so the ground is stiff here.
BOUNCE = {"mass_kg": 50.0, "edge_m": 0.5, "gravity_m_s2": 1.62, "fall_m": 0.2, "down_m_s": 0.1, "stiffness_n_m": 5.0e6,
          "restitution": 0.6, "seconds": 3.0, "sample_s": 0.02}
#: DOC-01: two cubes that are joined at their ports and tumble as one body, until the port lets go. They are far from the
#: Earth, whose pull would turn the long pair.
JOINED = {"mass_kg": (200.0, 100.0), "inertia": ((40.0, 50.0, 60.0), (20.0, 25.0, 15.0)), "apart_m": 1.5, "omega_rad_s":
          (0.02, -0.01, 0.015), "seconds": 400.0, "release_s": 200.0, "output_s": 20.0}
#: THM-07: a box in the dark whose power follows a table that repeats.
SCHEDULE = {"edge_m": 0.3, "emissivity": 0.7, "capacity_j_k": 2000.0, "power_w": 40.0, "start_k": 280.0,
            "table": ((0.0, 0.2), (600.0, 1.0), (1500.0, 0.5)), "repeat_s": 2400.0, "seconds": 9600.0, "sample_s": 300.0}
