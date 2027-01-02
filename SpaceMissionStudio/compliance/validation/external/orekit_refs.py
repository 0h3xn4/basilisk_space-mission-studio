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
"""References for the external validation from Orekit (CS Group, Apache-2.0),
run through ``orekit-jpype`` (see README.md in this folder).

    python orekit_refs.py --data <folder> [--only eclipses tle ...]

``--data`` is a folder with Orekit's data: the leap seconds (``tai-utc.dat``),
the Earth orientation (``eopc04.62``), and a JPL ephemeris (``lnxp1800.424``).
Orekit has its own code for all that is calculated here; it gets only the
inputs of ``tests/validation/external_cases.py``."""

from __future__ import annotations

import argparse
import math
import os
import re
import sys
import tempfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import jdk4py
import reference_file

os.environ.setdefault("JAVA_HOME", str(jdk4py.JAVA_HOME))
import jpype  # noqa: E402
import orekit_jpype  # noqa: E402

orekit_jpype.initVM()
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))

import external_cases as cases  # noqa: E402
from java.io import File  # noqa: E402
from org.hipparchus.geometry.euclidean.threed import Vector3D  # noqa: E402
from org.hipparchus.ode.events import Action  # noqa: E402, F401
from org.hipparchus.ode.nonstiff import DormandPrince853Integrator  # noqa: E402
from org.orekit.bodies import CelestialBodyFactory, GeodeticPoint, OneAxisEllipsoid  # noqa: E402
from org.orekit.data import DataContext, DirectoryCrawler  # noqa: E402
from org.orekit.frames import FramesFactory, LOFType, TopocentricFrame  # noqa: E402
from org.orekit.orbits import CartesianOrbit, KeplerianOrbit, OrbitType, PositionAngleType  # noqa: E402
from org.orekit.propagation import SpacecraftState  # noqa: E402
from org.orekit.propagation.analytical import KeplerianPropagator  # noqa: E402
from org.orekit.propagation.events import ElevationDetector, EventsLogger  # noqa: E402
from org.orekit.propagation.events.handlers import ContinueOnEvent  # noqa: E402
from org.orekit.time import AbsoluteDate, TimeScalesFactory  # noqa: E402
from org.orekit.utils import IERSConventions, PVCoordinates  # noqa: E402

#: The GM values [m^3/s^2] and the radius [m] that the app uses (Basilisk's), so that only the methods differ.
GM_EARTH, R_EARTH, R_SUN = 3.986004360e14, 6378136.6, 6.957e8
AU = 149597870700.0  # [m]
EARTH_FLATTENING = 1.0 / 298.257223563
C_LIGHT = 299792458.0
MADE_WITH = "orekit_refs.py"
DATA = Path()  # Orekit's data folder (--data)


def version() -> str:
    from org.orekit.orbits import Orbit

    package = Orbit.class_.getPackage().getImplementationVersion()
    from importlib.metadata import version as installed

    return f"Orekit {package or installed('orekit-jpype')}"


def write(name: str, inputs, results, note: str) -> None:
    reference_file.write(name, version(), MADE_WITH, inputs, results, note)


def date(text: str) -> AbsoluteDate:
    return AbsoluteDate(text, TimeScalesFactory.getUTC())


def vector(xyz, scale: float = 1.0) -> Vector3D:
    return Vector3D(*(float(x) * scale for x in xyz))


def numbers(v) -> list[float]:
    return [v.getX(), v.getY(), v.getZ()]


def eme2000():
    return FramesFactory.getEME2000()


def itrf():
    return FramesFactory.getITRF(IERSConventions.IERS_2010, False)


def orbit(epoch: str, r_km, v_km_s, gm: float = GM_EARTH):
    return CartesianOrbit(PVCoordinates(vector(r_km, 1e3), vector(v_km_s, 1e3)), eme2000(), date(epoch), gm)


def with_sun(case) -> object:
    """A numerical propagator: the Earth as a point mass and the Sun."""
    from org.orekit.forces.gravity import ThirdBodyAttraction
    from org.orekit.propagation.numerical import NumericalPropagator

    steps = DormandPrince853Integrator(1e-3, 300.0, 1e-6, 1e-9)
    found = NumericalPropagator(steps)
    found.setOrbitType(OrbitType.CARTESIAN)
    found.addForceModel(ThirdBodyAttraction(CelestialBodyFactory.getSun()))
    found.setInitialState(SpacecraftState(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])))
    return found


def logged(propagator, detector, start, seconds: float) -> list[tuple[float, bool]]:
    """The times [s] of a detector's events and whether its function increases there."""
    log = EventsLogger()
    propagator.addEventDetector(log.monitorDetector(detector))
    propagator.propagate(start, start.shiftedBy(seconds))
    return [(e.getState().getDate().durationFrom(start), bool(e.isIncreasing())) for e in log.getLoggedEvents()]


def spans(events, seconds: float, inside_first: bool) -> list[list[float]]:
    """Times from an entry to the next exit; an entry is a falling event."""
    found, entry = [], 0.0 if inside_first else None
    for time_s, rises in events:
        if not rises:
            entry = time_s
        elif entry is not None:
            found.append([entry, time_s])
            entry = None
    return found + ([[entry, seconds]] if entry is not None else [])


def eclipses() -> None:
    """ORB-11: the whole eclipse, penumbra and umbra, with the Earth as a sphere and as an ellipsoid."""
    from org.orekit.propagation.events import EclipseDetector

    results = {}
    for shape, flattening in (("sphere", 0.0), ("ellipsoid", EARTH_FLATTENING)):
        for name, case in cases.ECLIPSES.items():
            start, seconds = date(case["epoch_utc"]), case["hours"] * 3600.0
            detector = EclipseDetector(CelestialBodyFactory.getSun(), R_SUN,
                                       OneAxisEllipsoid(R_EARTH, flattening, itrf())) \
                .withPenumbra().withMaxCheck(10.0).withThreshold(1e-4).withHandler(ContinueOnEvent())
            propagator = with_sun(case)
            results[f"{name}_{shape}"] = spans(logged(propagator, detector, start, seconds), seconds, False)
    write("orekit_eclipses", cases.ECLIPSES, results, "start and end of each eclipse, with the penumbra [s]")


def tle() -> None:
    """ORB-20: SGP4, and the turn from TEME to EME2000."""
    from org.orekit.propagation.analytical.tle import TLE, TLEPropagator

    results = {}
    for name, (line1, line2, when) in cases.TLES.items():
        pv = TLEPropagator.selectExtrapolator(TLE(line1, line2)).getPVCoordinates(date(when), eme2000())
        results[name] = [*(x / 1e3 for x in numbers(pv.getPosition())), *(x / 1e3 for x in numbers(pv.getVelocity()))]
    write("orekit_tle", cases.TLES, results, "state in EME2000 [km, km/s]")


def walker() -> None:
    """ORB-21: the slots of a Walker constellation."""
    from org.orekit.orbits import WalkerConstellation

    case = cases.WALKER
    first = KeplerianOrbit(R_EARTH + case["altitude_km"] * 1e3, 0.0, math.radians(case["inclination_deg"]), 0.0, 0.0,
                           0.0, PositionAngleType.MEAN, eme2000(), date("2026-03-01T00:00:00"), GM_EARTH)
    slots = []
    for plane in WalkerConstellation(case["satellites"], case["planes"], case["phasing"]).buildRegularSlots(first):
        for slot in plane:
            found = OrbitType.KEPLERIAN.convertType(slot.getOrbit())
            slots.append([slot.getPlane(), slot.getSatellite(),
                          math.degrees(found.getRightAscensionOfAscendingNode()) % 360.0,
                          math.degrees(found.getPerigeeArgument() + found.getMeanAnomaly()) % 360.0])
    write("orekit_walker", case, {"slots": slots}, "plane, satellite, right ascension of the node and argument of "
          "latitude [deg]")


