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
"""References from NASA's GMAT (General Mission Analysis Tool, R2026a) for the
external validation (docs/validation.md). It writes each GMAT script into a
scratch folder, runs GMAT's console program and keeps the reported numbers::

    python compliance/validation/external/gmat_refs.py --gmat /path/to/GMAT/R2026a/bin [--only name ...]

Run it in the app's environment: GMAT gets the app's gravity field files,
its GM values and its DE430 file, so a difference is one of the calculation
and not of the constants."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parents[2]
sys.path[:0] = [str(HERE), str(TOOL), str(TOOL / "tests" / "validation")]

import external_cases as cases  # noqa: E402
import reference_file  # noqa: E402

BODY = {"sun": "Sun", "mercury": "Mercury", "venus": "Venus", "earth": "Earth", "moon": "Luna",
        "mars barycenter": "Mars", "jupiter barycenter": "Jupiter"}
STATE = "sat.{cs}.X sat.{cs}.Y sat.{cs}.Z sat.{cs}.VX sat.{cs}.VY sat.{cs}.VZ"


def gm_km3_s2(body: str, central: bool = False) -> float:
    """The GM that a body pulls with from far away (Basilisk's, which the app has), or that of an orbit around it: then a
    planet has its own, without its moons, as JPL gives it (NAIF's gm_de440.tpc)."""
    from Basilisk.utilities.simIncludeGravBody import BODY_DATA

    planets = {"mercury": 22031.868551400003, "venus": 324858.592, "mars barycenter": 42828.37362069909,
               "jupiter barycenter": 126686531.9003704}
    return planets[body] if central and body in planets else BODY_DATA[body].mu / 1e9


class Gmat:
    """One GMAT installation and a scratch folder."""

    def __init__(self, bin_folder: Path):
        self.bin = bin_folder.resolve()
        self.folder = Path(tempfile.mkdtemp(prefix="gmat-refs-"))
        shown = subprocess.run(["./GmatConsole", "--version"], cwd=self.bin, capture_output=True, text=True).stdout
        build = re.search(r"Build Date:\s*(.*)", shown)
        self.program = f"GMAT {self.bin.parent.name} (build {build.group(1).strip() if build else 'unknown'})"

    def run(self, name: str, lines: list[str], report: str | None = None) -> str:
        """Run a script; the text of its report file (``<name>.txt``)."""
        script, out = self.folder / f"{name}.script", self.folder / (report or f"{name}.txt")
        text = "\n".join(lines).replace("@REPORT@", str(out)) + "\n"
        script.write_text(text, encoding="utf-8")
        done = subprocess.run(["./GmatConsole", "--run", str(script)], cwd=self.bin, capture_output=True, text=True)
        if done.returncode or not out.exists():
            raise RuntimeError(f"{name}: {done.stdout[-3000:]}")
        return out.read_text(encoding="utf-8")

    def rows(self, name: str, lines: list[str]) -> list[list[float]]:
        return [[float(x) for x in line.split()] for line in self.run(name, lines).splitlines() if line.strip()]

    def field(self, body: str, degree: int) -> Path:
        """The app's gravity field in GMAT's file format, with the app's GM and the field's own radius. GMAT takes the
        GM from this file, also where a case has a point mass."""
        from spacemissionstudio.engine.gravity_field import FIELD_FILES, field_path

        degree = max(degree, 2)
        path = self.folder / f"{body.split()[0]}_{degree}.grv"
        head = ["stk.v.4.3", f"Model {body.split()[0]}", f"Degree {degree}", f"Order {degree}",
                f"Gm {gm_km3_s2(body, central=True) * 1e9:.12e}"]
        if body not in FIELD_FILES:
            rows, radius = [], 1.0e6
        else:
            with open(field_path(body), encoding="utf-8") as file:
                radius = float(next(file).split(",")[0])
                rows = [[x.strip() for x in line.split(",")] for line in file]
        rows = [f"{r[0]} {r[1]} {r[2]} {r[3]}" for r in rows if 2 <= int(r[0]) <= degree and int(r[1]) <= degree]
        path.write_text("\n".join([*head, f"RefDistance {radius}", "Normalized Yes", "BEGIN Coefficients", *rows,
                                   "END Coefficients"]) + "\n", encoding="utf-8")
        return path


def solar_system(bodies=()) -> list[str]:
    """The app's ephemeris DE430 and its GM values. DE430 has no state for Mars and Jupiter themselves, so with
    them GMAT reads its own DE424 file (the two differ by less than a kilometre in the positions used here)."""
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile, get_path

    own = {"mars barycenter", "jupiter barycenter"} & set(bodies)
    spk = "../data/planetary_ephem/spk/DE424AllPlanets.bsp" if own else get_path(DataFile.EphemerisData.de430)
    return ["SolarSystem.EphemerisSource = 'SPICE';", f"SolarSystem.SPKFilename = '{spk}';",
            *(f"{name}.Mu = {gm_km3_s2(body)!r};" for body, name in BODY.items())]


def spacecraft(body: str, epoch_utc: str, r_km, v_km_s, mass_kg: float = 500.0) -> list[str]:
    moment = datetime.fromisoformat(epoch_utc)
    return ["Create CoordinateSystem cs;", f"cs.Origin = {BODY[body]};", "cs.Axes = MJ2000Eq;",
            "Create Spacecraft sat;", "sat.DateFormat = UTCGregorian;",
            f"sat.Epoch = '{moment.strftime('%d %b %Y %H:%M:%S.000')}';", "sat.CoordinateSystem = cs;",
            "sat.DisplayStateType = Cartesian;", f"sat.DryMass = {mass_kg!r};",
            *(f"sat.{k} = {float(v)!r};" for k, v in zip(("X", "Y", "Z", "VX", "VY", "VZ"), (*r_km, *v_km_s)))]


def force_model(gmat: Gmat, body: str, degree: int = 0, order: int | None = None, third_bodies=(), extra=()) -> list[str]:
    name = BODY[body]
    lines = ["Create ForceModel fm;", f"fm.CentralBody = {name};"]
    if body == "sun":  # GMAT gives the Sun no field file: its GM is the one set above
        lines.append("fm.PointMasses = {" + ", ".join([name, *(BODY[b] for b in third_bodies)]) + "};")
        third_bodies = ()
    else:
        lines += [f"fm.PrimaryBodies = {{{name}}};", f"fm.GravityField.{name}.PotentialFile = '{gmat.field(body, degree)}';",
                  f"fm.GravityField.{name}.Degree = {degree};",
                  f"fm.GravityField.{name}.Order = {degree if order is None else order};"]
    if third_bodies:
        lines.append("fm.PointMasses = {" + ", ".join(BODY[b] for b in third_bodies) + "};")
    return [*lines, *extra, "Create Propagator prop;", "prop.FM = fm;", "prop.Type = PrinceDormand78;",
            "prop.InitialStepSize = 10;", "prop.Accuracy = 1e-13;", "prop.MinStep = 0;", "prop.MaxStep = 2700;"]


def report_file() -> list[str]:
    return ["Create ReportFile rep;", "rep.Filename = '@REPORT@';", "rep.Precision = 16;", "rep.WriteHeaders = false;"]


def ephemeris(step_s: float, steps: int, what: str = STATE.format(cs="cs")) -> list[str]:
    return [*report_file(), "Create Variable k;", "BeginMissionSequence;", f"For k = 0:{steps}", f"  Report rep {what};",
            f"  Propagate prop(sat) {{sat.ElapsedSecs = {step_s!r}}};", "EndFor;"]


def settings(changes: dict) -> list[str]:
    """The spacecraft settings of a case in GMAT's words."""
    names = {"sat.dry_mass_kg": "DryMass", "sat.srp_area_m2": "SRPArea", "sat.srp_coeff": "Cr",
             "sat.drag_area_m2": "DragArea", "sat.drag_coeff": "Cd"}
    return [f"sat.{names[k]} = {float(v)!r};" for k, v in changes.items() if k in names]


def forces(changes: dict) -> list[str]:
    lines = []
    if changes.get("sat.enable_srp"):
        lines += ["fm.SRP = On;", "fm.SRP.Flux = 1361.0;", "fm.SRP.Nominal_Sun = 149597870.693;",
                  "fm.SRP.SRPModel = Spherical;"]
    if changes.get("sat.enable_drag"):
        model = {"jacchia_roberts": "JacchiaRoberts", "nrlmsise00": "NRLMSISE00"}[changes["space_weather.atmosphere_model"]]
        lines += [f"fm.Drag.AtmosphereModel = {model};", "fm.Drag.HistoricWeatherSource = 'CSSISpaceWeatherFile';",
                  "fm.Drag.PredictedWeatherSource = 'CSSISpaceWeatherFile';"]
    return lines


def orbits(gmat: Gmat, only) -> None:
    """ORB-01 to ORB-03: the orbits of external_cases.GMAT_ORBITS."""
    for case in cases.GMAT_ORBITS:
        if only and case.name not in only:
            continue
        lines = [*solar_system((case.central_body, *case.third_bodies)), *spacecraft(case.central_body, case.epoch_utc, case.r_km, case.v_km_s),
                 *settings(case.changes),
                 *force_model(gmat, case.central_body, case.degree, case.order, case.third_bodies, forces(case.changes)),
                 *ephemeris(case.output_step_s, round(case.hours * 3600.0 / case.output_step_s))]
        rows = gmat.rows(case.name, lines)
        reference_file.write(f"gmat_{case.name}", gmat.program, "gmat_refs.py",
                             {"epoch_utc": case.epoch_utc, "central_body": case.central_body, "r_km": case.r_km,
                              "v_km_s": case.v_km_s, "step_s": case.output_step_s},
                             {"state_km_km_s": [[float(f"{x:.10g}") for x in row] for row in rows]}, case.note)


RTN = ["Create CoordinateSystem rtn;", "rtn.Origin = Earth;", "rtn.Axes = ObjectReferenced;", "rtn.Primary = Earth;",
       "rtn.Secondary = sat;", "rtn.XAxis = R;", "rtn.ZAxis = N;"]


def impulses(gmat: Gmat, only) -> None:
    """ORB-07: burns at once in three frames."""
    case = cases.IMPULSES
    lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"]),
             *force_model(gmat, "earth"), *RTN]
    for k, (frame, dv) in enumerate(case["burns"]):
        axes = {"inertial": ["CoordinateSystem = cs"],
                "vnb": ["CoordinateSystem = Local", "Origin = Earth", "Axes = VNB"],
                "rtn": ["CoordinateSystem = rtn"]}[frame]
        lines += [f"Create ImpulsiveBurn b{k};", *(f"b{k}.{a};" for a in axes),
                  *(f"b{k}.Element{n + 1} = {x / 1000.0!r};" for n, x in enumerate(dv))]
    lines += [*report_file(), "BeginMissionSequence;"]
    step = f"Propagate prop(sat) {{sat.ElapsedSecs = {case['coast_s']!r}}};"
    for k in range(len(case["burns"])):
        lines += [step, f"Maneuver b{k}(sat);"]
        lines += [f"Report rep {STATE.format(cs='cs')};"]
    lines += [step, f"Report rep {STATE.format(cs='cs')};"]
    reference_file.write("gmat_impulses", gmat.program, "gmat_refs.py", case,
                         {"state_km_km_s": gmat.rows("impulses", lines)},
                         "the state after each burn, and one coast after the last")


def tank_and_thruster(thrust_n: float, isp_s: float, propellant_kg: float, axes: list[str], direction) -> list[str]:
    return ["Create ChemicalTank tank;", "tank.AllowNegativeFuelMass = false;", f"tank.FuelMass = {propellant_kg!r};",
            "tank.Pressure = 1500;", "tank.Temperature = 20;", "tank.RefTemperature = 20;", "tank.Volume = 2;",
            "tank.FuelDensity = 1260;", "tank.PressureModel = PressureRegulated;", "Create ChemicalThruster thr;",
            *(f"thr.{a};" for a in axes), *(f"thr.ThrustDirection{n + 1} = {x!r};" for n, x in enumerate(direction)),
            "thr.DutyCycle = 1;", "thr.ThrustScaleFactor = 1;", "thr.DecrementMass = true;", "thr.Tank = {tank};",
            "thr.GravitationalAccel = 9.80665;", f"thr.C1 = {thrust_n!r};", f"thr.K1 = {isp_s!r};",
            "sat.Tanks = {tank};", "sat.Thrusters = {thr};", "Create FiniteBurn fb;", "fb.Thrusters = {thr};"]


def finite(gmat: Gmat, only) -> None:
    """ORB-08: burns with thrust over time. GMAT's thrust turns with the velocity; the direction that stays is
    the one of the velocity at the start of the burn, which a first GMAT run gives."""
    case, results = cases.FINITE, {}
    what = STATE.format(cs="cs") + " sat.TotalMass"
    for name, direction in case["directions"].items():
        axes = ["CoordinateSystem = Local", "Origin = Earth", "Axes = VNB"]
        if name.endswith("inertial"):
            at_burn = results["vnb_frame"][0][3:6]
            size = sum(x * x for x in at_burn) ** 0.5
            axes, direction = ["CoordinateSystem = cs"], [x / size for x in at_burn]
        lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"],
                                             case["mass_kg"] - 100.0),
                 *tank_and_thruster(case["thrust_n"], case["isp_s"], 100.0, axes, direction), *force_model(gmat, "earth"),
                 *report_file(), "BeginMissionSequence;",
                 f"Propagate prop(sat) {{sat.ElapsedSecs = {case['coast_s']!r}}};", f"Report rep {what};",
                 "BeginFiniteBurn fb(sat);", f"Propagate prop(sat) {{sat.ElapsedSecs = {case['burn_s']!r}}};",
                 "EndFiniteBurn fb(sat);", f"Report rep {what};",
                 f"Propagate prop(sat) {{sat.ElapsedSecs = {case['after_s']!r}}};", f"Report rep {what};"]
        results[name] = gmat.rows(f"finite_{name}", lines)
    reference_file.write("gmat_finite_burns", gmat.program, "gmat_refs.py", case, results,
                         "state [km, km/s] and mass [kg] at the start and the end of the burn, and after the coast")


