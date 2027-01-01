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
"""References for the thermal analysis: ngspice (BSD) for a network, by the
likeness of heat and charge; CalculiX (GPL, only its results are kept) for
the conduction in a sheet and for two plates that heat each other; and
pyViewFactor (MIT) for the view factors.

    python thermal_refs.py --bin <folder of ngspice and ccx> [--only network plates exchange shell sphere]"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

import numpy as np
import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

MADE_WITH = "thermal_refs.py"
SIGMA = 5.670374419e-8  # [W/(m^2 K^4)]
ZERO_C = 273.15  # [K]
BIN = Path()


def run(program: str, *arguments: str, folder: Path, check: bool = True) -> str:
    done = subprocess.run([str(BIN / program), *arguments], cwd=folder, capture_output=True, text=True, timeout=600)
    if check and done.returncode:
        raise RuntimeError(f"{program}: {done.stdout[-2000:]}{done.stderr[-2000:]}")
    return done.stdout + done.stderr


# -- ngspice ----------------------------------------------------------------------------------------------------


def network() -> None:
    """THM-01: volts are kelvins, amperes watts, and farads joules per kelvin."""
    case, lines = cases.NETWORK, ["* a thermal network"]
    light = f"{case['flux_w_m2']}*max(0, sin(6.283185307179586*time/{case['period_s']}))"
    for name, box in case["boxes"].items():
        area = box["edge_m"] ** 2
        heat = (f"{box['absorptance'] * area}*{light} + {box['power_w']} + {box['emissivity'] * area * case['infrared_w_m2']}"
                f" - {box['emissivity'] * 6.0 * area * SIGMA}*V({name})^4")
        if "cp_table" in box:  # the stored heat [kJ] is the unknown, and the temperature follows from it
            (t0, c0), (t1, c1) = box["cp_table"]
            slope, t0 = (c1 - c0) / (t1 - t0), t0 + ZERO_C
            mass, first = box["mass_kg"], case["start_k"] - t0
            start = box["mass_kg"] * (c0 * first + 0.5 * slope * first ** 2) / 1e3
            lines += [f"C{name} h{name} 0 1000 IC={start}", f"B{name} 0 h{name} I={heat} + I(V{name})",
                      f"Bt{name} x{name} 0 V={t0} + (sqrt({c0}^2 + 2*{slope}*V(h{name})*1000/{mass}) - {c0})/{slope}",
                      f"V{name} {name} x{name} 0"]
        else:
            lines += [f"C{name} {name} 0 {box['capacity_j_k']} IC={case['start_k']}", f"B{name} 0 {name} I={heat}"]
    a, b, conductance = case["value"]
    lines.append(f"R1 {a} {b} {1.0 / conductance}")
    a, b, area, coefficient = case["contact"]
    lines.append(f"R2 {a} {b} {1.0 / (area * coefficient)}")
    rod, (a, b) = case["material"], case["material"]["ends"]
    (t0, k0), (t1, k1) = rod["table"]
    lines.append(f"B3 {a} {b} I=(V({a})-V({b}))*{rod['section_m2'] / rod['length_m']}*({k0} + {(k1 - k0) / (t1 - t0)}"
                 f"*((V({a})+V({b}))/2 - {t0 + ZERO_C}))")
    pipe, (a, b) = case["pipe"], case["pipe"]["ends"]
    low, high = (x + ZERO_C for x in pipe["range_c"])
    hot = f"max(V({a}),V({b}))"
    works = f"(0.5+0.5*tanh(({hot}-{low})/0.02))*(0.5+0.5*tanh(({high}-{hot})/0.02))"
    lines.append(f"B4 {a} {b} I=(V({a})-V({b}))*({pipe['off_w_k']} + {pipe['on_w_k'] - pipe['off_w_k']}*{works})")
    a, b, area = case["link"]
    lines.append(f"B5 {a} {b} I={area * SIGMA}*(V({a})^4-V({b})^4)")
    heater = case["heater"]
    on, off = heater["on_c"] + ZERO_C, heater["off_c"] + ZERO_C
    lines += [f"Bs sense 0 V=-V({heater['node']})", "Vone one 0 1", "Sh one on sense 0 thermostat OFF", "Rh on 0 1000",
              f".model thermostat SW(VT={-(on + off) / 2} VH={(off - on) / 2} RON=1e-3 ROFF=1e9)",
              f"B6 0 {heater['node']} I={heater['power_w']}*(V(on) > 0.5 ? 1 : 0)"]
    names = " ".join(f"v({name})" for name in case["boxes"])
    lines += [".options reltol=1e-6 abstol=1e-6 vntol=1e-5 method=gear", f".tran 2 {case['seconds']} 0 2 uic", ".control",
              "set wr_singlescale", "set numdgt=10", "run", f"wrdata out.txt {names} v(on)", ".endc", ".end"]
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "net.cir").write_text("\n".join(lines) + "\n")
        said = run("ngspice", "-b", "net.cir", folder=Path(folder))
        if not (Path(folder) / "out.txt").exists():
            raise RuntimeError(said[-3000:])
        table = np.loadtxt(Path(folder) / "out.txt")
        of = re.search(r"ngspice-(\d+)", said + run("ngspice", "--version", folder=Path(folder)))
    times = np.arange(0.0, case["seconds"] + 1.0, case["sample_s"])
    rows = np.column_stack([times, *(np.interp(times, table[:, 0], table[:, k]) for k in range(1, table.shape[1] - 1))])
    duty = float(np.trapezoid((table[:, -1] > 0.5).astype(float), table[:, 0]) / case["seconds"])
    reference_file.write("ngspice_network", f"ngspice {of.group(1)}", MADE_WITH, case, {"rows": rows, "heater_duty": duty},
                         f"time [s], temperature [K] of {', '.join(case['boxes'])}")


def controls() -> None:
    """THM-08: as THM-01. A blanket is an outer foil of its own, that stores almost no heat, and the radiation between it and
    the box."""
    case, lines = cases.CONTROLS, ["* heaters and blankets"]
    light = f"{case['flux_w_m2']}*max(0, sin(6.283185307179586*time/{case['period_s']}))"
    for name, box in case["boxes"].items():
        area, start = box["edge_m"] ** 2 * box.get("area_scale", 1.0), box["start_c"] + ZERO_C
        skin = f"{name}_foil" if "blanket" in box else name
        lines += [f"C{name} {name} 0 {box['mass_kg'] * box['cp']} IC={start}", f"Bp{name} 0 {name} I={box['power_w']}"]
        for side in range(6):  # the sides see different light, so each has its own foil
            face = f"{skin}{side}" if "blanket" in box else name
            heat = {0: f"{box['absorptance'] * area}*{light}", 1: f"{box['emissivity'] * area * case['infrared_w_m2']}"}.get(side, "0")
            lines.append(f"B{name}{side} 0 {face} I={heat} - {box['emissivity'] * area * SIGMA}*V({face})^4")
            if face != name:
                lines += [f"C{face} {face} 0 0.05 IC={start - 50.0}",
                          f"Bl{face} {name} {face} I={box['blanket'] * area * SIGMA}*(V({name})^4-V({face})^4)"]
    a, b, rod = case["rod"]
    lines.append(f"R1 {a} {b} {rod['length_m'] / (rod['conductivity_w_m_k'] * rod['section_m2'])}")
    a, b, conductance = case["value"]
    lines.append(f"R2 {a} {b} {1.0 / conductance}")
    for name, heater in case["heaters"].items():
        if not heater.get("enabled", True):
            continue
        on, off = (x + ZERO_C for x in heater.get("backup_c", (heater["on_c"], heater["off_c"])))  # stuck: the backup switches
        lines += [f"Bs{name} s{name} 0 V=-V({heater.get('sensor', heater['node'])})", f"Vone{name} one{name} 0 1",
                  f"S{name} one{name} on{name} s{name} 0 t{name} {'ON' if 'backup_c' in heater else 'OFF'}", f"Rh{name} on{name} 0 1000",
                  f".model t{name} SW(VT={-(on + off) / 2} VH={(off - on) / 2} RON=1e-3 ROFF=1e9)",
                  f"Bh{name} 0 {heater['node']} I={heater['power_w'] * heater.get('duty', 1.0)}*(V(on{name}) > 0.5 ? 1 : 0)"]
    names = [f"v({name})" for name in case["boxes"]] + [f"v(on{name})" for name, h in case["heaters"].items() if h.get("enabled", True)]
    lines += [".options reltol=1e-6 abstol=1e-6 vntol=1e-5 method=gear", f".tran 2 {case['seconds']} 0 2 uic", ".control",
              "set wr_singlescale", "set numdgt=10", "run", f"wrdata out.txt {' '.join(names)}", ".endc", ".end"]
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "net.cir").write_text("\n".join(lines) + "\n")
        said = run("ngspice", "-b", "net.cir", folder=Path(folder))
        if not (Path(folder) / "out.txt").exists():
            raise RuntimeError(said[-3000:])
        table = np.loadtxt(Path(folder) / "out.txt")
        of = re.search(r"ngspice-(\d+)", said + run("ngspice", "--version", folder=Path(folder)))
    times, count = np.arange(0.0, case["seconds"] + 1.0, case["sample_s"]), len(case["boxes"])
    rows = np.column_stack([times, *(np.interp(times, table[:, 0], table[:, k + 1]) for k in range(count))])
    duty = [float(np.trapezoid((table[:, k] > 0.5).astype(float), table[:, 0]) / case["seconds"])
            for k in range(count + 1, table.shape[1])]
    reference_file.write("ngspice_controls", f"ngspice {of.group(1)}", MADE_WITH, case, {"rows": rows, "heater_duty": duty},
                         f"time [s], temperature [K] of {', '.join(case['boxes'])}")


def schedule() -> None:
    """THM-07: a source that follows a table and starts again."""
    case, points = cases.SCHEDULE, []
    for turn in range(math.ceil(case["seconds"] / case["repeat_s"]) + 1):
        begin = turn * case["repeat_s"]
        points += [f"{begin + t + (1e-3 if turn and not t else 0.0)} {case['power_w'] * f}" for t, f in case["table"]]
        points.append(f"{begin + case['repeat_s']} {case['power_w'] * case['table'][-1][1]}")
    lines = ["* a box in the dark", f"C1 box 0 {case['capacity_j_k']} IC={case['start_k']}", f"I1 0 box PWL({' '.join(points)})",
             f"B1 box 0 I={case['emissivity'] * 6.0 * case['edge_m'] ** 2 * SIGMA}*V(box)^4",
             ".options reltol=1e-7 abstol=1e-7 vntol=1e-6", f".tran 2 {case['seconds']} 0 2 uic", ".control",
             "set wr_singlescale", "set numdgt=10", "run", "wrdata out.txt v(box)", ".endc", ".end"]
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "s.cir").write_text("\n".join(lines) + "\n")
        said = run("ngspice", "-b", "s.cir", folder=Path(folder))
        if not (Path(folder) / "out.txt").exists():
            raise RuntimeError(said[-3000:])
        table = np.loadtxt(Path(folder) / "out.txt")
        of = re.search(r"ngspice-(\d+)", said + run("ngspice", "--version", folder=Path(folder)))
    times = np.arange(0.0, case["seconds"] + 1.0, case["sample_s"])
    reference_file.write("ngspice_schedule", f"ngspice {of.group(1)}", MADE_WITH, case,
                         {"rows": np.column_stack([times, np.interp(times, table[:, 0], table[:, 1])])}, "time [s], temperature [K]")


def circuits() -> None:
    """FIL-05: a coil and a motor's winding, each a resistor and an inductor (and the voltage that the turning motor makes)."""
    case, results = cases.CIRCUITS, {}
    period = case["period_s"]
    for name in ("coil", "motor"):
        part, points = case[name], []
        for k, volts in enumerate(part["volts"]):  # 1 ns to go from one voltage to the next
            points += [f"{k * period + (1e-9 if k else 0.0):.12g} {volts}", f"{(k + 1) * period:.12g} {volts}"]
        seconds = len(part["volts"]) * period
        lines = [f"* {name}", f"V1 a 0 PWL({' '.join(points)})", f"R1 a b {part['ohm']}", f"L1 b c {part['henry']} IC=0",
                 f"V2 c 0 {part.get('ke', 0.0) * part.get('rad_s', 0.0)}", "Ci q 0 1 IC=0", "Bq 0 q I=I(V2)",
                 ".options reltol=1e-7 abstol=1e-12", f".tran 1e-7 {seconds} 0 1e-6 uic", ".control", "set wr_singlescale",
                 "set numdgt=12", "run", "wrdata out.txt i(v2) v(q)", ".endc", ".end"]
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "c.cir").write_text("\n".join(lines) + "\n")
            said = run("ngspice", "-b", "c.cir", folder=Path(folder))
            if not (Path(folder) / "out.txt").exists():
                raise RuntimeError(said[-3000:])
            table = np.loadtxt(Path(folder) / "out.txt")
            of = re.search(r"ngspice-(\d+)", said + run("ngspice", "--version", folder=Path(folder)))
        ends = (np.arange(len(part["volts"])) + 1) * period
        charge = np.interp(ends, table[:, 0], table[:, 2])
        results[name] = {"end_a": np.interp(ends, table[:, 0], table[:, 1]),
                         "mean_a": np.diff(np.concatenate([[0.0], charge])) / period}
    reference_file.write("ngspice_circuits", f"ngspice {of.group(1)}", MADE_WITH, case, results,
                         "current [A] at the end of each step, and its mean over the step")


