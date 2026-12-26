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
"""The solvable thermal network (design 2.6), built from a spacecraft's
``thermal`` section and its 3D model:

- each external facet belongs to one node (a face entry naming a node
  wins over its part's node; an exact face over a face group over the
  whole part), with its radiating area (less what touching parts cover),
  its solar absorptance and infrared emissivity: the face entry's values,
  else its coating's, else the model's face or part material's;
- MLI on a face scales its optics by ``e* / (eps_o + e*)`` (a massless
  outer layer, decision T-09);
- each node's capacitance (T-05), conductors through the calculator,
  heat pipes, radiative links, dissipations (constant or a power-budget
  load, T-11) and heaters.

A face without optics, a material without a value, or a part in no
node is a :class:`ThermalModelError` naming it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..engine.power_modes import constant_load_w
from ..schema import thermal as thermal_schema
from . import conductors, library
from . import geometry as geometry_module

ZERO_C_K = 273.15  # [K]


class ThermalModelError(ValueError):
    """A thermal model that cannot be solved, saying what to fix."""


@dataclass(frozen=True)
class FacetOptics:
    """One external facet as the network uses it."""

    facet: int  # index into the geometry's facets
    node: int
    area_m2: float  # [m^2] radiating: the facet's less what touching parts cover
    absorptance: float  # [-] effective (MLI included)
    emissivity: float  # [-] effective (MLI included)
    radiator: bool
    source: str  # where the optics come from
    space_view: float = 1.0  # [-] share of the facet's emission that reaches space (< 1 with ray-traced exchange)

    @property
    def emission_m2(self) -> float:
        """``eps A B_space`` [m^2]: times sigma T^4, the heat it radiates to space."""
        return self.emissivity * self.area_m2 * self.space_view


@dataclass(frozen=True)
class Link:
    name: str
    i: int
    j: int
    value: float  # [W/K] or [m^2] for a radiative link
    how: str = ""


@dataclass(frozen=True)
class HeatPipe:
    name: str
    i: int
    j: int
    on_w_k: float  # [W/K]
    off_w_k: float  # [W/K]
    low_k: float  # [K]
    high_k: float  # [K]


@dataclass(frozen=True)
class Heater:
    name: str
    node: int
    power_w: float  # [W]
    on_k: float  # [K]
    off_k: float  # [K]
    #: On a meshed node (TM-04): the elements that take the power and their shares (empty: all on ``node``) ...
    targets: tuple = ()
    shares: tuple = ()
    #: ... and the elements whose capacity-weighted mean the thermostat reads (empty: ``node``).
    sensed: tuple = ()
    sensed_weights: tuple = ()
    #: Control (R7, ``ThermalHeaterControlConfig``; ``power_w`` already holds the duty cycle): a backup thermostat
    #: in series ``(on, off)`` [K], the main thermostat's failure, and set points per plan mode ``((mode index
    #: in schema.thermal.PLAN_MODES, on [K], off [K]), ...)``.
    backup_k: tuple | None = None
    failure: str = ""
    mode_k: tuple = ()

    def set_points(self, mode: float | None = None) -> tuple[float, float]:
        """``(on, off)`` [K] of the main thermostat in plan mode ``mode``
        (an index into ``PLAN_MODES``; None or NaN: no plan)."""
        if mode is not None and mode == mode:
            for index, on_k, off_k in self.mode_k:
                if index == int(mode):
                    return on_k, off_k
        return self.on_k, self.off_k

    def sense(self, temperatures: np.ndarray) -> np.ndarray | float:
        """The thermostat's temperature [K] from node temperatures (m,)
        or a history (k, m)."""
        if not self.sensed:
            return temperatures[..., self.node]
        return temperatures[..., list(self.sensed)] @ np.asarray(self.sensed_weights)


@dataclass
class Network:
    """Everything the solver needs (module docstring)."""

    names: list[str]
    capacitance_j_k: np.ndarray  # (m,) [J/K]
    capacitance_how: list[str]
    facets: list[FacetOptics]
    conductors: list[Link]
    heat_pipes: list[HeatPipe]
    links: list[Link]  # radiative, value = eA [m^2]
    dissipation_w: np.ndarray  # (m,) [W]
    dissipations: list[tuple[str, int, float, str]]  # (name, node, W, how)
    heaters: list[Heater]
    operating_k: list  # per node: (low, high) [K] or None
    survival_k: list
    initial_k: np.ndarray  # (m,) [K] NaN where not given
    unassigned: list[str] = field(default_factory=list)  # "part:face" of facets in no node
    conductance_tables: dict = field(default_factory=dict)  # conductor index -> (ThermalConductorConfig, materials)
    capacitance_tables: dict = field(default_factory=dict)  # node index -> (mass [kg], (k, 2) [[K, J/(kg*K)]])
    #: A meshed network (TM-03): links kept as lists, solved by ``thermal.sparse``; ``conductance_matrix`` is
    #: not used. ``table_weights`` scales a temperature-dependent conductor spread over element pairs.
    sparse: bool = False
    table_weights: dict = field(default_factory=dict)
    #: A meshed network's named node of each network node (TM-03; None: each node its own). The periodic start
    #: judges an orbit by the named nodes' capacity-weighted means, as the results report them.
    group_of: np.ndarray | None = None
    #: Heat that follows the run (R14): ``(source, share (m,))`` per dissipation whose source is a wheel motor
    #: (``schema.thermal.WHEEL_SOURCE``); its power over time (``thermal.tie_ins``) goes into ``Loads.internal_w``
    #: by these shares, and its constant ``dissipation_w`` part is 0.
    profiles: list = field(default_factory=list)
    #: Dissipations with a ``profile`` (R7): ``(name, power by node (m,) [W], ThermalProfileConfig)``; the power
    #: times the profile's factor over time (``thermal.schedules``) goes into ``Loads.internal_w``, and their
    #: constant ``dissipation_w`` part is 0.
    scheduled: list = field(default_factory=list)
    _arrays: dict = field(default_factory=dict, repr=False, compare=False)

    def link_arrays(self, which: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """``(i, j, value)`` of the conductors (``"conductors"``, fixed
        values) or the radiative links (``"links"``), as arrays."""
        if which not in self._arrays:
            items = getattr(self, which)
            self._arrays[which] = (np.array([x.i for x in items], dtype=np.int64),
                                   np.array([x.j for x in items], dtype=np.int64),
                                   np.array([x.value for x in items], dtype=float))
        return self._arrays[which]

    def conductances(self, temperatures_k: np.ndarray | None = None) -> np.ndarray:
        """The conductors' conductances [W/K] (sparse networks), the
        temperature-dependent ones at the mean of their nodes."""
        i, j, g = self.link_arrays("conductors")
        if not self.conductance_tables or temperatures_k is None:
            return g
        g = g.copy()
        for index, (config, materials) in self.conductance_tables.items():
            link = self.conductors[index]
            mean_c = 0.5 * (temperatures_k[link.i] + temperatures_k[link.j]) - ZERO_C_K
            g[index] = conductors.conductance(config, materials, mean_c).value_w_k * self.table_weights.get(index, 1.0)
        return g

    def index(self, name: str) -> int:
        return self.names.index(name)

    def heat_capacity(self, temperatures_k: np.ndarray) -> np.ndarray:
        """``C(T)`` [J/K] per node: the constant one, or mass times the
        specific-heat table at the node's temperature (held beyond its
        ends)."""
        if not self.capacitance_tables:
            return self.capacitance_j_k
        out = self.capacitance_j_k.copy()
        if self.sparse:  # hundreds of elements share a few tables: by table, not one by one
            for idx, mass, rows in self._table_groups():
                out[idx] = mass * np.interp(temperatures_k[idx], rows[:, 0], rows[:, 1])
            return out
        for i, (mass, rows) in self.capacitance_tables.items():
            out[i] = mass * float(np.interp(temperatures_k[i], rows[:, 0], rows[:, 1]))
        return out

    def enthalpy(self, temperatures_k: np.ndarray) -> np.ndarray:
        """``H(T)`` [J] per node, ``C T`` for a constant capacity and the
        exact integral of mass times the piecewise-linear specific heat
        from 0 K otherwise (an offset that cancels in every difference)."""
        out = self.capacitance_j_k * temperatures_k
        if self.sparse:
            for idx, mass, rows in self._table_groups():
                out[idx] = mass * _integrals(rows, temperatures_k[idx])
            return out
        for i, (mass, rows) in self.capacitance_tables.items():
            out[i] = mass * _integral(rows, float(temperatures_k[i]))
        return out

    def _table_groups(self) -> list:
        """``[(nodes, masses, rows)]``: the specific-heat tables' nodes
        grouped by table (a meshed node's elements share their node's,
        and nodes of one material the same rows)."""
        if "tables" not in self._arrays:
            groups: dict[bytes, tuple] = {}
            for i, (mass, rows) in self.capacitance_tables.items():
                rows = np.asarray(rows, dtype=float)
                key = rows.tobytes() + str(rows.shape).encode()
                groups.setdefault(key, (rows, [], []))
                groups[key][1].append(i)
                groups[key][2].append(mass)
            self._arrays["tables"] = [(np.array(idx, dtype=np.int64), np.array(masses, dtype=float), rows)
                                      for rows, idx, masses in groups.values()]
        return self._arrays["tables"]

    def conductance_matrix(self, temperatures_k: np.ndarray | None = None) -> np.ndarray:
        """``K`` (m, m): ``K @ T`` is the net conducted heat into each node
        [W], from the conductors (temperature-dependent ones at the mean
        of their nodes, Phase 2)."""
        m = len(self.names)
        k = np.zeros((m, m))
        for index, link in enumerate(self.conductors):
            g = link.value
            if index in self.conductance_tables and temperatures_k is not None:
                config, materials = self.conductance_tables[index]
                mean_c = 0.5 * (temperatures_k[link.i] + temperatures_k[link.j]) - ZERO_C_K
                g = conductors.conductance(config, materials, mean_c).value_w_k
            k[link.i, link.i] -= g
            k[link.j, link.j] -= g
            k[link.i, link.j] += g
            k[link.j, link.i] += g
        return k


def _integral(rows: np.ndarray, upper: float) -> float:
    """``integral from 0 to upper`` of the table (linear between rows,
    constant beyond its ends)."""
    x, y = rows[:, 0], rows[:, 1]
    if upper <= x[0]:
        return y[0] * upper
    total = y[0] * x[0]
    for k in range(len(x) - 1):
        if upper <= x[k + 1]:
            value = y[k] + (y[k + 1] - y[k]) * (upper - x[k]) / (x[k + 1] - x[k])
            return total + 0.5 * (y[k] + value) * (upper - x[k])
        total += 0.5 * (y[k] + y[k + 1]) * (x[k + 1] - x[k])
    return total + y[-1] * (upper - x[-1])


def _integrals(rows: np.ndarray, upper: np.ndarray) -> np.ndarray:
    """:func:`_integral` at each of ``upper`` (an array), at once."""
    x, y = rows[:, 0], rows[:, 1]
    cumulative = np.concatenate([[y[0] * x[0]], y[0] * x[0] + np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(x))])
    k = np.clip(np.searchsorted(x, upper, side="right") - 1, 0, len(x) - 1)
    inside = k < len(x) - 1
    slope = np.zeros(len(upper))
    slope[inside] = (y[k[inside] + 1] - y[k[inside]]) / (x[k[inside] + 1] - x[k[inside]])
    value = y[k] + slope * (upper - x[k])
    out = cumulative[k] + 0.5 * (y[k] + value) * (upper - x[k])
    return np.where(upper <= x[0], y[0] * upper, out)


def _material_optics(name: str, materials) -> tuple[float | None, float | None]:
    a = library.absorptance(name, materials)
    e = library.emissivity(name, materials)
    return (None if a is None else a.value), (None if e is None else e.value)


def _face_entry(entries: dict, part: str, face: str, group: str):
    """The most specific face entry of a facet: the exact face, its group,
    the whole part; or None."""
    for key in (f"{part}:{face}", f"{part}:{group}", part):
        if key in entries:
            return entries[key]
    return None


def _model_material(model, part, face_group: str) -> str:
    for prop in model.face_properties:
        if prop.part == part.name and prop.face == face_group and prop.material:
            return prop.material
    return part.material


def _load_power(spacecraft, source: str) -> float:
    """The constant power of a power-budget load; 0 for a wheel motor,
    whose heat follows the run (``Network.profiles``)."""
    if source.startswith(thermal_schema.WHEEL_SOURCE):
        return 0.0
    if source == "bus":
        return constant_load_w(spacecraft)
    if source == "comms":
        return float(spacecraft.comms_pointing.comms_power_w)
    if source == "transmitter":
        return float(spacecraft.data_handling.transmitter_power_w)
    name = source.split(":", 1)[1]
    return float(next(i.power_w for i in spacecraft.data_handling.instruments if i.name == name))


def facet_optics(entry, facet, parts: dict, model, materials) -> tuple[float | None, float | None, str]:
    """``(absorptance, emissivity, source)`` of ``facet``
    (``thermal.geometry.ThermalFacet``) with face entry ``entry`` (its
    most specific one, or None), as the network uses them: the entry's
    values, else its coating's, else the 3D model's material of the
    face; then an MLI blanket. A value not found is None (the facet is
    "missing"). ``parts``: name -> model part (flexible arrays
    included)."""
    alpha = entry.absorptance if entry is not None else None
    eps = entry.emissivity if entry is not None else None
    source = "face entry"
    if (alpha is None or eps is None) and entry is not None and entry.coating:
        a, e = _material_optics(entry.coating, materials)
        alpha, eps = (a if alpha is None else alpha), (e if eps is None else eps)
        source = f"coating {entry.coating}"
    if alpha is None or eps is None:
        material = _model_material(model, parts[facet.part], facet.group) if facet.part in parts else ""
        if material:
            a, e = _material_optics(material, materials)
            alpha, eps = (a if alpha is None else alpha), (e if eps is None else eps)
            source = f"model material {material}"
    if alpha is None or eps is None:
        return alpha, eps, source
    if entry is not None and entry.mli_effective_emittance is not None:
        scale = entry.mli_effective_emittance / (eps + entry.mli_effective_emittance)
        alpha, eps = alpha * scale, eps * scale
        source += f", MLI e* {entry.mli_effective_emittance:g}"
    return alpha, eps, source


def node_capacitance(node, parts: dict, materials, spacecraft_name: str) -> tuple[float, str, tuple | None]:
    """``(C [J/K], how, table)`` of ``node`` as the network uses it: the
    given capacitance, else mass x specific heat (the node's, its
    material's, its parts' materials' by mass, or the default), or mass x
    a specific-heat table (``table`` = (mass [kg], rows [[K, J/(kg*K)]]),
    C at 20 degC; None otherwise). ``parts``: name -> model part. Raises
    :class:`ThermalModelError` for a node without mass."""
    if node.specific_heat_table is not None:
        mass = node.mass_kg if node.mass_kg is not None else sum(parts[p].mass_kg for p in node.parts
                                                                  if p in parts)
        if mass <= 0.0:
            raise ThermalModelError(f"{spacecraft_name}: node {node.name!r} has a specific_heat_table and no mass")
        rows = np.array(node.specific_heat_table, dtype=float)
        rows[:, 0] += ZERO_C_K
        return (float(mass * np.interp(ZERO_C_K + 20.0, rows[:, 0], rows[:, 1])),
                f"{mass:.4g} kg x a specific-heat table ({len(rows)} rows; at 20 degC shown)", (float(mass), rows))
    if node.capacitance_j_k is not None:
        return float(node.capacitance_j_k), "given", None
    node_parts = [parts[p] for p in node.parts if p in parts]
    mass = node.mass_kg if node.mass_kg is not None else sum(p.mass_kg for p in node_parts)
    if node.specific_heat_j_kg_k is not None:
        cp, where = float(node.specific_heat_j_kg_k), "given"
    else:
        found = library.specific_heat(node.material, materials) if node.material else None
        if found is None:
            weighted = [(p.mass_kg, library.specific_heat(p.material, materials)) for p in node_parts
                        if p.material]
            weighted = [(m, v) for m, v in weighted if v is not None and m > 0]
            if weighted:
                total = sum(m for m, _v in weighted)
                found = library.Sourced(sum(m * v.value for m, v in weighted) / total, "the parts' materials")
        found = found or library.default_specific_heat()
        cp, where = found.value, found.source
    if mass <= 0.0:
        raise ThermalModelError(f"{spacecraft_name}: node {node.name!r} has no mass and no capacitance_j_k")
    return mass * cp, f"{mass:.4g} kg x {cp:.4g} J/(kg*K) ({where})", None


def _facet_optics(thermal, geometry, names: list, owner: dict, parts: dict, model, materials):
    """``(facets, unassigned, missing)``: the :class:`FacetOptics` of
    every facet in a node, the keys of the facets in none, and of those
    without absorptance or emissivity."""
    entries = {e.name: e for e in thermal.faces}
    facets, unassigned, missing = [], [], []
    for index, facet in enumerate(geometry.facets):
        entry = _face_entry(entries, facet.part, facet.face, facet.group)
        node = names.index(entry.node) if entry is not None and entry.node else owner.get(facet.part)
        if node is None:
            unassigned.append(facet.key)
            continue
        alpha, eps, source = facet_optics(entry, facet, parts, model, materials)
        if alpha is None or eps is None:
            missing.append(facet.key)
            continue
        area = facet.area_m2 - geometry.covered_m2(index)
        if area <= 1.0e-12:
            continue
        if entry is not None and entry.area_scale is not None:  # a radiator sized beyond the 3D model (R12)
            area *= float(entry.area_scale)
        facets.append(FacetOptics(index, node, area, float(alpha), float(eps),
                                  bool(entry.radiator) if entry is not None else False, source))
    return facets, unassigned, missing


def build(spacecraft, thermal, geometry) -> Network:
    """The :class:`Network` of ``spacecraft`` with thermal section
    ``thermal`` (a case's, overrides applied) on ``geometry``
    (``thermal.geometry.build`` of its model)."""
    model = spacecraft.model
    materials = library.aged(list(model.materials) if model is not None else [], thermal.environment.age_years)
    parts = {p.name: p for p in model.parts} if model is not None else {}
    parts.update({p.name: p for p in geometry_module.array_parts(spacecraft)})
    names = [n.name for n in thermal.nodes]
    owner = {part: names.index(node.name) for node in thermal.nodes for part in node.parts}
    facets, unassigned, missing = _facet_optics(thermal, geometry, names, owner, parts, model, materials)
    if missing:
        shown = ", ".join(missing[:8]) + (", ..." if len(missing) > 8 else "")
        raise ThermalModelError(f"{spacecraft.name}: faces without absorptance and emissivity: {shown} -- give them "
                                "a coating or values in the thermal model's faces, or a material in the 3D model")

    capacitance, how, cp_tables = [], [], {}
    for node in thermal.nodes:
        value, where, table = node_capacitance(node, parts, materials, spacecraft.name)
        if table is not None:
            cp_tables[len(capacitance)] = table
        capacitance.append(value)
        how.append(where)

    links, tables = [], {}
    for item in thermal.conductors:
        value = conductors.conductance(item, materials)
        links.append(Link(item.name, names.index(item.a), names.index(item.b), value.value_w_k, value.how))
        if item.kind == "material" and item.conductivity_table:
            tables[len(links) - 1] = (item, materials)
    pipes = [HeatPipe(p.name, names.index(p.a), names.index(p.b), float(p.conductance_w_k),
                      float(p.off_conductance_w_k), p.operating_c[0] + ZERO_C_K, p.operating_c[1] + ZERO_C_K)
             for p in thermal.heat_pipes]
    radiative = [Link(r.name, names.index(r.a), names.index(r.b), float(r.effective_area_m2))
                 for r in thermal.radiative_links]
    dissipation = np.zeros(len(names))
    dissipations, profiles, scheduled = [], [], []
    for item in thermal.dissipations:
        power = float(item.power_w) if item.power_w is not None else _load_power(spacecraft, item.source)
        share = np.zeros(len(names))
        share[names.index(item.node)] = 1.0
        if item.profile is not None:  # the power over time (R7), not constant
            scheduled.append((item.name, power * share, item.profile))
        else:
            dissipation[names.index(item.node)] += power
        dissipations.append((item.name, names.index(item.node), power, dissipation_how(item)))
        if item.source.startswith(thermal_schema.WHEEL_SOURCE):
            profiles.append((item.source, share))
    heaters = []
    for h in thermal.heaters:
        if not h.enabled:
            continue
        control = heater_control(h)
        sensor = control.pop("sensor_node")
        sensed = {"sensed": (names.index(sensor),), "sensed_weights": (1.0,)} if sensor else {}
        heaters.append(Heater(h.name, names.index(h.node), on_k=h.on_c + ZERO_C_K, off_k=h.off_c + ZERO_C_K,
                              **control, **sensed))

    def limits(value):
        return None if value is None else (value[0] + ZERO_C_K, value[1] + ZERO_C_K)

    initial = np.array([np.nan if n.initial_c is None else n.initial_c + ZERO_C_K for n in thermal.nodes])
    return Network(names, np.array(capacitance), how, facets, links, pipes, radiative, dissipation, dissipations,
                   heaters, [limits(n.operating_c) for n in thermal.nodes],
                   [limits(n.survival_c) for n in thermal.nodes], initial, unassigned, tables, cp_tables,
                   profiles=profiles, scheduled=scheduled)


def dissipation_how(item) -> str:
    """Where a dissipation's power comes from, as the results list it:
    ``given`` or its source, and its profile's kind (R7)."""
    how = item.source or "given"
    return how if item.profile is None else f"{how}, profile {item.profile.kind}"


def heater_control(h) -> dict:
    """The :class:`Heater` fields a heater's ``control`` sets (R7):
    ``power_w`` (the duty cycle applied), ``backup_k``, ``failure``,
    ``mode_k``, and ``sensor_node`` ("" for its own node), for the caller
    to turn into the elements the thermostat reads."""
    control = h.control or thermal_schema.ThermalHeaterControlConfig()
    duty = 1.0 if control.duty is None else float(control.duty)
    backup = None if control.backup_c is None else (control.backup_c[0] + ZERO_C_K, control.backup_c[1] + ZERO_C_K)
    modes = tuple((thermal_schema.PLAN_MODES.index(mode), pair[0] + ZERO_C_K, pair[1] + ZERO_C_K)
                  for mode, pair in (control.mode_c or {}).items())
    return {"power_w": float(h.power_w) * duty, "backup_k": backup, "failure": control.failure, "mode_k": modes,
            "sensor_node": control.sensor_node}