def low_thrust(gmat: Gmat, only) -> None:
    """ORB-09: a small thrust along the velocity and its normal all the time."""
    case = cases.LOW_THRUST
    lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"], case["mass_kg"]),
             *tank_and_thruster(case["thrust_n"], case["isp_s"], case["propellant_kg"],
                                ["CoordinateSystem = Local", "Origin = Earth", "Axes = VNB"], (1.0, 0.0, 0.0)),
             *force_model(gmat, "earth"), *report_file(), "Create Variable k;", "BeginMissionSequence;",
             "BeginFiniteBurn fb(sat);", f"For k = 0:{round(case['hours'] * 3600 / case['output_step_s'])}",
             f"  Report rep {STATE.format(cs='cs')} sat.TotalMass;",
             f"  Propagate prop(sat) {{sat.ElapsedSecs = {case['output_step_s']!r}}};", "EndFor;"]
    reference_file.write("gmat_low_thrust", gmat.program, "gmat_refs.py", case,
                         {"state_and_mass": gmat.rows("low_thrust", lines)}, "state [km, km/s] and mass [kg]")


STOPS = {"periapsis": "sat.Earth.Periapsis", "apoapsis": "sat.Earth.Apoapsis", "true_anomaly": "sat.Earth.TA = 200"}


def events(gmat: Gmat, only) -> None:
    """ORB-10: the time at which a propagation stops."""
    case, found = cases.EVENTS, {}
    for name, stop in STOPS.items():
        lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"]),
                 *force_model(gmat, "earth"), *report_file(), "BeginMissionSequence;",
                 f"Propagate prop(sat) {{{stop}}};", "Report rep sat.ElapsedSecs sat.cs.X sat.cs.Y sat.cs.Z;"]
        found[name] = gmat.rows(f"event_{name}", lines)[0]
    # Nodes, heights and latitudes: GMAT's own states every 5 s, and where they pass the value.
    lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"]),
             *force_model(gmat, "earth"),
             *ephemeris(5.0, 1700, "sat.ElapsedSecs sat.cs.Z sat.Earth.RMAG sat.Earth.Latitude sat.cs.X sat.cs.Y")]
    rows = gmat.rows("event_ephemeris", lines)

    def crossing(column: int, value: float, up: bool) -> float:
        for a, b in zip(rows, rows[1:]):
            x, y = a[column] - value, b[column] - value
            if (x < 0.0 <= y) if up else (x > 0.0 >= y):
                return a[0] + (b[0] - a[0]) * x / (x - y)
        raise ValueError("no crossing")

    found |= {"ascending_node": [crossing(1, 0.0, True)], "descending_node": [crossing(1, 0.0, False)],
              "distance_rising": [crossing(2, 7600.0, True)], "distance_falling": [crossing(2, 7600.0, False)],
              "latitude_northbound": [crossing(3, 30.0, True)], "latitude_southbound": [crossing(3, 30.0, False)]}
    reference_file.write("gmat_events", gmat.program, "gmat_refs.py", case, found,
                         "elapsed time [s] of each event (true anomaly 200 deg, distance 7600 km, latitude 30 deg)")