# -- CalculiX ---------------------------------------------------------------------------------------------------

#: The corners of a brick's faces in CalculiX, with the outward direction of each (axis, side).
FACES = {(2, 0): 1, (2, 1): 2, (1, 0): 3, (0, 1): 4, (1, 1): 5, (0, 0): 6}


class Bricks:
    """A mesh of bricks made from boxes of a grid."""

    def __init__(self) -> None:
        self.nodes, self.elements = {}, []

    def add(self, xs, ys, zs, keep=lambda i, j, k: True) -> dict:
        """The bricks of a grid, and their numbers by place in the grid."""
        made = {}
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                for k in range(len(zs) - 1):
                    if keep(i, j, k):
                        corners = [(xs[i + a], ys[j + b], zs[k + c]) for c in (0, 1)
                                   for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                        self.elements.append([self.nodes.setdefault(tuple(round(x, 9) for x in p), len(self.nodes) + 1)
                                              for p in corners])
                        made[i, j, k] = len(self.elements)
        return made

    def deck(self, conductivity: float, density: float, heat: float) -> list[str]:
        return ["*NODE, NSET=ALL", *(f"{n},{p[0]},{p[1]},{p[2]}" for p, n in self.nodes.items()),
                "*ELEMENT, TYPE=C3D8, ELSET=BODY", *(",".join(map(str, [k + 1, *e])) for k, e in enumerate(self.elements)),
                "*MATERIAL, NAME=M", "*CONDUCTIVITY", str(conductivity), "*DENSITY", str(density), "*SPECIFIC HEAT", str(heat),
                "*SOLID SECTION, ELSET=BODY, MATERIAL=M", "*PHYSICAL CONSTANTS, ABSOLUTE ZERO=0, STEFAN BOLTZMANN="
                f"{SIGMA}"]


def solved(deck: list[str]) -> dict[int, float]:
    """The last temperature [K] of each node."""
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "job.inp").write_text("\n".join(deck) + "\n")
        said = run("ccx", "job", folder=Path(folder))
        if "*ERROR" in said:
            raise RuntimeError(said[-2000:])
        text = (Path(folder) / "job.dat").read_text()
    last = text[text.rindex("temperatures"):].splitlines()[1:]
    return {int(line.split()[0]): float(line.split()[1]) for line in last if line.strip()}


