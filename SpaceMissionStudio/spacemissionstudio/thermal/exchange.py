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
"""Network exchange (thermal review R11, decisions NX-01 to NX-06): a
solved case's thermal network written for other thermal tools, and nodes
and couplings read back from CSV.

Export (:func:`write_network`) writes, for one case, the network as the
results show it (a meshed model by its named nodes):

* ``<stem>_nodes.csv``: each node's capacitance, orbit-average internal
  heat (dissipation, wheel motors), its radiation to space as ε·A
  (ESATAN's GR to space), its initial temperature, and its operating and
  survival ranges;
* ``<stem>_conductors.csv``: the linear conductors (``GL``, W/K: the
  typed conductors and the heat pipes at their operating conductance)
  and the radiative ones (``GR``, ε·A·F in m²: the radiative links, the
  ray-traced exchange and each node to ``SPACE``);
* ``<stem>_loads.csv``: the external heat absorbed by each node (solar,
  albedo and planetary infrared) and the internal heat, over the case's
  times [W];
* ``<stem>.d``: an ESATAN-TMS-style deck (``$NODES``, ``$CONDUCTORS``,
  the loads as interpolation arrays, the heaters as comments);
* ``<stem>.sinda``: a SINDA/FLUINT-style deck (``HEADER NODE DATA``,
  ``CONDUCTOR DATA`` with radiation conductors ``SIGMA*eAF``, ``ARRAY
  DATA``).

The decks are starting points for a model in those tools, written from
their published input formats; neither tool was run on them. Each deck
names SpaceMissionStudio, the spacecraft, the case and the run in its
first line; the CSV files are plain tables (the GUI writes a provenance
file beside each).

Import (:func:`read_network_csv`) reads files in the export's columns
(or a subset: a name and a capacitance per node, two nodes and a value per
conductor) into the thermal section's records."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..schema import thermal as thermal_schema
from .network import ZERO_C_K
from .solver import SIGMA

#: The formats :func:`write_network` writes.
FORMATS = ("csv", "esatan", "sinda")
SPACE = "SPACE"  # the boundary node of the radiation to space
SPACE_ID = 99999  # its number in the decks
SPACE_C = -270.15  # [degC] deep space, 3 K
_NODE_COLUMNS = ("node", "capacitance_j_k", "internal_w", "space_ea_m2", "initial_c", "operating_low_c",
                 "operating_high_c", "survival_low_c", "survival_high_c")
_CONDUCTOR_COLUMNS = ("type", "name", "node_a", "node_b", "value", "unit", "how")


class NetworkImportError(ValueError):
    """A CSV file that cannot be read as nodes or conductors; says where."""


@dataclass
class Imported:
    """What :func:`read_network_csv` read: thermal section records, and
    the rows it left out with why."""

    nodes: list = field(default_factory=list)  # ThermalNodeConfig
    conductors: list = field(default_factory=list)  # ThermalConductorConfig (kind "value")
    radiative_links: list = field(default_factory=list)  # ThermalRadiativeLinkConfig
    skipped: list = field(default_factory=list)  # "file:line: why"


def _c(kelvin: float | None) -> float | None:
    return None if kelvin is None or not math.isfinite(kelvin) else kelvin - ZERO_C_K


def _number(value: float | None) -> str:
    return "" if value is None else f"{value:.6g}"


def node_rows(case) -> list[dict]:
    """A row per node (``_NODE_COLUMNS``)."""
    net, loads = case.network, case.loads
    internal = loads.at(case.time_s, "internal").mean(axis=0) if len(case.time_s) else np.zeros(len(net.names))
    rows = []
    for i, name in enumerate(net.names):
        operating, survival = net.operating_k[i], net.survival_k[i]
        rows.append({"node": name, "capacitance_j_k": float(net.capacitance_j_k[i]),
                     "internal_w": float(net.dissipation_w[i] + internal[i]),
                     "space_ea_m2": float(loads.emission_w_k4[i] / SIGMA),
                     "initial_c": _c(float(net.initial_k[i])),
                     "operating_low_c": None if operating is None else _c(operating[0]),
                     "operating_high_c": None if operating is None else _c(operating[1]),
                     "survival_low_c": None if survival is None else _c(survival[0]),
                     "survival_high_c": None if survival is None else _c(survival[1])})
    return rows


def conductor_rows(case) -> list[dict]:
    """A row per conductor (``_CONDUCTOR_COLUMNS``): GL, then GR, then
    each node's GR to space."""
    net, loads = case.network, case.loads
    names = net.names
    rows = [{"type": "GL", "name": link.name, "node_a": names[link.i], "node_b": names[link.j],
             "value": float(link.value), "unit": "W/K", "how": link.how} for link in net.conductors]
    rows += [{"type": "GL", "name": pipe.name, "node_a": names[pipe.i], "node_b": names[pipe.j],
              "value": float(pipe.on_w_k), "unit": "W/K",
              "how": f"heat pipe: {pipe.off_w_k:g} W/K outside {_c(pipe.low_k):g} to {_c(pipe.high_k):g} degC"}
             for pipe in net.heat_pipes]
    rows += [{"type": "GR", "name": link.name, "node_a": names[link.i], "node_b": names[link.j],
              "value": float(link.value), "unit": "m2", "how": link.how or "radiative link"} for link in net.links]
    rows += [{"type": "GR", "name": f"{name} to space", "node_a": name, "node_b": SPACE,
              "value": float(loads.emission_w_k4[i] / SIGMA), "unit": "m2", "how": "external faces, e*A"}
             for i, name in enumerate(names) if loads.emission_w_k4[i] > 0]
    return rows