def eclipses(gmat: Gmat, only) -> None:
    """ORB-11: GMAT's EclipseLocator."""
    results = {}
    for name, case in cases.ECLIPSES.items():
        lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"]),
                 *force_model(gmat, "earth", third_bodies=("sun",)), "Create EclipseLocator el;", "el.Spacecraft = sat;",
                 "el.Filename = '@REPORT@';", "el.OccultingBodies = {Earth};", "el.StepSize = 2;",
                 "el.UseLightTimeDelay = false;", "el.UseStellarAberration = false;", "el.RunMode = Automatic;",
                 "el.UseEntireInterval = true;", "el.EclipseTypes = {'Umbra', 'Penumbra', 'Antumbra'};",
                 "BeginMissionSequence;", f"Propagate prop(sat) {{sat.ElapsedSecs = {case['hours'] * 3600.0!r}}};"]
        start, intervals = datetime.fromisoformat(case["epoch_utc"]), []
        for line in gmat.run(f"eclipse_{name}", lines).splitlines():
            found = re.match(r"(\d+ \w+ \d+ [\d:.]+)\s+(\d+ \w+ \d+ [\d:.]+)\s+[\d.]+\s+Earth\s+(\w+)", line.strip())
            if found:
                first, last = (datetime.strptime(x, "%d %b %Y %H:%M:%S.%f") for x in found.groups()[:2])
                intervals.append([found.group(3), (first - start).total_seconds(), (last - start).total_seconds()])
        results[name] = intervals
    reference_file.write("gmat_eclipses", gmat.program, "gmat_refs.py", cases.ECLIPSES, results,
                         "kind, start and end [s after the epoch] of each part of an eclipse")