def ccx_version() -> str:
    return "CalculiX " + re.search(r"(\d+\.\d+)", run("ccx", "-v", folder=Path("/tmp"), check=False)).group(1)


def shell() -> None:
    """THM-02: the temperature of the outside of a hollow box at the middle of each piece of the app's mesh."""
    case, made = cases.SHELL, Bricks()
    thickness = case["thickness_m"]
    lines = [np.array([-e / 2, *np.linspace(-e / 2 + thickness, e / 2 - thickness, round(e / case["fine_m"]) + 1), e / 2])
             for e in case["edges_m"]]
    size = [len(x) - 1 for x in lines]
    grid = made.add(*lines, keep=lambda *at: any(at[a] in (0, size[a] - 1) for a in range(3)))
    loads = [[], []]
    for at, number in grid.items():
        for (axis, side), face in FACES.items():
            if at[axis] == (0 if side == 0 else size[axis] - 1):
                loads[1].append(f"{number},R{face},0.,{case['emissivity']}")
                if (axis, side) == (0, 1):
                    loads[0].append(f"{number},S{face},{case['absorptance'] * case['flux_w_m2']}")
    body = made.deck(case["conductivity_w_m_k"], case["density_kg_m3"], case["specific_heat_j_kg_k"])
    push = ["*DFLUX", *loads[0], "*RADIATE", *loads[1], "*NODE PRINT, NSET=ALL", "NT", "*END STEP"]
    begin = ["*INITIAL CONDITIONS, TYPE=TEMPERATURE", f"ALL,{case['start_k']}"]
    where = np.array(list(made.nodes))
    results = {}
    for name, step in (("steady", ["*STEP, INC=100", "*HEAT TRANSFER, STEADY STATE", "1,1"]),
                       ("transient", ["*STEP, INC=10000", "*HEAT TRANSFER, DIRECT", f"10,{case['seconds']}"])):
        found = solved([*body, *begin, *step, *push])
        heat = np.array([found[n] for n in made.nodes.values()])
        rows = []
        for axis in range(3):
            others = [a for a in range(3) if a != axis]
            for side in (-1.0, 1.0):
                place = side * case["edges_m"][axis] / 2
                on = np.abs(where[:, axis] - place) < 1e-9
                axes = [np.unique(where[on][:, a]) for a in others]
                values = np.empty([len(x) for x in axes])
                index = [np.searchsorted(x, where[on][:, a]) for x, a in zip(axes, others, strict=True)]
                values[tuple(index)] = heat[on]
                centers = [np.arange(round(case["edges_m"][a] / case["element_m"])) * case["element_m"]
                           + case["element_m"] / 2 - case["edges_m"][a] / 2 for a in others]
                for u in centers[0]:
                    for v in centers[1]:
                        line = [np.interp(v, axes[1], values[i]) for i in range(len(axes[0]))]
                        point = [0.0] * 3
                        point[axis], point[others[0]], point[others[1]] = place, u, v
                        rows.append([*point, float(np.interp(u, axes[0], line))])
        results[name] = rows
    reference_file.write("calculix_shell", ccx_version(), MADE_WITH, case, results, "place [m], temperature [K]")


