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