def halos() -> None:
    """ORB-22: periodic orbits of the circular restricted three-body problem. Orekit corrects Richardson's first
    guess; its own propagation gives the largest height."""
    from org.orekit.bodies import CR3BPFactory
    from org.orekit.orbits import (CR3BPDifferentialCorrection, HaloOrbit, LibrationOrbitFamily, LibrationOrbitType,
                                   RichardsonExpansion)
    from org.orekit.utils import LagrangianPoints

    systems = {"sun_earth": CR3BPFactory.getSunEarthCR3BP(date("2026-03-01T00:00:00"), TimeScalesFactory.getUTC()),
               "earth_moon": CR3BPFactory.getEarthMoonCR3BP()}
    results = {}
    for where, heights in cases.HALOS.items():
        system_name, point = where.split()
        system = systems[system_name]
        for height in heights:
            expansion = RichardsonExpansion(system, LagrangianPoints.valueOf(point))
            guess = HaloOrbit(expansion, height * system.getDdim(), LibrationOrbitFamily.NORTHERN)
            correction = CR3BPDifferentialCorrection(guess.getInitialPV(), system, guess.getOrbitalPeriod())
            pv = correction.compute(LibrationOrbitType.HALO)
            period = correction.getOrbitalPeriod()
            results[f"{where} {height:g}"] = {
                "mu": system.getMassRatio(), "state": numbers(pv.getPosition()) + numbers(pv.getVelocity()),
                "period": period}
    write("orekit_halos", cases.HALOS, results, "the corrected state and the period in the units of the three-body "
          "problem (distance and mean motion of the primaries 1)")


def relative() -> None:
    """ORB-23: a spacecraft seen from another one (radial, along the orbit, across it)."""
    case = cases.RELATIVE
    chief, deputy = (KeplerianPropagator(orbit(case["epoch_utc"], *case[who])) for who in ("chief", "deputy"))
    start, rows = date(case["epoch_utc"]), []
    for k in range(round(case["hours"] * 3600 / case["step_s"]) + 1):
        now = start.shiftedBy(k * case["step_s"])
        turn = LOFType.QSW.transformFromInertial(now, chief.getPVCoordinates(now, eme2000()))
        seen = turn.transformPVCoordinates(deputy.getPVCoordinates(now, eme2000()))
        rows.append(numbers(seen.getPosition()) + numbers(seen.getVelocity()))
    write("orekit_relative", case, {"states": rows}, "position [m] and speed [m/s] in the chief's turning frame QSW")


def station() -> None:
    """LNK-01: elevation, azimuth, range and range rate each 60 s, and the passes."""
    case = cases.STATION
    start, seconds = date(case["epoch_utc"]), case["hours"] * 3600.0
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())

    site = TopocentricFrame(earth, GeodeticPoint(math.radians(case["latitude_deg"]),
                                                 math.radians(case["longitude_deg"]), case["height_m"]), "station")
    propagator = KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"]))
    rows = []
    for k in range(round(seconds / 60.0) + 1):
        now = start.shiftedBy(k * 60.0)
        pv = propagator.getPVCoordinates(now, eme2000())
        tracking = site.getTrackingCoordinates(pv.getPosition(), eme2000(), now)
        rate = site.getRangeRate(pv, eme2000(), now)
        if tracking.getElevation() > 0.0:
            rows.append([k * 60.0, math.degrees(tracking.getElevation()), math.degrees(tracking.getAzimuth()),
                         tracking.getRange(), rate])
    detector = ElevationDetector(30.0, 1e-4, site).withConstantElevation(math.radians(case["min_elevation_deg"])) \
        .withHandler(ContinueOnEvent())
    found = [(t, not rises) for t, rises in logged(KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"],
                                                                             case["v_km_s"])), detector, start, seconds)]
    write("orekit_station", case, {"above_horizon": rows, "passes": spans(found, seconds, False)},
          "time [s], elevation and azimuth [deg], range [m], range rate [m/s]; start and end of each pass [s]")


def field_of_view(case):
    """Orekit's field of view of one payload of COV-02, and the same one with at least 3 deg to each side along the flight."""
    from org.orekit.geometry.fov import CircularFieldOfView, DoubleDihedraFieldOfView

    look = vector(case["look"]).normalize()
    right = look.crossProduct(vector(case["along"])).normalize()
    along = right.crossProduct(look)
    if "beam_deg" in case:
        found = CircularFieldOfView(look, math.radians(case["beam_deg"] / 2.0), 0.0)
        return found, found
    if "pixels" in case:
        across_rad, along_rad = (math.atan(n * case["pitch_um"] * 1e-3 / 2.0 / case["focal_mm"]) for n in case["pixels"])
    else:  # the 3 dB beam of a rectangular antenna, 0.886 wavelengths over its side
        across_rad, along_rad = (0.443 * C_LIGHT / (case["frequency_ghz"] * 1e9) / case[side]
                                 for side in ("height_m", "length_m"))
    return tuple(DoubleDihedraFieldOfView(look, along, across_rad, right, half, 0.0)
                 for half in (along_rad, max(along_rad, math.radians(3.0))))