def exchange() -> None:
    """THM-04: two plates of 10 mm that shine on each other; the heat goes into the lower one."""
    case, made = cases.EXCHANGE, Bricks()
    edge, thickness, gap = case["edge_m"], case["thickness_m"], case["gap_m"]
    across = np.linspace(-edge / 2, edge / 2, case["elements"] + 1)
    plates = [made.add(across, across, np.array([z, z + thickness])) for z in (0.0, thickness + gap)]
    radiate, flux = [], []
    last = case["elements"] - 1
    for which, plate in enumerate(plates):
        for at, number in plate.items():
            for (axis, side), face in FACES.items():
                if axis == 2 or at[axis] == (0 if side == 0 else last):
                    facing = axis == 2 and side == 1 - which
                    radiate.append(f"{number},R{face}{'CR' if facing else ''},0.,{case['emissivity']}")
            if which == 0:
                flux.append(f"{number},BF,{case['power_w'] / (edge * edge * thickness)}")
    body = made.deck(1e5, 2700.0, 900.0)
    found = solved([*body, "*INITIAL CONDITIONS, TYPE=TEMPERATURE", "ALL,250.", "*STEP, INC=100",
                    "*HEAT TRANSFER, STEADY STATE", "1,1", "*DFLUX", *flux, "*RADIATE", *radiate, "*NODE PRINT, NSET=ALL",
                    "NT", "*END STEP"])
    heat = {n: p[2] for p, n in made.nodes.items()}
    means = [float(np.mean([found[n] for n, z in heat.items() if (z > gap / 2) == upper])) for upper in (False, True)]
    reference_file.write("calculix_exchange", ccx_version(), MADE_WITH, case, {"temperatures_k": means},
                         "temperature [K] of the heated plate and of the other")