def load_table(case) -> tuple[list[str], np.ndarray, np.ndarray]:
    """``(node names, time [s] (k,), external + internal heat [W] (k, m))``
    on the case's times."""
    loads = case.loads
    t = case.time_s
    heat = loads.at(t, "solar") + loads.at(t, "albedo") + loads.at(t, "infrared") + loads.at(t, "internal")
    return list(case.network.names), t, heat


def _title(case, spacecraft: str, run: str) -> str:
    return (f"SpaceMissionStudio thermal network: spacecraft {spacecraft}, case {case.name}"
            + (f", run {run}" if run else ""))


def write_network(case, folder, formats=FORMATS, spacecraft: str = "", run: str = "") -> list[Path]:
    """Write ``case``'s network in ``formats`` (:data:`FORMATS`) to
    ``folder`` (module docstring). Returns the paths."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"thermal_network_{case.name}".replace(" ", "_").replace("/", "_")
    written = []
    if "csv" in formats:
        written += _write_csv(case, folder, stem)
    if "esatan" in formats:
        path = folder / f"{stem}.d"
        path.write_text(esatan_deck(case, spacecraft, run), encoding="utf-8")
        written.append(path)
    if "sinda" in formats:
        path = folder / f"{stem}.sinda"
        path.write_text(sinda_deck(case, spacecraft, run), encoding="utf-8")
        written.append(path)
    return written


def _write_csv(case, folder: Path, stem: str) -> list[Path]:
    paths = []
    for suffix, columns, rows in (("nodes", _NODE_COLUMNS, node_rows(case)),
                                  ("conductors", _CONDUCTOR_COLUMNS, conductor_rows(case))):
        path = folder / f"{stem}_{suffix}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(columns)
            for row in rows:
                writer.writerow([_number(row[c]) if isinstance(row[c], float) or row[c] is None else row[c]
                                 for c in columns])
        paths.append(path)
    names, t, heat = load_table(case)
    path = folder / f"{stem}_loads.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time_s", *[f"{n} [W]" for n in names]])
        for k, time in enumerate(t):
            writer.writerow([f"{time:.3f}", *[f"{v:.6g}" for v in heat[k]]])
    paths.append(path)
    return paths


def _ids(case) -> dict[str, int]:
    return {name: k + 1 for k, name in enumerate(case.network.names)}


def _initial(row: dict) -> float:
    return row["initial_c"] if row["initial_c"] is not None else 20.0


def esatan_deck(case, spacecraft: str = "", run: str = "") -> str:
    """The case's network as an ESATAN-TMS-style deck (module docstring)."""
    ids = _ids(case)
    nodes, conductors = node_rows(case), conductor_rows(case)
    names, t, heat = load_table(case)
    model = "".join(ch if ch.isalnum() else "_" for ch in f"SMS_{case.name}").upper()[:24]
    out = [f"# {_title(case, spacecraft, run)}",
           "# Written from the ESATAN-TMS input format; a starting deck, check it before use.",
           f"$MODEL {model}", "$NODES"]
    for row in nodes:
        out.append(f"D{ids[row['node']]} = '{row['node']}', T = {_initial(row):.6g}, C = {row['capacitance_j_k']:.6g};")
    out.append(f"B{SPACE_ID} = '{SPACE}', T = {SPACE_C:g};")
    out.append("$CONDUCTORS")
    for row in conductors:
        b = SPACE_ID if row["node_b"] == SPACE else ids[row["node_b"]]
        out.append(f"{row['type']}({ids[row['node_a']]}, {b}) = {row['value']:.6g};  # {row['name']}")
    out.append("$ARRAYS")
    for j, name in enumerate(names):
        pairs = ", ".join(f"{time:.6g}, {heat[k, j]:.6g}" for k, time in enumerate(t))
        out.append(f"$REAL\nQ{ids[name]}(2, {len(t)}) = {pairs};  # {name} heat [W] against time [s]")
    out.append("$EXECUTION")
    for j, name in enumerate(names):
        out.append(f"#   QI{ids[name]} = INTERP(TIMEN, Q{ids[name]}, {len(t)});  # {name}")
    for heater in case.network.heaters:
        out.append(f"# heater {heater.name}: node {names[heater.node]}, {heater.power_w:g} W, on below "
                   f"{_c(heater.on_k):g} degC, off above {_c(heater.off_k):g} degC")
    out.append("$ENDMODEL")
    return "\n".join(out) + "\n"