def payloads() -> None:
    """COV-02: when each place is in the field of view of a payload, above an elevation and, for a camera that needs it,
    by day. Each look is finer than the one before and only goes into the times that it found: the passes, the times
    near the field of view, and those in it."""
    from java.util import Arrays
    from org.orekit.attitudes import LofOffset
    from org.orekit.propagation.analytical.tle import TLE, TLEPropagator
    from org.orekit.propagation.events import BooleanDetector, FieldOfViewDetector, GroundAtNightDetector

    case, results = cases.PAYLOAD_COVERAGE, {}
    start, seconds = date(case["epoch_utc"]), case["days"] * 86400.0
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())

    def times_in_view(payload, site, fov, first, last, check_s) -> list[list[float]]:
        def told(detector):
            return detector.withMaxCheck(check_s).withThreshold(1e-7).withHandler(ContinueOnEvent())

        elevation = max(case["elevation_deg"], payload.get("elevation_deg", 0.0))
        parts = [told(ElevationDetector(site)).withConstantElevation(math.radians(elevation)),
                 *([BooleanDetector.notCombine(told(FieldOfViewDetector(site, fov)))] if fov is not None else [])]
        if "sun_deg" in payload:
            night = GroundAtNightDetector(site, CelestialBodyFactory.getSun(), math.radians(payload["sun_deg"]), None)
            parts.append(BooleanDetector.notCombine(told(night)))
        seen = told(BooleanDetector.andCombine(Arrays.asList(parts)))
        path = TLEPropagator.selectExtrapolator(TLE(*case["tle"]))
        path.setAttitudeProvider(LofOffset(eme2000(), LOFType.LVLH_CCSDS))
        begin = start.shiftedBy(first)
        inside = seen.g(path.propagate(begin)) > 0.0
        log = EventsLogger()
        path.addEventDetector(log.monitorDetector(seen))
        path.propagate(begin, start.shiftedBy(last))
        events = [(e.getState().getDate().durationFrom(start), not e.isIncreasing()) for e in log.getLoggedEvents()]
        return spans([(0.0, False)] * inside + events, last, False)

    for name, payload in case["payloads"].items():
        fov, wide = field_of_view(payload)
        fine_s = 1e-3 if "pixels" in payload and payload["pixels"][1] == 1 else 0.2
        results[name] = []
        for latitude, longitude in case["places"]:
            site = TopocentricFrame(earth, GeodeticPoint(math.radians(latitude), math.radians(longitude), 0.0), "place")
            found = [(0.0, seconds)]
            for view, check_s in ((None, 30.0), (wide, 1.0), (fov, fine_s)):  # from a second before to a second after
                found = [span for first, last in found for span in
                         times_in_view(payload, site, view, max(first - 1.0, 0.0), min(last + 1.0, seconds), check_s)]
            results[name].append([latitude, longitude, [x for span in found for x in span]])
        print(name, [len(row[2]) // 2 for row in results[name]])
    write("orekit_payloads", case, results, "for each payload: latitude, longitude [deg], then the start and end [s] of each access")


def times() -> None:
    """TIM-01: time scales, the direction to the Sun and the Moon, and the rotation of other bodies."""
    utc, tai, tt, tdb = (getattr(TimeScalesFactory, f"get{x}")() for x in ("UTC", "TAI", "TT", "TDB"))
    results = {"scales": {}, "bodies": {}}
    for when in cases.TIMES:
        now = date(when)
        results["scales"][when] = [tai.offsetFromTAI(now).toDouble() - utc.offsetFromTAI(now).toDouble(),
                                   tt.offsetFromTAI(now).toDouble(),
                                   tdb.offsetFromTAI(now).toDouble() - tt.offsetFromTAI(now).toDouble()]
    names = {"moon": "Moon", "mars": "Mars", "venus": "Venus", "mercury": "Mercury", "jupiter barycenter": "Jupiter"}
    for body in cases.BODIES:
        source = getattr(CelestialBodyFactory, f"get{names[body]}")()
        results["bodies"][body] = {}
        for when in cases.TIMES:
            turn = eme2000().getTransformTo(source.getBodyOrientedFrame(), date(when)).getRotation().getMatrix()
            results["bodies"][body][when] = [list(map(float, row)) for row in turn]
    write("orekit_times", {"times": cases.TIMES, "bodies": cases.BODIES}, results,
          "TAI-UTC, TT-TAI and TDB-TT [s]; the matrix from EME2000 to each body's own axes")


def lambert() -> None:
    """ORB-24: the speed that takes a spacecraft to a point in a given time."""
    from org.orekit.estimation.iod import IodLambert

    start, results = date("2026-03-01T00:00:00"), {}
    for name, (r_km, v_km_s, target_km, seconds, turns) in cases.LAMBERT.items():
        normal = vector(r_km).crossProduct(vector(v_km_s))
        short = vector(r_km).crossProduct(vector(target_km)).dotProduct(normal) > 0.0
        # Orekit's "posigrade" is true when the angle between the two places is below 180 deg along the motion.
        found = IodLambert(GM_EARTH).estimate(eme2000(), short, turns, vector(r_km, 1e3), start, vector(target_km, 1e3),
                                              start.shiftedBy(seconds))
        pv = found.getPVCoordinates(start, eme2000())
        arrived = KeplerianPropagator(found).getPVCoordinates(start.shiftedBy(seconds), eme2000()).getPosition()
        results[name] = {"velocity_km_s": [x / 1e3 for x in numbers(pv.getVelocity())],
                         "miss_m": arrived.distance(vector(target_km, 1e3))}
    write("orekit_lambert", cases.LAMBERT, results, "the speed after the burn [km/s], and how far Orekit's own "
          "propagation of it passes the target [m]")


def earthshine() -> None:
    """ORB-25: Knocke's model of the light and the heat of the Earth, each on its own."""
    from org.orekit.forces.radiation import IsotropicRadiationSingleCoefficient, KnockeRediffusedForceModel

    case = cases.EARTHSHINE
    path = KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"]))
    model = KnockeRediffusedForceModel(CelestialBodyFactory.getSun(),
                                       IsotropicRadiationSingleCoefficient(case["area_m2"], case["coefficient"]),
                                       R_EARTH, math.radians(3.0))
    start, rows = date(case["epoch_utc"]), []
    for k in range(round(case["seconds"] / case["step_s"]) + 1):
        now = start.shiftedBy(k * case["step_s"])
        state = SpacecraftState(path.propagate(now).getOrbit()).withMass(case["mass_kg"])
        push = model.acceleration(state, model.getParameters())
        rows.append([k * case["step_s"], *(x * case["mass_kg"] for x in numbers(push))])
    write("orekit_earthshine", case, {"force_n": rows}, "time [s] and force [N] in EME2000, reflected light and "
          "infrared together (Knocke's albedo and infrared vary with the latitude and the season)")


#: Mercury's axes in the label of the field HgM008 (NASA PDS): the pole's right ascension and declination, and the
#: prime meridian with its rate [deg, deg/day]. The app gets them through SPICE's axes and a constant turn.
MERCURY_AXES = (281.0082, 61.4164, 329.75, 6.138505441)


def turning(rotation_at):
    """A frame with the origin of the orbit and the axes that ``rotation_at(date)`` gives."""
    from jpype import JImplements, JOverride
    from org.orekit.frames import Frame, KinematicTransform, StaticTransform, Transform

    @JImplements("org.orekit.frames.TransformProvider")
    class Axes:
        @JOverride
        def getTransform(self, when):  # noqa: N802 -- Orekit's names
            return Transform(when, rotation_at(when))

        @JOverride
        def getStaticTransform(self, when):  # noqa: N802
            return StaticTransform.of(when, rotation_at(when))

        @JOverride
        def getKinematicTransform(self, when):  # noqa: N802
            return KinematicTransform.of(when, rotation_at(when), Vector3D.ZERO)

    return Frame(eme2000(), Axes(), "body axes", False)


def mercury_rotation(when):
    """Mercury's axes of the label of HgM008."""
    from org.hipparchus.geometry.euclidean.threed import Rotation, RotationConvention, RotationOrder

    ra, dec, meridian, rate = MERCURY_AXES
    angle = (meridian + rate * when.durationFrom(AbsoluteDate.J2000_EPOCH) / 86400.0) % 360.0
    return Rotation(RotationOrder.ZXZ, RotationConvention.FRAME_TRANSFORM, math.radians(ra + 90.0),
                    math.radians(90.0 - dec), math.radians(angle))


def jupiter_rotation(when):
    """Jupiter's axes of the IAU, as Orekit has them."""
    return eme2000().getTransformTo(CelestialBodyFactory.getJupiter().getBodyOrientedFrame(), when).getRotation()


def fields() -> None:
    """ORB-01: orbits of Mercury and Jupiter. The coefficients are the app's data files (NASA PDS and NAIF), the
    GM is the app's; the sum of the harmonics and the integrator are Orekit's."""
    from jpype import JArray, JDouble
    from org.orekit.forces.gravity import HolmesFeatherstoneAttractionModel
    from org.orekit.forces.gravity.potential import GravityFieldFactory, TideSystem
    from org.orekit.propagation.numerical import NumericalPropagator

    data = Path(__file__).resolve().parents[3] / "spacemissionstudio" / "data" / "gravity"
    setup = {"mercury": ("hgm008.txt", 2.2031868551400003e13, mercury_rotation),
             "jupiter barycenter": ("jup365.txt", 1.266865319003704e17, jupiter_rotation)}
    for case in cases.OREKIT_ORBITS:
        file, gm, axes = setup[case.central_body]
        lines = [line.split(",") for line in (data / file).read_text(encoding="utf-8").splitlines() if line.strip()]
        radius = float(lines[0][0])
        c = [[0.0] * (n + 1) for n in range(case.degree + 1)]
        s = [[0.0] * (n + 1) for n in range(case.degree + 1)]
        c[0][0] = 1.0
        for n, m, c_nm, s_nm in lines[1:]:
            if int(n) <= case.degree:
                c[int(n)][int(m)], s[int(n)][int(m)] = float(c_nm), float(s_nm)
        provider = GravityFieldFactory.getNormalizedProvider(radius, gm, TideSystem.UNKNOWN, JArray(JArray(JDouble))(c),
                                                             JArray(JArray(JDouble))(s))
        path = NumericalPropagator(DormandPrince853Integrator(1e-3, 300.0, 1e-5, 1e-8))
        path.setOrbitType(OrbitType.CARTESIAN)
        path.addForceModel(HolmesFeatherstoneAttractionModel(turning(axes), provider))
        path.setInitialState(SpacecraftState(orbit(case.epoch_utc, case.r_km, case.v_km_s, gm)))
        start, rows = date(case.epoch_utc), []
        for k in range(round(case.hours * 3600 / case.output_step_s) + 1):
            pv = path.propagate(start.shiftedBy(k * case.output_step_s)).getPVCoordinates(eme2000())
            rows.append([x / 1e3 for x in numbers(pv.getPosition()) + numbers(pv.getVelocity())])
        write(f"orekit_{case.name}", asdict(case), {"state_km_km_s": rows}, "state in the axes of EME2000 [km, km/s]")


def observed_weather() -> Path:
    """GMAT's older copy of CelesTrak's file, which Orekit can read, with the days until 2024 of the app's copy."""
    ours = Path(__file__).resolve().parents[3] / "spacemissionstudio" / "data" / "spaceweather" / "SW-All.txt"
    days = {line[:10]: line for line in ours.read_text(encoding="utf-8").splitlines() if re.match(r"\d{4} \d\d \d\d ", line)}
    older = next(DATA.rglob("SpaceWeather-All-v1.2.txt")).read_text(encoding="utf-8").splitlines()
    out = Path(tempfile.mkdtemp(prefix="sms-refs-")) / "SW-All-v1.2.txt"
    out.write_text("\n".join(days.get(line[:10], line) if line[:4] < "2025" else line for line in older) + "\n",
                   encoding="utf-8")
    return out


def density() -> None:
    """ENV-01: NRLMSISE-00 in Orekit, which reads the observed Sun from the same file of CelesTrak as the app, at the times and places
    of the points."""
    from org.orekit.data import DataSource
    from org.orekit.models.earth.atmosphere import NRLMSISE00
    from org.orekit.models.earth.atmosphere.data import CssiSpaceWeatherData

    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    weather = CssiSpaceWeatherData(DataSource(str(observed_weather())))
    model = NRLMSISE00(weather, CelestialBodyFactory.getSun(), earth)
    rows = []
    for when, lat, lon, height in cases.DENSITY_POINTS:
        now = date(when)
        place = earth.transform(GeodeticPoint(math.radians(lat), math.radians(lon), height * 1e3))
        there = itrf().getStaticTransformTo(eme2000(), now).transformPosition(place)
        rows.append([*numbers(there), model.getDensity(now, place, itrf()), weather.getDailyFlux(now),
                     weather.getAverageFlux(now), *(float(x) for x in weather.getAp(now))])
    write("orekit_density", cases.DENSITY_POINTS, {"points": rows}, "position in EME2000 [m], density [kg/m^3], the "
          "solar flux of the day before and its mean of 81 days, and the magnetic indices that Orekit took")


def wmm(epoch: str):
    """The World Magnetic Model 2025 at an orbit's place: a function of the position and the time to the field [nT]
    along the axes of EME2000."""
    from org.orekit.models.earth import GeoMagneticModelLoader

    loader = GeoMagneticModelLoader()
    DataContext.getDefault().getDataProvidersManager().feed("WMM2025.COF", loader)
    now = datetime.fromisoformat(epoch)
    year = now.year + (now - datetime(now.year, 1, 1)).total_seconds() / (365.0 * 86400.0)
    model = loader.getModels()[0].transformModel(year)
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())

    def field(position, when) -> list[float]:
        place = earth.transform(position, eme2000(), when)
        north_east_down = model.calculateField(place.getLatitude(), place.getLongitude(), place.getAltitude()) \
            .getFieldVector()
        fixed = Vector3D(north_east_down.getX(), place.getNorth(), north_east_down.getY(), place.getEast(),
                         north_east_down.getZ(), place.getNadir())
        there = itrf().getStaticTransformTo(eme2000(), when).transformVector(fixed)
        return [x * 1e9 for x in numbers(there)]
    return field


def places(case, step_s: float):
    """Times [s], dates and states of the case's Keplerian orbit."""
    path, start = KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])), date(case["epoch_utc"])
    seconds = case["seconds"] if "seconds" in case else case["hours"] * 3600
    for k in range(round(seconds / step_s) + 1):
        when = start.shiftedBy(k * step_s)
        yield k * step_s, when, path.propagate(when)