# -- pyViewFactor -----------------------------------------------------------------------------------------------


def plates() -> None:
    import pyvista as pv
    from pyviewfactor import compute_viewfactor

    found = {}
    for name, (first, second, place, turn) in cases.PLATES.items():
        half = 0.005  # [m] the surfaces that face each other are not at the middle of the plates
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        turned = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        one = np.array([[x * first[0] / 2, y * first[1] / 2, half] for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        two = np.array([turned @ [x * second[0] / 2, y * second[1] / 2, -half] + place
                        for x, y in ((-1, -1), (-1, 1), (1, 1), (1, -1))])
        cells = [pv.PolyData(p, faces=[4, 0, 1, 2, 3]) for p in (one, two)]
        areas = [first[0] * first[1], second[0] * second[1]]
        forward = [float(compute_viewfactor(cells[a], cells[b])) for a, b in ((1, 0), (0, 1))]  # from the second it takes
        found[name] = {"values": forward, "areas_m2": areas}
    reference_file.write("pyviewfactor_plates", f"pyViewFactor {version('pyviewfactor')}", MADE_WITH, cases.PLATES, found,
                         "the two view factors between the plates of each pair, and the plates' areas")


def sphere() -> None:
    """THM-05: the part of a sphere in front of a plate, cut into small cells."""
    import pyvista as pv
    from pyviewfactor import compute_viewfactor

    rows, size = [], 1e-4
    for distance in cases.SPHERE["distances"]:
        reach = math.acos(1.0 / distance)  # the edge of what can be seen, from the plate's direction
        for degrees in cases.SPHERE["angles_deg"]:
            tilt = math.radians(degrees)
            normal, side = np.array([math.sin(tilt), 0.0, -math.cos(tilt)]), np.array([math.cos(tilt), 0.0, math.sin(tilt)])
            other, center = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, distance])
            plate = np.array([center + size * (a * side + b * other) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            if np.cross(plate[1] - plate[0], plate[2] - plate[1]) @ normal < 0:
                plate = plate[::-1]
            plate_cell = pv.PolyData(plate, faces=[4, 0, 1, 2, 3])
            total, parts, rings = 0.0, 60, 30
            for i in range(rings):
                for j in range(parts):
                    low, high = reach * np.array([i, i + 1]) / rings
                    a, b = 2 * math.pi * np.array([j, j + 1]) / parts
                    corners = np.array([[math.sin(p) * math.cos(q), math.sin(p) * math.sin(q), math.cos(p)]
                                        for p, q in ((low, a), (high, a), (high, b), (low, b))])
                    above = (corners - center) @ normal
                    if above.max() <= 0.0:
                        continue
                    corners = clipped(corners, above)
                    cell = pv.PolyData(corners, faces=[len(corners), *range(len(corners))])
                    total += float(compute_viewfactor(cell, plate_cell))
            rows.append([distance, degrees, total])
    reference_file.write("pyviewfactor_sphere", f"pyViewFactor {version('pyviewfactor')}", MADE_WITH, cases.SPHERE,
                         {"rows": rows}, "distance [radii], angle of the plate's normal to the center [deg], view factor")


def clipped(corners: np.ndarray, above: np.ndarray) -> np.ndarray:
    """The part of a polygon in front of a plane."""
    out = []
    for k in range(len(corners)):
        p, q, a, b = corners[k], corners[(k + 1) % len(corners)], above[k], above[(k + 1) % len(corners)]
        if a > 0:
            out.append(p)
        if a * b < 0:
            out.append(p + (q - p) * a / (a - b))
    found = np.array(out)
    return found[np.linalg.norm(found - np.roll(found, 1, axis=0), axis=1) > 1e-12]


JOBS = {"controls": controls, "schedule": schedule, "circuits": circuits, "exchange": exchange, "network": network, "plates": plates, "shell": shell, "sphere": sphere}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bin", required=True, type=Path)
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    options = parser.parse_args()
    global BIN
    BIN = options.bin.resolve()
    for name in options.only:
        JOBS[name]()


if __name__ == "__main__":
    main()