def sinda_deck(case, spacecraft: str = "", run: str = "") -> str:
    """The case's network as a SINDA/FLUINT-style deck (module docstring)."""
    ids = _ids(case)
    nodes, conductors = node_rows(case), conductor_rows(case)
    names, t, heat = load_table(case)
    out = [f"C {_title(case, spacecraft, run)}",
           "C Written from the SINDA/FLUINT input format; a starting deck, check it before use.",
           "HEADER OPTIONS DATA", "TITLE " + _title(case, spacecraft, run)[:70],
           "HEADER CONTROL DATA, GLOBAL", f" ABSZRO = {-ZERO_C_K:g}", f" SIGMA = {SIGMA:.10g}",
           "HEADER NODE DATA, SMS"]
    for row in nodes:
        out.append(f" {ids[row['node']]}, {_initial(row):.6g}, {row['capacitance_j_k']:.6g}  $ {row['node']}")
    out.append(f" -{SPACE_ID}, {SPACE_C:g}, 0.0  $ {SPACE} (boundary)")
    out.append("HEADER CONDUCTOR DATA, SMS")
    for k, row in enumerate(conductors, start=1):
        b = SPACE_ID if row["node_b"] == SPACE else ids[row["node_b"]]
        value = f"{row['value']:.6g}" if row["type"] == "GL" else f"SIGMA*{row['value']:.6g}"
        number = k if row["type"] == "GL" else -k  # a negative number is a radiation conductor
        out.append(f" {number}, {ids[row['node_a']]}, {b}, {value}  $ {row['name']}")
    out.append("HEADER ARRAY DATA, SMS")
    for j, name in enumerate(names):
        pairs = ", ".join(f"{time:.6g}, {heat[k, j]:.6g}" for k, time in enumerate(t))
        out.append(f" {ids[name]} = {pairs}  $ {name} heat [W] against time [s]")
    out.append("HEADER SOURCE DATA, SMS")
    for name in names:
        out.append(f"C   SITVTF {ids[name]}, A{ids[name]}  $ {name}")
    for heater in case.network.heaters:
        out.append(f"C heater {heater.name}: node {names[heater.node]}, {heater.power_w:g} W, on below "
                   f"{_c(heater.on_k):g} degC, off above {_c(heater.off_k):g} degC")
    out.append("END OF DATA")
    return "\n".join(out) + "\n"