def elements(gmat: Gmat, only) -> None:
    """ORB-12: classical elements, and ORB-13: Brouwer's mean elements with J2, of the states of cases.STATES."""
    names = ["SMA", "ECC", "INC", "RAAN", "AOP", "TA", "MA"]
    short = ["BrouwerShortSMA", "BrouwerShortECC", "BrouwerShortINC", "BrouwerShortRAAN", "BrouwerShortAOP",
             "BrouwerShortMA"]
    osculating, mean = [], []
    for k, (r, v) in enumerate(cases.STATES):
        for what, out, prefix in ((names, osculating, "Earth"), (short, mean, "")):
            columns = " ".join(f"sat.{prefix}.{n}" if n in ("SMA", "ECC", "TA", "MA") and prefix
                               else f"sat.{'cs.' if prefix else ''}{n}" for n in what)
            lines = [*solar_system(), *spacecraft("earth", "2026-03-01T00:00:00", r, v), *report_file(),
                     "BeginMissionSequence;", f"Report rep {columns};"]
            out.append(gmat.rows(f"elements_{k}{prefix}", lines)[0])
    reference_file.write("gmat_elements", gmat.program, "gmat_refs.py", {"states_km_km_s": cases.STATES},
                         {"osculating": osculating, "brouwer_mean_short": mean},
                         "a [km], e, i, RAAN, argument of periapsis, true and mean anomaly [deg]; the mean elements "
                         "without the true anomaly")