def magnetometer() -> None:
    """ENV-06 and ATT-16: the World Magnetic Model 2025 of NOAA along an orbit."""
    for name, case, step in (("magnetometer", cases.MAGNETOMETER, cases.MAGNETOMETER["step_s"]),
                             ("detumble_field", cases.DETUMBLE, cases.DETUMBLE["field_step_s"])):
        field = wmm(case["epoch_utc"])
        rows = [[t, *field(state.getPosition(eme2000()), when)] for t, when, state in places(case, step)]
        write(f"orekit_{name}", case, {"field_nt": rows}, "time [s] and field in EME2000 [nT]")


def guidance() -> None:
    """ATT-17: the axes of the orbit frames and the directions to the targets."""
    from org.orekit.frames import LOFType

    case, earth = cases.GUIDANCE, OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    station = TopocentricFrame(earth, GeodeticPoint(math.radians(case["station"][0]), math.radians(case["station"][1]),
                                                    case["station"][2]), "station")
    rows = []
    for t, when, state in places(case, case["step_s"]):
        if t < case["start_s"]:
            continue
        pv, row = state.getPVCoordinates(eme2000()), [t]
        for kind in (LOFType.QSW, LOFType.TNW):  # radial, along the orbit, normal; then along the speed
            turn = kind.rotationFromInertial(pv)
            for axis in (Vector3D.PLUS_I, Vector3D.PLUS_J, Vector3D.PLUS_K):
                row += numbers(turn.applyInverseTo(axis))
        own = pv.getPosition()
        for target in (CelestialBodyFactory.getSun(), CelestialBodyFactory.getMoon(), station):
            row += numbers(target.getPosition(when, eme2000()).subtract(own).normalize())
        row.append(CelestialBodyFactory.getSun().getPosition(when, eme2000()).subtract(own).getNorm() / AU)
        rows.append(row)
    write("orekit_guidance", case, {"rows": rows}, "time [s], axes of the radial frame (QSW) and of the frame along the "
          "velocity (TNW), unit vectors to the Sun, the Moon and the station, all in EME2000; the Sun's distance [au]")


def timeline() -> None:
    """ATT-20: the attitude that points one axis and brings a second one as near as it can."""
    from org.orekit.attitudes import AlignedAndConstrained, PredefinedTarget

    @jpype.JImplements("org.orekit.attitudes.TargetProvider")
    class Fixed:
        """A direction that stays in the inertial frame."""

        @jpype.JOverride
        def getTargetDirection(self, *_of):
            return vector(cases.TIMELINE_INERTIAL).normalize()

        @jpype.JOverride
        def getDerivative2TargetDirection(self, *_of):
            raise NotImplementedError

    targets = {"sun": PredefinedTarget.SUN, "nadir": PredefinedTarget.EARTH, "velocity": PredefinedTarget.VELOCITY,
               "orbit_normal": PredefinedTarget.MOMENTUM, "inertial": Fixed()}
    case, earth = cases.GUIDANCE, OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    laws = [(start, AlignedAndConstrained(vector(first), targets[one], vector(second), targets[two],
                                          CelestialBodyFactory.getSun(), earth))
            for start, first, one, second, two in cases.TIMELINE]
    rows = []
    for t, when, state in places(case, case["step_s"]):
        start, law = [(s, x) for s, x in laws if s <= t][-1]
        if t >= start + 900.0:
            turn = law.getAttitudeRotation(state.getOrbit(), when, eme2000())  # from the inertial frame to the body
            rows.append([t, *(c for axis in (Vector3D.PLUS_I, Vector3D.PLUS_J, Vector3D.PLUS_K)
                              for c in numbers(turn.applyInverseTo(axis)))])
    write("orekit_timeline", {"orbit": case, "timeline": cases.TIMELINE, "inertial": cases.TIMELINE_INERTIAL}, {"rows": rows},
          "time [s], the body's axes in EME2000")


def pushes() -> None:
    """ORB-36: constant air and sunlight on a sphere."""
    from org.orekit.forces.drag import DragForce, IsotropicDrag
    from org.orekit.forces.radiation import IsotropicRadiationSingleCoefficient, SolarRadiationPressure
    from org.orekit.models.earth.atmosphere import SimpleExponentialAtmosphere
    from org.orekit.propagation.numerical import NumericalPropagator

    case, results = cases.PUSHES, {}
    earth, ball = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf()), OneAxisEllipsoid(6378136.6, 0.0, itrf())
    for name in ("drag", "sunlight"):
        path = NumericalPropagator(DormandPrince853Integrator(1e-3, 30.0, 1e-4, 1e-7))
        path.setOrbitType(OrbitType.CARTESIAN)
        if name == "drag":
            air = SimpleExponentialAtmosphere(earth, case["density_kg_m3"], 4e5, 1e15)
            path.addForceModel(DragForce(air, IsotropicDrag(case["drag_area_m2"], case["drag_coeff"])))
        else:
            light = SolarRadiationPressure(AU, 1361.0 / 299792458.0, CelestialBodyFactory.getSun(), ball,
                                           IsotropicRadiationSingleCoefficient(case["srp_area_m2"], case["srp_coeff"]))
            path.addForceModel(light)
        path.setInitialState(SpacecraftState(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])).withMass(case["mass_kg"]))
        end = path.propagate(date(case["epoch_utc"]).shiftedBy(case["hours"] * 3600.0))
        results[name] = numbers(end.getPVCoordinates(eme2000()).getPosition())
    write("orekit_pushes", case, results, "position [m] in EME2000 at the end, with the air and with the sunlight alone")