# -- import --------------------------------------------------------------------------------------------------

def _rows(path: Path) -> list[tuple[int, dict]]:
    try:
        with Path(path).open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise NetworkImportError(f"{Path(path).name}: the file is empty")
            return [(k + 2, {key.strip().lower(): (value or "").strip() for key, value in row.items() if key})
                    for k, row in enumerate(reader)]
    except OSError as exc:
        raise NetworkImportError(f"{Path(path).name}: {exc}") from exc


def _float(text: str, where: str, what: str) -> float | None:
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError as exc:
        raise NetworkImportError(f"{where}: {what} {text!r} is not a number") from exc
    if not math.isfinite(value):
        raise NetworkImportError(f"{where}: {what} {text!r} is not a finite number")
    return value


def _pair(row: dict, low: str, high: str, where: str) -> list | None:
    a, b = _float(row.get(low, ""), where, low), _float(row.get(high, ""), where, high)
    if a is None and b is None:
        return None
    if a is None or b is None:
        raise NetworkImportError(f"{where}: give both {low} and {high}, or neither")
    return [a, b]


def read_network_csv(nodes_csv=None, conductors_csv=None) -> Imported:
    """Nodes and conductors from CSV files in the export's columns (module
    docstring). A node needs ``node`` and ``capacitance_j_k``; a conductor
    ``node_a``, ``node_b`` and ``value`` (``type`` GL, the default, or GR;
    a GR to ``SPACE`` is left out: the faces give it). Raises
    :class:`NetworkImportError` naming the file and line."""
    found = Imported()
    if nodes_csv is not None:
        for line, row in _rows(nodes_csv):
            where = f"{Path(nodes_csv).name}:{line}"
            name = row.get("node") or row.get("name") or ""
            if not name:
                raise NetworkImportError(f"{where}: a node needs a name (column 'node')")
            capacitance = _float(row.get("capacitance_j_k", ""), where, "capacitance_j_k")
            if capacitance is None or capacitance <= 0:
                raise NetworkImportError(f"{where}: node {name!r} needs a capacitance_j_k above 0")
            found.nodes.append(thermal_schema.ThermalNodeConfig(
                name, capacitance_j_k=capacitance, initial_c=_float(row.get("initial_c", ""), where, "initial_c"),
                operating_c=_pair(row, "operating_low_c", "operating_high_c", where),
                survival_c=_pair(row, "survival_low_c", "survival_high_c", where)))
    if conductors_csv is not None:
        for line, row in _rows(conductors_csv):
            where = f"{Path(conductors_csv).name}:{line}"
            kind = (row.get("type") or "GL").upper()
            a, b = row.get("node_a", ""), row.get("node_b", "")
            value = _float(row.get("value", ""), where, "value")
            if not a or not b or value is None:
                raise NetworkImportError(f"{where}: a conductor needs node_a, node_b and value")
            name = row.get("name") or f"{a}-{b}"
            if kind not in ("GL", "GR"):
                raise NetworkImportError(f"{where}: type {kind!r} is not GL or GR")
            if SPACE in (a.upper(), b.upper()):
                found.skipped.append(f"{where}: {name}: radiation to space comes from the faces' optics")
                continue
            if kind == "GL":
                found.conductors.append(thermal_schema.ThermalConductorConfig(name, a, b, "value",
                                                                              conductance_w_k=value))
            else:
                found.radiative_links.append(thermal_schema.ThermalRadiativeLinkConfig(name, a, b, value))
    return found
