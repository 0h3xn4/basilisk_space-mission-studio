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
"""What a thermal solve gives (design 2.10): temperatures per node on
the solver's times, the heat flows into each node by kind (solar,
albedo, planetary infrared, emitted, each conductor, heat pipe and
radiative link, dissipation, heater) as series and as orbit averages,
the summary per node against its limits, the radiators' heat, the
heaters' duty, energy and sized power, the limit violations as
Timeline events, and the result as named series for plots and CSV.

Each summary value carries its trace (``engine.trace``,
:attr:`CaseResult.traces`, slice TR-R1b-05), built from the values the
summary computes with: per node its extremes, mean, margins and limit
status, its orbit-average heat flows; per heater its duty, energy,
orbit-average and sized power; per radiator its heat.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

import numpy as np

from ..engine.events import THERMAL_LIMIT, Event, intervals
from ..engine.findings import Finding
from ..engine.results import TimeSeries
from ..engine.trace import Quantity, Trace, helper
from .network import ZERO_C_K, HeatPipe, Link, Network
from .solver import SIGMA, Integration, Loads, Solution, _heater_power

FLOW_KINDS = ("solar", "albedo", "infrared", "emitted", "conduction", "heat pipes", "radiation", "dissipation",
              "heater")
_STEP_LIMIT_K = 0.5  # [K] the step check's rule (thermal.step)
_REFERENCE = "SpaceMissionStudio's thermal model (docs/models/thermal.md)"


def limit_status(node) -> str:
    """The worst of a :class:`NodeSummary`'s predicted range (its computed
    range widened by its uncertainty margin, 0 by default) against the
    survival, then the operating limits: "below survival", "above
    survival", "below operating", "above operating", "within" or "none"
    (no limits)."""
    margin = float(getattr(node, "uncertainty_k", 0.0) or 0.0)
    low, high = node.min_c - margin, node.max_c + margin
    for limits, kind in ((node.survival_c, "survival"), (node.operating_c, "operating")):
        if limits is None:
            continue
        if low < limits[0]:
            return f"below {kind}"
        if high > limits[1]:
            return f"above {kind}"
    return "none" if node.operating_c is None and node.survival_c is None else "within"


@dataclass
class NodeSummary:
    name: str
    min_c: float  # [degC]
    max_c: float  # [degC]
    mean_c: float  # [degC]
    operating_c: tuple | None
    survival_c: tuple | None
    uncertainty_k: float = 0.0  # [K] the section's uncertainty margin (thermal.margins, R5)

    @property
    def cold_margin_k(self) -> float | None:
        """Lowest temperature, less the uncertainty margin, less the
        operating minimum [K] (negative: below)."""
        return None if self.operating_c is None else self.min_c - self.uncertainty_k - self.operating_c[0]

    @property
    def hot_margin_k(self) -> float | None:
        """Operating maximum less the highest temperature and the
        uncertainty margin [K] (negative: above)."""
        return None if self.operating_c is None else self.operating_c[1] - self.max_c - self.uncertainty_k


@dataclass
class HeaterReport:
    name: str
    node: str
    power_w: float  # [W] as set
    duty: float  # [-] fraction of the window it is on
    energy_wh: float  # [W*h] over the window
    orbit_average_w: float  # [W]
    sized_w: float | None = None  # [W] the least constant power that holds the setpoint (T-12)


@dataclass
class RadiatorReport:
    node: str
    area_m2: float  # [m^2]
    emitted_w: float  # [W] orbit average
    absorbed_w: float  # [W] orbit average
    rejected_w: float  # [W] orbit average, emitted less absorbed


@dataclass
class ElementField:
    """Every network node's temperature of a meshed case (TM-05), for the
    3D temperature view and the element CSV: ``temperature_c`` (k, m) on
    ``time_s``, ``names`` the network nodes (``"<node> #k"`` or a lumped
    node), ``node_of_element`` each mesh element's network node (-1: in no
    node), ``mesh`` the elements (``thermal.mesh.MeshModel``)."""

    time_s: np.ndarray
    temperature_c: np.ndarray
    names: list
    group_of: np.ndarray  # per network node: its named node's index
    node_of_element: np.ndarray
    mesh: object

    def element_temperature_c(self, index: int | None = None) -> np.ndarray:
        """Each mesh element's temperature [degC] at sample ``index``
        (None: the whole history, (k, e)); NaN for an element in no node."""
        rows = self.temperature_c if index is None else self.temperature_c[index][None, :]
        values = np.full((rows.shape[0], len(self.node_of_element)), np.nan)
        inside = self.node_of_element >= 0
        values[:, inside] = rows[:, self.node_of_element[inside]]
        return values if index is None else values[0]


@dataclass
class CaseResult:
    """One case's solve and what is read from it."""

    name: str
    notes: list[str]
    network: Network
    loads: Loads
    solution: Solution
    flows: dict  # node -> {flow name: (k,) [W]}
    orbit_average: dict  # node -> {flow name: [W]}
    summary: list[NodeSummary]
    heaters: list[HeaterReport]
    radiators: list[RadiatorReport]
    events: list[Event]
    findings: list[str] = field(default_factory=list)
    #: How each summary value was computed (module docstring), by key: ``node/<node>/<min_c|max_c|mean_c|
    #: cold_margin_k|hot_margin_k|status>``, ``flow/<node>/<kind>``, ``heater/<heater>/<duty|energy_wh|
    #: orbit_average_w|sized_w>`` and ``radiator/<node>/<emitted_w|absorbed_w|rejected_w>``; each trace's id is
    #: ``thermal/<spacecraft>/<case>/<key>``.
    traces: dict = field(default_factory=dict, compare=False, repr=False)
    #: Where and how the case was flown (R6): ``epoch_utc``, ``own_pass`` (a pass of its own, not the run),
    #: ``attitude`` (the FSW mode), ``beta_min_deg`` and ``beta_max_deg``.
    flight: dict = field(default_factory=dict, compare=False, repr=False)
    #: What the ray-traced radiation did (R8), empty when it is off: ``shading`` (directions cast, the most
    #: blocked faces) and ``exchange`` (each node's share of its emission to space, the links it added).
    radiation: dict = field(default_factory=dict, compare=False, repr=False)
    #: A meshed case (TM-05): every element's temperature, and per named node its coldest and hottest
    #: element's temperature over time, ``{node: (low (k,), high (k,))}`` [degC]. None and empty when lumped.
    elements: ElementField | None = field(default=None, compare=False, repr=False)
    extremes: dict = field(default_factory=dict, compare=False, repr=False)
    #: The pass the case was flown on (TH-10: the plots' eclipse bands and orbit axis): ``(time [s] (n,),
    #: eclipse factor (n,))`` of the run or the case's own pass, and its orbit period [s]. None when not known.
    sunlight: tuple | None = field(default=None, compare=False, repr=False)
    period_s: float | None = field(default=None, compare=False, repr=False)
    #: The thermal sensors that read a node (R14): ``thermal.tie_ins.SensorReading`` each, over the last orbit.
    sensors: list = field(default_factory=list, compare=False, repr=False)
    #: A meshed case's own solver solution, per element (S6: what a stored solve keeps); None when lumped,
    #: where :attr:`solution` is the solver's own.
    solved: Solution | None = field(default=None, compare=False, repr=False)

    @property
    def time_s(self) -> np.ndarray:
        return self.solution.time_s

    def temperature_c(self, node: str) -> np.ndarray:
        return self.solution.temperature_c[:, self.network.index(node)]

    def series(self, prefix: str) -> list[TimeSeries]:
        """Named series of this case: ``<prefix>.<case>.temperature`` (a
        column per node, degC) and ``<prefix>.<case>.<node>.heat_flow`` (a
        column per flow, W)."""
        names = self.network.names
        out = [TimeSeries(f"{prefix}.{self.name}.temperature", self.time_s, tuple(names),
                          self.solution.temperature_c, units="degC")]
        for node in names:
            flows = self.flows[node]
            out.append(TimeSeries(f"{prefix}.{self.name}.{node}.heat_flow", self.time_s, tuple(flows),
                                  np.column_stack(list(flows.values())), units="W"))
        heaters = self.solution.integration.heater_on
        if heaters.size:
            out.append(TimeSeries(f"{prefix}.{self.name}.heaters", self.time_s,
                                  tuple(h.name for h in self.network.heaters), heaters.astype(float), units="on"))
        return out