def faces() -> None:
    """ATT-18 and ATT-19: each face is a spacecraft of its own, so its force has its own arm."""
    from java.util import Collections
    from org.hipparchus.geometry.euclidean.threed import Rotation
    from org.orekit.attitudes import FrameAlignedProvider
    from org.orekit.forces import BoxAndSolarArraySpacecraft, FixedPanel

    case, n2 = cases.FACES, sum(x * x for x in cases.FACES["sigma"])
    scalar, part = (1.0 - n2) / (1.0 + n2), [2.0 * x / (1.0 + n2) for x in case["sigma"]]
    law = FrameAlignedProvider(Rotation(scalar, *part, True), eme2000())
    field, sun, rows = wmm(case["epoch_utc"]), CelestialBodyFactory.getSun(), []
    for t, when, kept in places(case, case["step_s"]):
        pv = kept.getPVCoordinates(eme2000())
        state = SpacecraftState(kept.getOrbit(), law.getAttitude(kept.getOrbit(), when, eme2000())) \
            .withMass(case["mass_kg"])
        turn = state.getAttitude().getRotation()
        away = pv.getPosition().subtract(sun.getPosition(when, eme2000()))
        light = away.normalize().scalarMultiply(case["sunlight_n_m2"] * (AU / away.getNorm()) ** 2)
        fixed = eme2000().getStaticTransformTo(itrf(), when).transformPosition(pv.getPosition())
        with_earth = itrf().getTransformTo(eme2000(), when).transformPVCoordinates(PVCoordinates(fixed, Vector3D.ZERO))
        air = with_earth.getVelocity().subtract(pv.getVelocity())
        sums = [[0.0] * 3 for _ in range(4)]
        for face in case["faces"]:
            panel = FixedPanel(vector(face["normal_b"]), face["area_m2"], False, face["drag_coeff"], 0.0,
                               1.0 - face["specular_coeff"] - face["diffuse_coeff"], face["specular_coeff"])
            body = BoxAndSolarArraySpacecraft(Collections.singletonList(panel))
            arm = [a - b for a, b in zip(face["location_b"], case["center_of_mass_b_m"], strict=True)]
            for k, push in enumerate((body.radiationPressureAcceleration(state, light, [1.0]),
                                      body.dragAcceleration(state, 1e-12, air, [1.0]))):
                force = turn.applyTo(push).scalarMultiply(case["mass_kg"])
                torque = Vector3D.crossProduct(vector(arm), force)
                sums[2 * k] = [a + b for a, b in zip(sums[2 * k], numbers(force), strict=True)]
                sums[2 * k + 1] = [a + b for a, b in zip(sums[2 * k + 1], numbers(torque), strict=True)]
        there = turn.applyTo(vector([x * 1e-9 for x in field(pv.getPosition(), when)]))
        magnetic = numbers(Vector3D.crossProduct(vector(case["dipole_a_m2"]), there))
        rows.append([t, *(x for part in sums for x in part), *magnetic])
    write("orekit_faces", case, {"rows": rows}, "time [s]; force [N] and torque [N m] about the center of mass of the "
          "sunlight, then of air of 1e-12 kg/m^3; torque [N m] of the magnetic moment; all in the body's axes")


def sweep() -> None:
    """ATT-22 and SEN-06: what a spacecraft that turns at a fixed rate points at."""
    from org.hipparchus.geometry.euclidean.threed import Rotation
    from org.orekit.attitudes import Attitude, FixedRate
    from org.orekit.forces import PointingPanel
    from org.orekit.geometry.fov import CircularFieldOfView
    from org.orekit.propagation.events import EclipseDetector, FieldOfViewDetector, VisibilityTrigger

    case, n2 = cases.SWEEP, sum(x * x for x in cases.SWEEP["sigma"])
    start, seconds = date(case["epoch_utc"]), case["seconds"]
    scalar, part = (1.0 - n2) / (1.0 + n2), [2.0 * x / (1.0 + n2) for x in case["sigma"]]
    spin = vector([math.radians(x) for x in case["omega_deg_s"]])
    law = FixedRate(Attitude(start, eme2000(), Rotation(scalar, *part, True), spin, Vector3D.ZERO))

    def turned():
        return KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"]), law)

    sun, moon, earth = CelestialBodyFactory.getSun(), CelestialBodyFactory.getMoon(), CelestialBodyFactory.getEarth()
    panel = PointingPanel(vector(case["arrays"]["one"]["deploy_direction_b"]), sun, 1.0, 0.0, 0.0, 0.0, 0.0)
    path, rows = turned(), []
    for k in range(round(seconds / case["step_s"]) + 1):
        t = k * case["step_s"]
        if t < case["start_s"]:
            continue
        state = path.propagate(start.shiftedBy(t))
        to_sun = sun.getPosition(state.getDate(), eme2000()).subtract(state.getPosition(eme2000())).normalize()
        rows.append([t, *numbers(panel.getNormal(state)), *numbers(state.getAttitude().getRotation().applyTo(to_sun))])
    found = {}
    for name, tracker in case["trackers"].items():
        found[name] = {}
        for body, where, radius in (("sun", sun, 6.957e8), ("moon", moon, 1.7374e6),
                                    ("earth", earth, 6378136.6 + 1e3 * tracker.get("earth_atmosphere_km", 0.0))):
            cone = CircularFieldOfView(vector(tracker["boresight"]), math.radians(tracker[f"exclusion_{body}_deg"]), 0.0)
            sees = FieldOfViewDetector(where, radius, VisibilityTrigger.VISIBLE_AS_SOON_AS_PARTIALLY_IN_FOV, cone) \
                .withMaxCheck(20.0).withThreshold(1e-6).withHandler(ContinueOnEvent())
            inside = float(sees.g(turned().propagate(start))) < 0.0
            found[name][body] = spans(logged(turned(), sees, start, seconds), seconds, inside)
    ball = OneAxisEllipsoid(6378136.6, 0.0, itrf())
    dark = EclipseDetector(sun, 6.957e8, ball).withUmbra().withHandler(ContinueOnEvent())
    umbra = spans(logged(turned(), dark, start, seconds), seconds, float(dark.g(turned().propagate(start))) < 0.0)
    write("orekit_sweep", case, {"rows": rows, "blinded": found, "umbra": umbra},
          "rows: time [s], the normal of a panel that turns about its axis toward the Sun, the direction of the Sun, both in the "
          "body's axes; blinded: times [s] when the limb of each body is inside each cone; umbra: of a spherical Earth")


def crosslink() -> None:
    """LNK-04: when the signal that arrives now left, the change of its frequency, and the Earth in the way."""
    from org.orekit.propagation.events import InterSatDirectViewDetector

    case = cases.CROSSLINK
    start, seconds = date(case["epoch_utc"]), case["seconds"]
    one, two = (KeplerianPropagator(orbit(case["epoch_utc"], *case[name])) for name in ("first", "second"))

    def place(craft, t: float) -> Vector3D:
        return craft.getPVCoordinates(start.shiftedBy(t), eme2000()).getPosition()

    def travel(t: float) -> float:
        """The time [s] that a signal of ``first`` took that reaches ``second`` at ``t``."""
        took = 0.0
        for _ in range(10):
            took = Vector3D.distance(place(two, t), place(one, t - took)) / C_LIGHT
        return took

    rows = []
    for k in range(1, round(seconds / case["step_s"])):
        t = k * case["step_s"]
        took = travel(t)
        # Of the wave crests sent in a time, all arrive, in a time that the change of the travel time makes longer.
        rows.append([t, took, took * C_LIGHT, -case["frequency_hz"] * (travel(t + 0.5) - travel(t - 0.5))])
    sphere = OneAxisEllipsoid(R_EARTH, 0.0, itrf())
    other = KeplerianPropagator(orbit(case["epoch_utc"], *case["second"]))
    detector = InterSatDirectViewDetector(sphere, other).withMaxCheck(30.0).withThreshold(1e-4) \
        .withHandler(ContinueOnEvent())
    found = logged(one, detector, start, seconds)
    write("orekit_crosslink", case, {"rows": rows, "view": [[t, 1.0 if rises else 0.0] for t, rises in found]},
          "time [s], travel time of the signal [s], range [m], change of its frequency [Hz]; times [s] at which the "
          "view starts (1) and ends (0)")


def outages() -> None:
    """LNK-05: when the Sun comes within an angle of a satellite that stands over the equator."""
    case, found = cases.OUTAGE, {}
    start, sun = date(case["epoch_utc"]), CelestialBodyFactory.getSun()
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    longitude = math.radians(case["longitude_deg"])
    craft = Vector3D(42164170.0 * math.cos(longitude), 42164170.0 * math.sin(longitude), 0.0)
    for name, (latitude, east, height) in case["stations"].items():
        site = earth.transform(GeodeticPoint(math.radians(latitude), math.radians(east), height))
        line = craft.subtract(site)

        def angle(t: float, site=site, line=line) -> float:
            return math.degrees(Vector3D.angle(line, sun.getPosition(start.shiftedBy(t), itrf()).subtract(site)))

        rows, before = [], angle(0.0)
        for k in range(1, round(case["days"] * 1440.0) + 1):
            now = angle(k * 60.0)
            if (now < case["angle_deg"]) != (before < case["angle_deg"]):
                low, high = (k - 1) * 60.0, k * 60.0
                for _ in range(20):
                    middle = (low + high) / 2.0
                    low, high = (middle, high) if (angle(middle) < case["angle_deg"]) == (before < case["angle_deg"]) \
                        else (low, middle)
                rows.append(high)
            before = now
        found[name] = [[a, b, min(angle(a + (b - a) * i / 200.0) for i in range(201))]
                       for a, b in zip(rows[::2], rows[1::2], strict=True)]
    write("orekit_outages", case, found, "start and end [s] of each outage, and the smallest angle [deg]")