def transfer(gmat: Gmat, only) -> None:
    """SOL-01: GMAT's own targeter (differential corrector) finds two burns."""
    case = cases.TRANSFER
    lines = [*solar_system(), *spacecraft("earth", case["epoch_utc"], case["r_km"], case["v_km_s"]), *force_model(gmat, "earth"),
             "Create DifferentialCorrector dc;", *report_file()]
    for k in (1, 2):
        lines += [f"Create ImpulsiveBurn b{k};", f"b{k}.CoordinateSystem = Local;", f"b{k}.Origin = Earth;", f"b{k}.Axes = VNB;"]
    lines += ["BeginMissionSequence;", f"Propagate prop(sat) {{sat.ElapsedSecs = {case['first_coast_s']!r}}};", "Target dc;"]
    vary = "Vary dc(b{k}.Element1 = {guess}, {{Perturbation = 1e-5, Lower = 0, Upper = 1, MaxStep = 0.2}});"
    lines += [vary.format(k=1, guess=case["guess_m_s"][0] / 1e3), "Maneuver b1(sat);",
              f"Achieve dc(sat.Earth.RadApo = {case['apoapsis_km']!r}, {{Tolerance = 1e-6}});",
              f"Propagate prop(sat) {{sat.ElapsedSecs = {case['between_s']!r}}};",
              vary.format(k=2, guess=case["guess_m_s"][1] / 1e3), "Maneuver b2(sat);",
              f"Achieve dc(sat.Earth.SMA = {case['axis_km']!r}, {{Tolerance = 1e-6}});", "EndTarget;",
              "Report rep b1.Element1 b2.Element1 sat.Earth.RadApo sat.Earth.SMA;"]
    rows = gmat.rows("transfer", lines)
    reference_file.write("gmat_transfer", gmat.program, "gmat_refs.py", case, {"burns_m_s": [1e3 * x for x in rows[-1][:2]]},
                         "the sizes of the two burns")


JOBS = {"orbits": orbits, "transfer": transfer, "impulses": impulses, "finite": finite, "low_thrust": low_thrust, "events": events,
        "eclipses": eclipses, "elements": elements}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gmat", type=Path, required=True, help="GMAT's bin folder (it holds GmatConsole)")
    parser.add_argument("--only", nargs="*", default=(), help="names of jobs or cases (default: all)")
    args = parser.parse_args(argv)
    gmat = Gmat(args.gmat)
    for name, job in JOBS.items():
        if not args.only or name in args.only or job is orbits:
            job(gmat, () if name in args.only else args.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