def flows(network: Network, loads_: Loads, solution: Solution) -> dict:
    """``{node: {flow: (k,) W}}``: heat into each node by kind (module
    docstring), positive in; ``conduction`` etc. also per item, as
    ``conductor <name>``."""
    run = solution.integration
    t = run.temperature_k
    absorbed = {kind: loads_.at(run.time_s, kind) for kind in ("solar", "albedo", "infrared")}
    internal = loads_.at(run.time_s, "internal")  # heat that follows the run (R14), with the dissipation
    out = {}
    m = len(network.names)
    heater_w = np.array([_heater_power(network, on, None) for on in run.heater_on]).reshape(len(t), m)
    pipe_k = np.zeros((len(t), m))
    pipe_items: dict[str, np.ndarray] = {}
    for k_index, pipe in enumerate(network.heat_pipes):
        g = np.array([pipe.on_w_k if on[k_index] else pipe.off_w_k for on in run.pipe_on]) \
            if run.pipe_on.size else np.full(len(t), pipe.off_w_k)
        flow = g * (t[:, pipe.j] - t[:, pipe.i])
        pipe_k[:, pipe.i] += flow
        pipe_k[:, pipe.j] -= flow
        pipe_items[pipe.name] = flow
    for i, node in enumerate(network.names):
        node_flows = {"solar": absorbed["solar"][:, i], "albedo": absorbed["albedo"][:, i],
                      "infrared": absorbed["infrared"][:, i],
                      "emitted": -loads_.emission_w_k4[i] * t[:, i] ** 4}
        conduction = np.zeros(len(t))
        for link in network.conductors:
            if i in (link.i, link.j):
                g = np.array([network.conductance_matrix(row)[link.i, link.j] for row in t]) \
                    if network.conductance_tables else link.value
                other = link.j if i == link.i else link.i
                flow = g * (t[:, other] - t[:, i])
                node_flows[f"conductor {link.name}"] = flow
                conduction += flow
        node_flows["conduction"] = conduction
        node_flows["heat pipes"] = pipe_k[:, i]
        for pipe in network.heat_pipes:
            if i in (pipe.i, pipe.j):
                node_flows[f"heat pipe {pipe.name}"] = pipe_items[pipe.name] * (1.0 if i == pipe.i else -1.0)
        radiation = np.zeros(len(t))
        for link in network.links:
            if i in (link.i, link.j):
                other = link.j if i == link.i else link.i
                flow = SIGMA * link.value * (t[:, other] ** 4 - t[:, i] ** 4)
                node_flows[f"link {link.name}"] = flow
                radiation += flow
        node_flows["radiation"] = radiation
        node_flows["dissipation"] = np.full(len(t), network.dissipation_w[i]) + internal[:, i]
        node_flows["heater"] = heater_w[:, i]
        out[node] = node_flows
    return out