def beta() -> None:
    """THM-06: the Sun's angle to the plane of an orbit that J2 turns; the elements are mean ones."""
    from org.orekit.attitudes import FrameAlignedProvider
    from org.orekit.propagation import PropagationType
    from org.orekit.propagation.analytical import BrouwerLyddanePropagator

    case = cases.BETA
    start, sun = date(case["epoch_utc"]), CelestialBodyFactory.getSun()
    first = KeplerianOrbit(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"]))
    craft = BrouwerLyddanePropagator(first, FrameAlignedProvider.of(eme2000()), 100.0, R_EARTH, GM_EARTH,
                                      -1.0826266835531513e-3, 0.0, 0.0, 0.0, PropagationType.MEAN, 0.0)
    rows = []
    for k in range(round(case["days"]) + 1):
        when = start.shiftedBy(k * 86400.0)
        pv = craft.getPVCoordinates(when, eme2000())
        rows.append([k * 86400.0, 90.0 - math.degrees(Vector3D.angle(pv.getMomentum(), sun.getPosition(when, eme2000())))])
    write("orekit_beta", case, {"rows": rows}, "time [s], angle of the Sun above the plane of the orbit [deg]")


def windows() -> None:
    """OPS-01: when each city is within an angle of the spacecraft's nadir, in daylight."""
    case = cases.OPERATIONS
    start, seconds, e = date(case["epoch_utc"]), case["days"] * 86400.0, case["elements"]
    first = KeplerianOrbit(e["axis_km"] * 1e3, 0.0, math.radians(e["inclination_deg"]), 0.0, math.radians(e["node_deg"]),
                           0.0, PositionAngleType.TRUE, eme2000(), start, GM_EARTH)
    pv = first.getPVCoordinates()
    craft = with_sun({"epoch_utc": case["epoch_utc"], "r_km": [x / 1e3 for x in numbers(pv.getPosition())],
                      "v_km_s": [x / 1e3 for x in numbers(pv.getVelocity())]})
    path = craft.getEphemerisGenerator()
    craft.propagate(start, start.shiftedBy(seconds))
    flown, sun = path.getGeneratedEphemeris(), CelestialBodyFactory.getSun()
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    sites = [TopocentricFrame(earth, GeodeticPoint(math.radians(c[1]), math.radians(c[2]), 0.0), c[0]) for c in case["cities"]]

    def room(t: float) -> list[float]:
        """For each city, the least of its three margins [deg]."""
        when = start.shiftedBy(t)
        r, s = flown.getPVCoordinates(when, itrf()).getPosition(), sun.getPosition(when, itrf())
        found = []
        for site in sites:
            place = site.getCartesianPoint()
            nadir = math.degrees(Vector3D.angle(place.subtract(r), r.negate()))
            light = math.degrees(site.getElevation(s, itrf(), when))
            found.append(min(case["off_nadir_deg"] - nadir, light - case["sun_elevation_deg"],
                             math.degrees(site.getElevation(r, itrf(), when))))
        return found

    results, before = {c[0]: [] for c in case["cities"]}, room(0.0)
    for k in range(1, round(seconds / 10.0) + 1):
        now = room(k * 10.0)
        for j, city in enumerate(case["cities"]):
            if (now[j] > 0) != (before[j] > 0):
                low, high = (k - 1) * 10.0, k * 10.0
                for _ in range(12):
                    middle = (low + high) / 2.0
                    low, high = (middle, high) if (room(middle)[j] > 0) == (before[j] > 0) else (low, middle)
                results[city[0]].append(high)
        before = now
    write("orekit_windows", case, {name: [[a, b] for a, b in zip(x[::2], x[1::2], strict=True)] for name, x in results.items()},
          "start and end [s] of each window")


def files() -> None:
    """FIL-01: read the app's OPM, OMM, OEM and AEM, and write each again the way Orekit does, for the app to read."""
    from java.lang import StringBuilder
    from org.orekit.data import DataSource
    from org.orekit.files.ccsds.ndm import ParserBuilder, WriterBuilder
    from org.orekit.files.ccsds.utils.generation import KvnGenerator
    from org.orekit.utils import TruncatedCcsdsFormatter  # no more digits than the standard allows

    folder, results = reference_file.DATA / "files", {}
    parsers, writers = ParserBuilder().withMu(GM_EARTH), WriterBuilder()

    def read(name: str, kind: str):
        message = getattr(parsers, f"build{kind}Parser")().parseMessage(DataSource(File(str(folder / name))))
        text = StringBuilder()
        getattr(writers, f"build{kind}Writer")().writeMessage(KvnGenerator(text, 25, name, 86400.0, 0, TruncatedCcsdsFormatter()), message)
        (folder / f"orekit-{name}").write_text(str(text.toString()), encoding="utf-8")
        return message

    utc = TimeScalesFactory.getUTC()

    def path(points) -> list:
        return [[str(p.getDate().toString(utc)), *numbers(p.getPosition()), *numbers(p.getVelocity())] for p in points]

    opm = read("state.opm", "Opm")
    drag, sun = opm.getData().getSpacecraftParametersBlock(), opm.getMetadata()
    results["opm"] = {"state": path([opm.getPVCoordinates()])[0], "mass_kg": drag.getMass(),
                      "drag": [drag.getDragArea(), drag.getDragCoeff()],
                      "srp": [drag.getSolarRadArea(), drag.getSolarRadCoeff()],
                      "name": str(sun.getObjectName()), "id": str(sun.getObjectID()), "frame": str(sun.getFrame().getName())}
    line = read("elements.omm", "Omm").generateTLE()
    results["omm"] = [str(line.getLine1()), str(line.getLine2())]
    results["oem"] = path(read("path.oem", "Oem").getSatellites().values().iterator().next().getSegments().get(0).getCoordinates())
    rows = []
    for state in read("attitude.aem", "Aem").getSatellites().values().iterator().next().getSegments().get(0).getAngularCoordinates():
        turn = state.getRotation()  # of vectors' components, from the reference frame to the body
        rows.append([str(state.getDate().toString(utc)),
                     *[x for axis in (Vector3D.PLUS_I, Vector3D.PLUS_J, Vector3D.PLUS_K) for x in numbers(turn.applyTo(axis))]])
    results["aem"] = rows
    write("orekit_files", cases.FILES, results,
          "what Orekit read: times, positions [m], velocities [m/s]; for the attitude, the columns of [BN]")


def kepler() -> None:
    """ORB-34: a Keplerian orbit."""
    case = cases.KEPLER
    path, start = KeplerianPropagator(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])), date(case["epoch_utc"])
    rows = [numbers(path.propagate(start.shiftedBy(k * case["step_s"])).getPVCoordinates().getPosition())
            for k in range(round(case["seconds"] / case["step_s"]) + 1)]
    write("orekit_kepler", case, rows, "positions [m], a step apart")


def lyapunovs() -> None:
    """ORB-22: planar periodic orbits; Orekit corrects the solution of the linear equations."""
    from org.orekit.bodies import CR3BPFactory
    from org.orekit.orbits import (CR3BPDifferentialCorrection, LibrationOrbitType, LyapunovOrbit, RichardsonExpansion)
    from org.orekit.utils import LagrangianPoints

    systems = {"sun_earth": CR3BPFactory.getSunEarthCR3BP(date("2026-03-01T00:00:00"), TimeScalesFactory.getUTC()),
               "earth_moon": CR3BPFactory.getEarthMoonCR3BP()}
    results = {}
    for where, sizes in cases.LYAPUNOVS.items():
        name, point = where.split()
        for size in sizes:
            system = systems[name]
            guess = LyapunovOrbit(RichardsonExpansion(system, LagrangianPoints.valueOf(point)), size * system.getDdim())
            correction = CR3BPDifferentialCorrection(guess.getInitialPV(), system, guess.getOrbitalPeriod())
            pv = correction.compute(LibrationOrbitType.LYAPUNOV)
            results[f"{where} {size:g}"] = {"mu": system.getMassRatio(), "period": correction.getOrbitalPeriod(),
                                            "state": numbers(pv.getPosition()) + numbers(pv.getVelocity())}
    write("orekit_lyapunovs", cases.LYAPUNOVS, results, "as in orekit_halos.json")