def orbit_window(time_s: np.ndarray, period_s: float) -> slice:
    """The last full orbit of ``time_s`` (all of it when shorter)."""
    if not np.isfinite(period_s) or time_s[-1] - time_s[0] <= period_s:
        return slice(0, len(time_s))
    start = int(np.searchsorted(time_s, time_s[-1] - period_s))
    return slice(start, len(time_s))


def _average(series: np.ndarray, time_s: np.ndarray, window: slice) -> float:
    t, y = time_s[window], series[window]
    if len(t) < 2:
        return float(y.mean()) if len(y) else 0.0
    return float(np.trapezoid(y, t) / (t[-1] - t[0]))


def summarise(name: str, notes: list[str], network: Network, loads_: Loads, solution: Solution,
              period_s: float, spacecraft: str, sized: dict | None = None,
              uncertainty_k: float = 0.0, node_flows: dict | None = None, extremes: dict | None = None,
              radiators: list | None = None) -> CaseResult:
    """The :class:`CaseResult` of a solve (module docstring);
    ``uncertainty_k`` [K] widens each node's range for its margins and
    status (``thermal.margins``; 0 keeps the computed range). A meshed
    case (:func:`summarise_meshed`) gives its flows, its elements'
    extremes per node and its radiator reports, computed on the
    elements."""
    node_flows = flows(network, loads_, solution) if node_flows is None else node_flows
    window = orbit_window(solution.time_s, period_s)
    averages = {node: {kind: _average(values, solution.time_s, window) for kind, values in f.items()}
                for node, f in node_flows.items()}
    temp_c = solution.temperature_c
    summary = []
    for i, node in enumerate(network.names):
        op = network.operating_k[i]
        sv = network.survival_k[i]
        low, high = (temp_c[:, i], temp_c[:, i]) if extremes is None else extremes[node]
        summary.append(NodeSummary(node, float(low.min()), float(high.max()),
                                   float(temp_c[:, i].mean()),
                                   None if op is None else (op[0] - ZERO_C_K, op[1] - ZERO_C_K),
                                   None if sv is None else (sv[0] - ZERO_C_K, sv[1] - ZERO_C_K),
                                   float(uncertainty_k)))
    run = solution.integration
    dt = np.diff(run.time_s)
    heaters = []
    for k, heater in enumerate(network.heaters):
        on = run.heater_on[1:, k] if len(run.heater_on) > 1 else np.zeros(0, bool)
        energy = float(np.sum(dt * on) * heater.power_w) / 3600.0
        span = float(run.time_s[-1] - run.time_s[0]) or 1.0
        heaters.append(HeaterReport(heater.name, network.names[heater.node], heater.power_w,
                                    float(np.sum(dt * on) / span), energy,
                                    _average(run.heater_on[:, k].astype(float) * heater.power_w, run.time_s, window),
                                    (sized or {}).get(heater.name)))
    radiators = [] if radiators is None else radiators
    for node_index, node in enumerate(network.names if not radiators else ()):
        faces = [f for f in network.facets if f.radiator and f.node == node_index]
        if not faces:
            continue
        area = sum(f.area_m2 for f in faces)
        e_rad = sum(SIGMA * f.emission_m2 for f in faces)
        emitted = _average(e_rad * run.temperature_k[:, node_index] ** 4, run.time_s, window)
        share = e_rad / loads_.emission_w_k4[node_index] if loads_.emission_w_k4[node_index] > 0 else 0.0
        visible_share = sum(f.absorptance * f.area_m2 for f in faces) / max(
            sum(g.absorptance * g.area_m2 for g in network.facets if g.node == node_index), 1.0e-12)
        absorbed = (visible_share * (averages[node]["solar"] + averages[node]["albedo"])
                    + share * averages[node]["infrared"])
        radiators.append(RadiatorReport(node, area, emitted, absorbed, emitted - absorbed))
    events, findings = limit_events(network, solution, spacecraft, name, None if extremes is None else (
        np.column_stack([extremes[n][0] for n in network.names]),
        np.column_stack([extremes[n][1] for n in network.names])))
    if solution.periodic is not None and not solution.periodic.converged:
        findings.append(Finding(f"{spacecraft}: thermal {name}: the orbit-periodic start did not converge "
                                f"({solution.periodic.residual_k:.3g} K over the last orbit)", "thermal.not_converged",
                                actual=f"{solution.periodic.residual_k:.3g} K"))
    if solution.step_check_k is not None and solution.step_check_k > _STEP_LIMIT_K:
        findings.append(Finding(f"{spacecraft}: thermal {name}: halving the time step changes temperatures by "
                                f"{solution.step_check_k:.2f} K", "thermal.step",
                                actual=f"{solution.step_check_k:.2f} K", limit=f"{_STEP_LIMIT_K} K"))
    result = CaseResult(name, notes, network, loads_, solution, node_flows, averages, summary, heaters, radiators,
                        events, findings + list(solution.warnings), extremes=dict(extremes or {}))
    result.traces = _traces(result, spacecraft, window)
    return result