def zonals(degree: int, order: int = 0):
    """EGM96's terms up to ``degree`` and ``order`` (GMAT's file EGM96.cof, put beside Orekit's data)."""
    from jpype import JArray, JDouble
    from org.orekit.forces.gravity.potential import GravityFieldFactory, TideSystem

    c, s = ([[0.0] * (n + 1) for n in range(degree + 1)] for _ in range(2))
    c[0][0] = 1.0
    for line in (DATA / "EGM96.cof").read_text(encoding="latin-1").splitlines():
        if line.startswith("RECOEF") and int(line[6:11]) <= degree and int(line[11:14]) <= order:
            n, m = int(line[6:11]), int(line[11:14])
            c[n][m], s[n][m] = float(line[14:38]), float(line[38:59] or 0.0) if m else 0.0
        elif line.startswith("POTFIELD"):
            gm, radius = (float(x) for x in line.split()[2:4])
    make = JArray(JArray(JDouble))
    return GravityFieldFactory.getNormalizedProvider(radius, gm, TideSystem.UNKNOWN, make(c), make(s))


def design() -> None:
    """ORB-30: the semianalytical theory DSST with the zonal terms J2 to J20 and J2 squared: the axis and inclination at
    which a track repeats, and the eccentricity at which the perigee stays at 90 deg."""
    from org.orekit.forces.gravity.potential import GravityFieldFactory
    from org.orekit.propagation import PropagationType
    from org.orekit.propagation.semianalytical.dsst.forces import DSSTJ2SquaredClosedForm, DSSTZonal, ZeisModel
    from org.orekit.propagation.semianalytical.dsst.utilities import AuxiliaryElements

    field = GravityFieldFactory.getUnnormalizedProvider(zonals(20))
    forces, gm = [DSSTZonal(field), DSSTJ2SquaredClosedForm(ZeisModel(), field)], field.getMu()
    when, turn = date("2026-03-01T00:00:00"), 7.292115e-5  # [rad/s] of the Earth
    sun = 2.0 * math.pi / (365.2421897 * 86400.0)  # [rad/s] of the mean Sun

    def rates(axis: float, e: float, i: float) -> tuple[float, float, float]:
        """Of the node, of the perigee, and of the angle from the node [rad/s], with the perigee at 90 deg."""
        path = KeplerianOrbit(axis, e, i, math.pi / 2.0, 0.0, 0.0, PositionAngleType.MEAN, FramesFactory.getGCRF(), when, gm)
        state, total = SpacecraftState(path), [0.0] * 6
        for force in forces:
            auxiliary = AuxiliaryElements(state.getOrbit(), 1)
            values = force.getParameters(when)
            force.initializeShortPeriodTerms(auxiliary, PropagationType.MEAN, values)
            total = [x + float(y) for x, y in zip(total, force.getMeanElementRate(state, auxiliary, values), strict=True)]
        k, h, q, p = path.getEquinoctialEx(), path.getEquinoctialEy(), path.getHx(), path.getHy()
        node = (q * total[4] - p * total[3]) / (q * q + p * p)
        perigee = (k * total[2] - h * total[1]) / (k * k + h * h) - node
        return node, perigee, math.sqrt(gm / axis ** 3) + total[5] - node

    def root(value, low: float, high: float) -> float:
        below = value(low)
        for _ in range(60):
            middle = (low + high) / 2.0
            low, high = (middle, high) if (value(middle) > 0) == (below > 0) else (low, middle)
        return (low + high) / 2.0

    repeats, still = [], 1e-5
    for revolutions, days, inclination in cases.DESIGNS["repeat"]:
        def inclined(axis: float, given=inclination) -> float:
            return math.radians(given) if given else root(lambda i: rates(axis, still, i)[0] - sun, 1.6, 1.9)

        def miss(axis: float, wanted=revolutions / days) -> float:
            node, _, along = rates(axis, still, inclined(axis))
            return along / (turn - node) - wanted

        axis = root(miss, 6.6e6, 8.2e6)
        repeats.append([axis / 1e3, math.degrees(inclined(axis))])
    frozen = [root(lambda e, a=6378136.3 + height * 1e3, i=inclination: rates(a, e, math.radians(i))[1], 1e-5, 5e-3)
              for height, inclination in cases.DESIGNS["frozen"]]
    write("orekit_design", cases.DESIGNS, {"repeat": repeats, "frozen": frozen},
          "mean semi-major axis [km] and inclination [deg]; mean eccentricity")


def j2_field():
    from org.orekit.forces.gravity import HolmesFeatherstoneAttractionModel

    return HolmesFeatherstoneAttractionModel(itrf(), zonals(2))


def decay() -> None:
    """ORB-31: orbits that are integrated in full down to a height of 120 km: J2 and the air, which turns with the Earth."""
    from org.orekit.data import DataSource
    from org.orekit.forces.drag import DragForce, IsotropicDrag
    from org.orekit.models.earth.atmosphere import NRLMSISE00, SimpleExponentialAtmosphere
    from org.orekit.models.earth.atmosphere.data import CssiSpaceWeatherData
    from org.orekit.propagation.events import AltitudeDetector
    from org.orekit.propagation.numerical import NumericalPropagator

    results, earth = {}, OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    for name, case in cases.DECAYS.items():
        air = SimpleExponentialAtmosphere(earth, cases.AIR["density"], cases.AIR["height_m"], cases.AIR["scale_m"]) \
            if case["air"] == "exponential" else \
            NRLMSISE00(CssiSpaceWeatherData(DataSource(str(observed_weather()))), CelestialBodyFactory.getSun(), earth)
        path = NumericalPropagator(DormandPrince853Integrator(1e-3, 120.0, 1e-3, 1e-6))
        path.setOrbitType(OrbitType.CARTESIAN)
        path.addForceModel(j2_field())
        path.addForceModel(DragForce(air, IsotropicDrag(1000.0 * case["area_m2_kg"], 1.0)))
        path.setInitialState(SpacecraftState(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])).withMass(1000.0))
        path.addEventDetector(AltitudeDetector(120e3, earth))
        start = date(case["epoch_utc"])
        results[name] = float(path.propagate(start.shiftedBy(400 * 86400.0)).getDate().durationFrom(start)) / 86400.0
        print(name, results[name])
    write("orekit_decay", {"cases": cases.DECAYS, "air": cases.AIR}, results, "days to a height of 120 km")


def knowledge() -> None:
    """ORB-32: the covariance of a least-squares orbit from Orekit's own derivatives of the state and of each measurement."""
    import numpy as np
    from org.orekit.estimation.measurements import (AngularAzEl, GroundStation, ObservableSatellite, Range, RangeRate)
    from org.orekit.propagation.numerical import NumericalPropagator

    case = cases.KNOWLEDGE
    path = NumericalPropagator(DormandPrince853Integrator(1e-3, 120.0, 1e-4, 1e-7))
    path.setOrbitType(OrbitType.CARTESIAN)
    path.addForceModel(j2_field())
    path.setInitialState(SpacecraftState(orbit(case["epoch_utc"], case["r_km"], case["v_km_s"])))
    derivatives = path.setupMatricesComputation("of the state", None, None)
    earth, one = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf()), ObservableSatellite(0)
    stations = [GroundStation(TopocentricFrame(earth, GeodeticPoint(math.radians(lat), math.radians(lon), height), name))
                for name, lat, lon, height in case["stations"]]
    start, steps, states = date(case["epoch_utc"]), round(case["seconds"] / case["step_s"]), []
    for station in stations:  # the axes of the Earth are not estimated, but Orekit wants a date for them
        for part in ("PrimeMeridianOffset", "PolarOffsetX", "PolarOffsetY"):
            getattr(station, f"get{part}Driver")().setReferenceDate(start)
    for k in range(steps + 1):
        state = path.propagate(start.shiftedBy(k * case["step_s"])) if k else path.getInitialState()
        since = np.eye(6) if not k else np.array([list(row) for row in derivatives.getStateTransitionMatrix(state).getData()])
        states.append((k * case["step_s"], state, since))

    def rows(measured, state) -> "np.ndarray":
        return np.array([list(row) for row in measured.estimate(0, 0, [state]).getStateDerivatives(0)])

    results = {}
    for name, tracking in case["tracking"].items():
        count = 6 + len(stations)
        known = np.diag([case["position_m"] ** -2] * 3 + [case["velocity_m_s"] ** -2] * 3 +
                        [tracking.get("range_bias_m", 1.0) ** -2] * len(stations))
        for seconds, state, since in states:
            if seconds > case["tracked_s"]:
                break
            when = state.getDate()
            if "gnss_m" in tracking:
                part = np.hstack([since[:3], np.zeros((3, len(stations)))])
                known += part.T @ part / tracking["gnss_m"] ** 2
                continue
            for number, station in enumerate(stations):
                position = state.getPVCoordinates().getPosition()
                elevation = station.getBaseFrame().getTrackingCoordinates(position, state.getFrame(), when).getElevation()
                if elevation < math.radians(case["lowest_deg"]):
                    continue
                if "range_m" in tracking:
                    part = np.zeros((1, count))
                    part[:, :6] = rows(Range(station, False, when, 1e6, 1.0, 1.0, one), state) @ since
                    part[0, 6 + number] = 1.0
                    known += part.T @ part / tracking["range_m"] ** 2
                    part = np.zeros((1, count))
                    part[:, :6] = rows(RangeRate(station, when, 0.0, 1.0, 1.0, False, one), state) @ since
                    known += part.T @ part / tracking["range_rate_m_s"] ** 2
                else:
                    angles = rows(AngularAzEl(station, when, [0.0, 0.0], [1.0, 1.0], [1.0, 1.0], one), state) @ since
                    angles[0] *= math.cos(elevation)  # across the line of sight
                    part = np.hstack([angles, np.zeros((2, len(stations)))])
                    known += part.T @ part / math.radians(tracking["angle_deg"]) ** 2
        first = np.linalg.inv(known)[:6, :6]
        found = []
        for seconds, state, since in states:
            if seconds not in (case["tracked_s"], case["seconds"]):
                continue
            r, v = (np.array(numbers(x)) for x in (state.getPVCoordinates().getPosition(), state.getPVCoordinates().getVelocity()))
            up, across = r / np.linalg.norm(r), np.cross(r, v) / np.linalg.norm(np.cross(r, v))
            axes = np.array([up, np.cross(across, up), across])
            there = (since @ first @ since.T)[:3, :3]
            found.append(np.sqrt(np.diag(axes @ there @ axes.T)).tolist())
        results[name] = found
    write("orekit_knowledge", case, results, "one standard deviation [m] up, along and across the path, at the end of the "
          "tracking and at the end")


def keeping() -> None:
    """SKP-01: how far a geostationary orbit that is left alone turns in a year, and how its longitude speeds up;
    SKP-02: the drag along an orbit that stays at its height."""
    import numpy as np
    from org.orekit.forces.gravity import HolmesFeatherstoneAttractionModel, ThirdBodyAttraction
    from org.orekit.models.earth.atmosphere import NRLMSISE00
    from org.orekit.models.earth.atmosphere.data import CssiSpaceWeatherData
    from org.orekit.data import DataSource
    from org.orekit.propagation.numerical import NumericalPropagator

    def flown(axis_m: float, inclination: float, node: float, along: float, frame, epoch: str, field, bodies):
        path = NumericalPropagator(DormandPrince853Integrator(1e-3, 900.0, 1e-3, 1e-6))
        path.setOrbitType(OrbitType.CARTESIAN)
        path.addForceModel(HolmesFeatherstoneAttractionModel(itrf(), field))
        for body in bodies:
            path.addForceModel(ThirdBodyAttraction(body))
        first = KeplerianOrbit(axis_m, 0.0, inclination, 0.0, node, along, PositionAngleType.TRUE, frame, date(epoch),
                               GM_EARTH)
        path.setInitialState(SpacecraftState(CartesianOrbit(first.getPVCoordinates(eme2000()), eme2000(), GM_EARTH)))
        return path

    case, start = cases.GEO_YEAR, date(cases.GEO_YEAR["epoch_utc"])
    equator = FramesFactory.getTOD(IERSConventions.IERS_2010, True)
    turn = itrf().getStaticTransformTo(equator, start).transformVector(Vector3D.PLUS_I)
    there = math.radians(case["longitude_deg"]) + math.atan2(turn.getY(), turn.getX())
    bodies = [CelestialBodyFactory.getSun(), CelestialBodyFactory.getMoon()]
    path = flown(42166.2e3, 0.0, 0.0, there, equator, case["epoch_utc"], zonals(8, 8), bodies)
    days, longitudes, poles = np.arange(0.0, case["days"] + 0.1, 0.25), [], []
    for day in days:
        pv = path.propagate(start.shiftedBy(float(day) * 86400.0))
        place = np.array(numbers(pv.getPVCoordinates(itrf()).getPosition()))
        longitudes.append(math.atan2(place[1], place[0]))
        momentum = pv.getPVCoordinates(equator).getMomentum().normalize()
        poles.append([momentum.getX(), momentum.getY()])
    poles, near = np.array(poles), days <= case["fit_days"]
    # A parabola, and the daily and half-daily swing.
    day, angle = days[near], np.unwrap(longitudes)[near]
    terms = np.column_stack([np.ones_like(day), day, day ** 2 / 2.0, *(f(2.0 * math.pi * k * day) for k in (1, 2)
                                                                       for f in (np.sin, np.cos))])
    speeding = float(np.linalg.lstsq(terms, angle, rcond=None)[0][2])  # [rad/day^2]
    monthly = poles[::120]  # each 30 days
    results = {"turned_deg": math.degrees(float(np.hypot(*(poles[-1] - poles[0])))),
               "turned_by_months_deg": math.degrees(float(np.linalg.norm(np.diff(monthly, axis=0), axis=1).sum())),
               "speeding_deg_day2": math.degrees(speeding)}

    hold = cases.HOLD
    path = flown(hold["axis_km"] * 1e3, math.radians(hold["inclination_deg"]), math.radians(hold["node_deg"]), 0.0, eme2000(),
                 hold["epoch_utc"], zonals(2), [])
    earth = OneAxisEllipsoid(6378137.0, EARTH_FLATTENING, itrf())
    air = NRLMSISE00(CssiSpaceWeatherData(DataSource(str(observed_weather()))), CelestialBodyFactory.getSun(), earth)
    start, step, total = date(hold["epoch_utc"]), 120.0, 0.0
    for k in range(round(hold["days"] * 86400.0 / step)):
        state = path.propagate(start.shiftedBy(k * step))
        pv, when = state.getPVCoordinates(), state.getDate()
        through = air.getVelocity(when, pv.getPosition(), eme2000()).subtract(pv.getVelocity()).negate()
        density = air.getDensity(when, pv.getPosition(), eme2000())
        total += step * density * through.getNorm() * through.dotProduct(pv.getVelocity().normalize())
    results["hold_m_s"] = 0.5 * hold["drag_coeff"] * hold["area_m2"] / hold["mass_kg"] * float(total)
    write("orekit_keeping", {"year": case, "hold": hold}, results, "turn of the orbit's pole in a year, its acceleration in "
          "longitude, and the speed that drag takes at a constant height")


def refound() -> None:
    """ORB-33: the path of two lines."""
    from org.orekit.propagation.analytical.tle import TLE, TLEPropagator

    case = cases.REFOUND
    line = TLE(*cases.TLES[case["tle"]][:2])
    path, rows = TLEPropagator.selectExtrapolator(line), []
    for k in range(round(case["seconds"] / case["step_s"]) + 1):
        pv = path.getPVCoordinates(line.getDate().shiftedBy(k * case["step_s"]), eme2000())
        rows.append([*numbers(pv.getPosition()), *numbers(pv.getVelocity())])
    write("orekit_refound", case, rows, "states in EME2000 [m, m/s] from the epoch of the lines on, a step apart")


JOBS = {"sweep": sweep, "timeline": timeline, "pushes": pushes, "keeping": keeping, "kepler": kepler, "lyapunovs": lyapunovs, "design": design, "decay": decay, "knowledge": knowledge, "refound": refound, "files": files, "windows": windows, "beta": beta, "crosslink": crosslink, "outages": outages, "density": density, "faces": faces, "guidance": guidance, "magnetometer": magnetometer, "fields": fields, "lambert": lambert, "earthshine": earthshine, "eclipses": eclipses, "tle": tle, "walker": walker, "halos": halos, "relative": relative, "station": station, "payloads": payloads,
        "times": times}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS))
    options = parser.parse_args()
    global DATA
    DATA = options.data.resolve()
    DataContext.getDefault().getDataProvidersManager().addProvider(DirectoryCrawler(File(str(DATA))))
    for name in options.only or JOBS:
        JOBS[name]()


if __name__ == "__main__":
    main()