# -- a meshed case (TM-05) --------------------------------------------------------------------------------------

def _by_group(values: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """Columns (k, m) summed per named node (its network nodes are
    contiguous, starting at ``starts``)."""
    return np.add.reduceat(values, starts, axis=1)


def summarise_meshed(name: str, notes: list[str], network: Network, groups, loads_: Loads, solution: Solution,
                     period_s: float, spacecraft: str, sized: dict | None = None, uncertainty_k: float = 0.0,
                     mesh=None) -> CaseResult:
    """The :class:`CaseResult` of a meshed solve (TM-05), per named node as
    the user sees the model: temperatures are capacity-weighted means of
    its elements, its range is its coldest and hottest element's, its heat
    flows are summed over its elements (exchanges between its own elements
    cancel). The element temperatures are kept in
    :attr:`CaseResult.elements`. ``groups`` is ``thermal.meshed.Groups``."""
    run = solution.integration
    t = run.temperature_k
    k_count = len(run.time_s)
    starts = np.array([int(g[0]) for g in groups.members], dtype=np.int64)
    named = list(groups.names)
    count = len(named)
    mean_k = np.column_stack([t[:, g] @ w for g, w in zip(groups.members, groups.weights, strict=True)])
    extremes = {node: (t[:, g].min(axis=1) - ZERO_C_K, t[:, g].max(axis=1) - ZERO_C_K)
                for node, g in zip(named, groups.members, strict=True)}
    group_of = groups.group_of

    # Heat flows per network node, then per named node.
    at = {kind: loads_.at(run.time_s, kind) for kind in ("solar", "albedo", "infrared")}
    absorbed = {kind: _by_group(values, starts) for kind, values in at.items()}
    emitted = -_by_group(loads_.emission_w_k4[None, :] * t ** 4, starts)
    heater_w = _by_group(np.array([_heater_power(network, on, None) for on in run.heater_on]).reshape(k_count, -1),
                         starts)
    per_node: list[dict] = [{} for _ in named]
    totals = {kind: np.zeros((k_count, count)) for kind in ("conduction", "heat pipes", "radiation")}

    def add(kind: str, label: str, gi: int, gj: int, flow: np.ndarray) -> None:
        if gi == gj:
            return
        totals[kind][:, gi] += flow
        totals[kind][:, gj] -= flow
        per_node[gi][label] = per_node[gi].get(label, 0.0) + flow
        per_node[gj][label] = per_node[gj].get(label, 0.0) - flow

    ci, cj, cg = network.link_arrays("conductors")
    if network.conductance_tables:
        g_rows = np.array([network.conductances(row) for row in t])
    else:
        g_rows = np.broadcast_to(cg, (k_count, len(cg)))
    for index, link in enumerate(network.conductors):
        gi, gj = int(group_of[link.i]), int(group_of[link.j])
        if gi != gj:
            add("conduction", f"conductor {link.name}", gi, gj, g_rows[:, index] * (t[:, link.j] - t[:, link.i]))
    for index, pipe in enumerate(network.heat_pipes):
        gi, gj = int(group_of[pipe.i]), int(group_of[pipe.j])
        if gi == gj:
            continue
        g = (np.where(run.pipe_on[:, index], pipe.on_w_k, pipe.off_w_k) if run.pipe_on.size
             else np.full(k_count, pipe.off_w_k))
        add("heat pipes", f"heat pipe {pipe.name}", gi, gj, g * (t[:, pipe.j] - t[:, pipe.i]))
    for link in network.links:
        gi, gj = int(group_of[link.i]), int(group_of[link.j])
        if gi != gj:
            add("radiation", f"link {link.name}", gi, gj, SIGMA * link.value * (t[:, link.j] ** 4 - t[:, link.i] ** 4))
    dissipation = np.add.reduceat(network.dissipation_w, starts)
    internal = _by_group(loads_.at(run.time_s, "internal"), starts)  # heat that follows the run (R14)
    node_flows = {}
    for g, node in enumerate(named):
        own = per_node[g]
        flows_g = {"solar": absorbed["solar"][:, g], "albedo": absorbed["albedo"][:, g],
                   "infrared": absorbed["infrared"][:, g], "emitted": emitted[:, g]}
        flows_g.update({k: v for k, v in own.items() if k.startswith("conductor ")})
        flows_g["conduction"] = totals["conduction"][:, g]
        flows_g["heat pipes"] = totals["heat pipes"][:, g]
        flows_g.update({k: v for k, v in own.items() if k.startswith("heat pipe ")})
        flows_g.update({k: v for k, v in own.items() if k.startswith("link ")})
        flows_g["radiation"] = totals["radiation"][:, g]
        flows_g["dissipation"] = np.full(k_count, dissipation[g]) + internal[:, g]
        flows_g["heater"] = heater_w[:, g]
        node_flows[node] = flows_g

    # The network as the user sees it: named nodes, typed items only.
    facets = [f.__class__(f.facet, int(group_of[f.node]), f.area_m2, f.absorptance, f.emissivity, f.radiator,
                          f.source, f.space_view) for f in network.facets]
    conductors = _summed(network.conductors, group_of, skip_mesh=True)
    radiative = _summed(network.links, group_of)
    pipes, pipe_rows = [], []
    for name_ in dict.fromkeys(p.name for p in network.heat_pipes):
        mine = [k for k, p in enumerate(network.heat_pipes) if p.name == name_]
        first = network.heat_pipes[mine[0]]
        pipes.append(HeatPipe(name_, int(group_of[first.i]), int(group_of[first.j]),
                              sum(network.heat_pipes[k].on_w_k for k in mine),
                              sum(network.heat_pipes[k].off_w_k for k in mine), first.low_k, first.high_k))
        pipe_rows.append(run.pipe_on[:, mine].any(axis=1) if run.pipe_on.size else np.zeros(k_count, bool))
    heaters = [dataclasses.replace(h, node=int(group_of[h.node]), targets=(), shares=(), sensed=(), sensed_weights=())
               for h in network.heaters]  # their control kept (R7), on the named node
    capacitance = np.add.reduceat(network.capacitance_j_k, starts)
    how = [network.capacitance_how[int(g[0])].split(": ", 1)[-1] if len(g) > 1 else network.capacitance_how[int(g[0])]
           for g in groups.members]
    dissipations = [(n, int(group_of[i]), w, h) for n, i, w, h in network.dissipations]
    shown = Network(named, capacitance, how, facets, conductors, pipes, radiative, dissipation, dissipations, heaters,
                    [network.operating_k[int(g[0])] for g in groups.members],
                    [network.survival_k[int(g[0])] for g in groups.members],
                    np.array([network.initial_k[int(g[0])] for g in groups.members]), list(network.unassigned))
    shown_loads = Loads(loads_.time_s, _by_group(loads_.solar_w, starts), _by_group(loads_.albedo_w, starts),
                        _by_group(loads_.infrared_w, starts), np.add.reduceat(loads_.emission_w_k4, starts),
                        loads_.breaks_s, None if loads_.internal_w is None else _by_group(loads_.internal_w, starts),
                        loads_.mode)
    integration = Integration(run.time_s, mean_k, run.heater_on,
                              np.column_stack(pipe_rows) if pipe_rows else np.zeros((k_count, 0), bool))
    shown_solution = Solution(integration, solution.start, solution.periodic, solution.energy_residual_j,
                              solution.energy_throughput_j, solution.step_check_k, list(solution.warnings))

    # Radiators on the elements' own temperatures.
    window = orbit_window(run.time_s, period_s)
    node_vis = np.bincount(np.array([f.node for f in network.facets], dtype=np.int64),
                           np.array([f.absorptance * f.area_m2 for f in network.facets]),
                           minlength=len(network.names)) if network.facets else np.zeros(len(network.names))
    radiator_reports = []
    for g, node in enumerate(named):
        faces = [f for f in network.facets if f.radiator and group_of[f.node] == g]
        if not faces:
            continue
        area = sum(f.area_m2 for f in faces)
        emitted_series = sum(SIGMA * f.emission_m2 * t[:, f.node] ** 4 for f in faces)
        emitted_w = _average(emitted_series, run.time_s, window)
        absorbed_w = 0.0
        for f in faces:
            k = f.node
            node_e = loads_.emission_w_k4[k]
            vis_share = f.absorptance * f.area_m2 / node_vis[k] if node_vis[k] > 0 else 0.0
            ir_share = SIGMA * f.emission_m2 / node_e if node_e > 0 else 0.0
            absorbed_w += (vis_share * _average(at["solar"][:, k] + at["albedo"][:, k], run.time_s, window)
                           + ir_share * _average(at["infrared"][:, k], run.time_s, window))
        radiator_reports.append(RadiatorReport(node, area, emitted_w, absorbed_w, emitted_w - absorbed_w))
    result = summarise(name, notes, shown, shown_loads, shown_solution, period_s, spacecraft, sized, uncertainty_k,
                       node_flows=node_flows, extremes=extremes, radiators=radiator_reports)
    result.elements = ElementField(run.time_s, (t - ZERO_C_K).astype(np.float32), list(network.names),
                                   np.asarray(group_of), groups.node_of_element, mesh)
    return result


def _summed(items: list, group_of: np.ndarray, skip_mesh: bool = False) -> list:
    """Links between named nodes: the element links of each typed item
    summed per pair of named nodes (the shells' own ``mesh`` links left
    out with ``skip_mesh``)."""
    found: dict = {}
    for link in items:
        if skip_mesh and link.name.startswith("mesh "):
            continue
        gi, gj = int(group_of[link.i]), int(group_of[link.j])
        if gi == gj:
            continue
        key = (link.name, gi, gj)
        previous = found.get(key)
        found[key] = Link(link.name, gi, gj, link.value + (previous.value if previous else 0.0), link.how)
    return list(found.values())


# -- the traces (TR-R1b-05) --------------------------------------------------------------------------------------

def _integral(values: np.ndarray, time_s: np.ndarray, window: slice) -> tuple[float, float]:
    """``(integral, length)`` of ``values`` over ``window`` (trapezoid), the
    two numbers :func:`_average` divides; a window of one sample gives
    ``(value, 1)``, as :func:`_average` takes its mean."""
    t, y = time_s[window], values[window]
    if len(t) < 2:
        return (float(y.mean()) if len(y) else 0.0), 1.0
    return float(np.trapezoid(y, t)), float(t[-1] - t[0])


@helper
def _thermal_trace(prefix: str, key: str, quantity: str, symbol: str, value, unit: str, equation: str,
                   inputs: tuple, equation_id: str, notes: tuple = (), intermediates: tuple = ()) -> tuple:
    return key, Trace(quantity, symbol, value, unit, equation, _REFERENCE, inputs=inputs, intermediates=intermediates,
                      notes=notes, equation_id=equation_id, id=prefix + key)


def _sample(case: CaseResult, node_index: int, index: int) -> str:
    return (f"computed: the solve's temperature of {case.network.names[node_index]}, sample {index} "
            f"(t = {float(case.time_s[index]):.10g} s)")


def _node_traces(prefix: str, case: CaseResult, i: int, node: NodeSummary) -> list:
    found = []
    temp_c = case.solution.temperature_c[:, i]
    where = f"thermal.nodes[{node.name}]"
    base = f"node/{node.name}/"
    extremes = case.extremes.get(node.name)
    for key, pick, words, symbol in (("min_c", np.argmin, "Lowest", "T_min"), ("max_c", np.argmax, "Highest", "T_max")):
        if extremes is not None:  # a meshed node: its coldest or hottest element (TM-05)
            series = extremes[0] if key == "min_c" else extremes[1]
            index = int(pick(series))
            element = "coldest" if key == "min_c" else "hottest"
            found.append(_thermal_trace(
                prefix, base + key, f"{words} temperature of {node.name} in {case.name}", symbol, getattr(node, key),
                "[degC]", f"{symbol} = {'min' if key == 'min_c' else 'max'} over the solve's {len(series)} samples of "
                f"the {element} element's T",
                (Quantity(f"{element} element's temperature at sample {index}", "T_k", float(series[index]), "[degC]",
                          f"computed: the solve's temperatures of {node.name}'s elements, sample {index} "
                          f"(t = {float(case.time_s[index]):.10g} s)"),),
                equation_id="thermal.extreme"))
            continue
        index = int(pick(temp_c))
        found.append(_thermal_trace(
            prefix, base + key, f"{words} temperature of {node.name} in {case.name}", symbol, getattr(node, key),
            "[degC]", f"{symbol} = {'min' if key == 'min_c' else 'max'} of T over the solve's {len(temp_c)} samples",
            (Quantity(f"temperature at sample {index}", "T_k", float(temp_c[index]), "[degC]", _sample(case, i, index)),),
            equation_id="thermal.extreme"))
    found.append(_thermal_trace(
        prefix, base + "mean_c", f"Mean temperature of {node.name} in {case.name}", "T_mean", node.mean_c, "[degC]",
        "T_mean = sum of T_k / N over the solve's samples",
        (Quantity("sum of the samples", "S", float(temp_c.sum()), "[degC]",
                  f"computed: the solve's temperatures of {node.name}"),
         Quantity("samples", "N", len(temp_c), "[-]", "computed: the solve's times")),
        equation_id="thermal.mean"))
    limits = []
    if node.operating_c is not None:
        limits = [Quantity("operating minimum", "T_op,min", node.operating_c[0], "[degC]",
                           f"scenario: {where}.operating_c"),
                  Quantity("operating maximum", "T_op,max", node.operating_c[1], "[degC]",
                           f"scenario: {where}.operating_c")]
        if node.uncertainty_k:
            margin = (Quantity("uncertainty margin", "U", node.uncertainty_k, "[K]",
                               "scenario: thermal.margins.uncertainty_k"),)
            cold, hot = "dT_cold = T_min - U - T_op,min", "dT_hot = T_op,max - T_max - U"
        else:
            margin, cold, hot = (), "dT_cold = T_min - T_op,min", "dT_hot = T_op,max - T_max"
        found.append(_thermal_trace(
            prefix, base + "cold_margin_k", f"Cold margin of {node.name} in {case.name}", "dT_cold", node.cold_margin_k,
            "[K]", cold,
            (Quantity("lowest temperature", "T_min", node.min_c, "[degC]", f"trace: {prefix}{base}min_c"), *margin,
             limits[0]),
            equation_id="thermal.cold_margin"))
        found.append(_thermal_trace(
            prefix, base + "hot_margin_k", f"Hot margin of {node.name} in {case.name}", "dT_hot", node.hot_margin_k,
            "[K]", hot,
            (limits[1], Quantity("highest temperature", "T_max", node.max_c, "[degC]", f"trace: {prefix}{base}max_c"),
             *margin),
            equation_id="thermal.hot_margin"))
    if node.survival_c is not None:
        limits += [Quantity("survival minimum", "T_sv,min", node.survival_c[0], "[degC]",
                            f"scenario: {where}.survival_c"),
                   Quantity("survival maximum", "T_sv,max", node.survival_c[1], "[degC]",
                            f"scenario: {where}.survival_c")]
    if node.uncertainty_k:
        rule = ("the first that holds: T_min - U < T_sv,min, T_max + U > T_sv,max, T_min - U < T_op,min, "
                "T_max + U > T_op,max; else within")
        margin = (Quantity("uncertainty margin", "U", node.uncertainty_k, "[K]",
                           "scenario: thermal.margins.uncertainty_k"),)
    else:
        rule = ("the first that holds: T_min < T_sv,min, T_max > T_sv,max, T_min < T_op,min, T_max > T_op,max; "
                "else within")
        margin = ()
    found.append(_thermal_trace(
        prefix, base + "status", f"Limits of {node.name} in {case.name}", "status", limit_status(node), "[-]", rule,
        (Quantity("lowest temperature", "T_min", node.min_c, "[degC]", f"trace: {prefix}{base}min_c"),
         Quantity("highest temperature", "T_max", node.max_c, "[degC]", f"trace: {prefix}{base}max_c"), *margin,
         *limits),
        equation_id="thermal.limit_status",
        notes=() if limits else ("the node has no operating or survival limits",)))
    return found


def _flow_traces(prefix: str, case: CaseResult, node: str, window: slice) -> list:
    found = []
    for kind, values in case.flows[node].items():
        integral, length = _integral(values, case.time_s, window)
        found.append(_thermal_trace(
            prefix, f"flow/{node}/{kind}", f"Orbit-average {kind} heat into {node} in {case.name}", "Q",
            case.orbit_average[node][kind], "[W]", "Q = J / T_w",
            (Quantity(f"{kind} heat into {node}, integrated over the window", "J", integral, "[J]",
                      "computed: the solve's heat flow, trapezoid rule"),
             Quantity("the window: the last full orbit", "T_w", length, "[s]", "computed: the solve's times")),
            equation_id="thermal.orbit_average"))
    return found


def _heater_traces(prefix: str, case: CaseResult, k: int, report: HeaterReport, window: slice) -> list:
    run = case.solution.integration
    dt = np.diff(run.time_s)
    on = run.heater_on[1:, k] if len(run.heater_on) > 1 else np.zeros(0, bool)
    on_s = float(np.sum(dt * on))
    span = float(run.time_s[-1] - run.time_s[0]) or 1.0
    base = f"heater/{report.name}/"
    power = Quantity("power while on", "P", report.power_w, "[W]", f"scenario: thermal.heaters[{report.name}].power_w")
    on_time = Quantity("time on", "t_on", on_s, "[s]", "computed: the solve's heater states, each step's length")
    found = [
        _thermal_trace(prefix, base + "duty", f"Duty of {report.name} in {case.name}", "d", report.duty, "[-]",
                       "d = t_on / T_run", (on_time, Quantity("the solve's length", "T_run", span, "[s]",
                                                              "computed: the solve's times")),
                       equation_id="thermal.heater_duty"),
        _thermal_trace(prefix, base + "energy_wh", f"Energy of {report.name} in {case.name}", "E", report.energy_wh,
                       "[W*h]", "E = t_on * P / 3600", (on_time, power), equation_id="thermal.heater_energy"),
    ]
    integral, length = _integral(run.heater_on[:, k].astype(float) * report.power_w, run.time_s, window)
    found.append(_thermal_trace(
        prefix, base + "orbit_average_w", f"Orbit-average power of {report.name} in {case.name}", "P_avg",
        report.orbit_average_w, "[W]", "P_avg = J / T_w",
        (Quantity("heater power integrated over the window", "J", integral, "[J]",
                  "computed: the heater's state times P, trapezoid rule"),
         Quantity("the window: the last full orbit", "T_w", length, "[s]", "computed: the solve's times")),
        equation_id="thermal.orbit_average"))
    if report.sized_w is not None:
        found.append(_thermal_trace(
            prefix, base + "sized_w", f"Sized power of {report.name} in {case.name}", "P_sized", report.sized_w, "[W]",
            "P_sized = the least constant power that holds the setpoint over the orbit",
            (Quantity("node", "node", report.node, "[-]", f"scenario: thermal.heaters[{report.name}].node"),),
            equation_id="thermal.heater_sized", notes=("found by the solver's search (decision T-12)",)))
    return found


def _radiator_traces(prefix: str, case: CaseResult, report: RadiatorReport, window: slice) -> list:
    network = case.network
    node_index = network.index(report.node)
    faces = [f for f in network.facets if f.radiator and f.node == node_index]
    e_rad = sum(SIGMA * f.emission_m2 for f in faces)
    integral, length = _integral(e_rad * case.solution.integration.temperature_k[:, node_index] ** 4, case.time_s,
                                 window)
    base = f"radiator/{report.node}/"
    averages = case.orbit_average[report.node]
    visible = sum(f.absorptance * f.area_m2 for f in faces) / max(
        sum(g.absorptance * g.area_m2 for g in network.facets if g.node == node_index), 1.0e-12)
    emission = case.loads.emission_w_k4[node_index]
    share = e_rad / emission if emission > 0 else 0.0
    flow = f"trace: {prefix}flow/{report.node}/"
    return [
        _thermal_trace(prefix, base + "emitted_w", f"Heat emitted by the radiator of {report.node} in {case.name}",
                       "Q_e", report.emitted_w, "[W]", "Q_e = J / T_w, J = integral of eps sigma A T^4",
                       (Quantity("emission integrated over the window", "J", integral, "[J]",
                                 "computed: the radiator faces' eps sigma A and the node's temperature"),
                        Quantity("the window: the last full orbit", "T_w", length, "[s]",
                                 "computed: the solve's times")),
                       equation_id="thermal.orbit_average"),
        _thermal_trace(prefix, base + "absorbed_w", f"Heat absorbed by the radiator of {report.node} in {case.name}",
                       "Q_a", report.absorbed_w, "[W]", "Q_a = f_vis * (Q_sol + Q_alb) + f_ir * Q_ir",
                       (Quantity("the radiator's share of the node's absorptance-area", "f_vis", visible, "[-]",
                                 "computed: the faces' absorptance and area"),
                        Quantity("orbit-average solar heat", "Q_sol", averages["solar"], "[W]", flow + "solar"),
                        Quantity("orbit-average albedo heat", "Q_alb", averages["albedo"], "[W]", flow + "albedo"),
                        Quantity("the radiator's share of the node's emission", "f_ir", share, "[-]",
                                 "computed: the faces' emissivity and area"),
                        Quantity("orbit-average planetary infrared", "Q_ir", averages["infrared"], "[W]",
                                 flow + "infrared")),
                       equation_id="thermal.radiator_absorbed"),
        _thermal_trace(prefix, base + "rejected_w", f"Heat rejected by the radiator of {report.node} in {case.name}",
                       "Q_r", report.rejected_w, "[W]", "Q_r = Q_e - Q_a",
                       (Quantity("heat emitted", "Q_e", report.emitted_w, "[W]", f"trace: {prefix}{base}emitted_w"),
                        Quantity("heat absorbed", "Q_a", report.absorbed_w, "[W]", f"trace: {prefix}{base}absorbed_w")),
                       equation_id="thermal.radiator_rejected"),
    ]


def _traces(case: CaseResult, spacecraft: str, window: slice) -> dict:
    """Every summary value's trace (:attr:`CaseResult.traces`)."""
    prefix = f"thermal/{spacecraft}/{case.name}/"
    found = []
    for i, node in enumerate(case.summary):
        found += _node_traces(prefix, case, i, node)
        found += _flow_traces(prefix, case, node.name, window)
    for k, report in enumerate(case.heaters):
        found += _heater_traces(prefix, case, k, report, window)
    for report in case.radiators:
        found += _radiator_traces(prefix, case, report, window)
    return dict(found)


def limit_events(network: Network, solution: Solution, spacecraft: str, case: str,
                 extremes: tuple | None = None) -> tuple[list[Event], list]:
    """The spans each node is outside its operating range (and survival
    range), as Timeline events of kind ``thermal limit``, and a finding
    per node that leaves its range. ``extremes`` (a meshed case, TM-05):
    ``(coldest, hottest)`` element temperatures per node (k, m) [degC],
    checked against the low and the high limit."""
    events, findings = [], []
    t = solution.time_s
    temp_c = solution.temperature_c
    cold, hot = (temp_c, temp_c) if extremes is None else extremes
    for i, node in enumerate(network.names):
        for label, limits in (("operating", network.operating_k[i]), ("survival", network.survival_k[i])):
            if limits is None:
                continue
            low, high = limits[0] - ZERO_C_K, limits[1] - ZERO_C_K
            for side, mask in (("below", cold[:, i] < low), ("above", hot[:, i] > high)):
                series = cold if side == "below" else hot
                spans = intervals(t, mask)
                for first, last in spans:
                    extreme = float(series[first:last + 1, i].min() if side == "below"
                                    else series[first:last + 1, i].max())
                    events.append(Event(THERMAL_LIMIT, spacecraft, float(t[first]), float(t[last]),
                                        f"{node} {side} {label}", detail=f"{case}: {node} {side} its {label} range "
                                        f"[{low:g}, {high:g}] degC", other="",
                                        quantities=(("temperature", extreme),), note=case))
                if spans:
                    worst = float(series[:, i][mask].min() if side == "below" else series[:, i][mask].max())
                    findings.append(Finding(f"{spacecraft}: thermal {case}: {node} goes {side} its {label} range "
                                            f"[{low:g}, {high:g}] degC, to {worst:.1f} degC", "thermal.limit",
                                            actual=f"{worst:.1f} degC",
                                            limit=f"{low:g} degC" if side == "below" else f"{high:g} degC"))
    return events, findings
