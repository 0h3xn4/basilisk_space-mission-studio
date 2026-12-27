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
"""The nodal network solved in time (design 2.7):

``C_i dT_i/dt = Q_abs,i(t) - E_i T_i^4 + sum_j G_ij (T_j - T_i)
+ sum_j sigma eA_ij (T_j^4 - T_i^4) + Q_diss,i + Q_heater,i``

with ``Q_abs`` the absorbed solar, albedo and planetary infrared of the
node's facets and ``E_i = sum eps sigma A`` over them.

- BDF2 (second-order backward differentiation, variable step, the first
  step backward Euler) with Newton's method on the whole network
  (decision T-07): A-stable, so stable for any step with the stiff
  ``T^4``, heat-pipe and heater terms, and second-order accurate. The
  step is the solver's, not the run's recording interval: absorbed loads
  are interpolated linearly in time.
- Heat pipes and heaters switch on the temperatures at the start of a
  step (T-08, T-12).
- The orbit-periodic start (``periodic``): from the steady state on
  orbit-averaged loads, the run's first orbit is repeated until no node
  changes by more than the tolerance over an orbit; the run is then
  solved from there.
- Every solve closes an energy balance (the heat stored against the
  trapezoidal integral of the net heat in); the step check solves again
  with half the step and reports the largest difference.

Temperatures are kelvin inside, degC at the edges. The time steps run in C++
where the installation has the library (``in_cpp``, decision CPP-7), else in
the numpy code here.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .. import native
from . import in_cpp, progress, sparse
from .network import ZERO_C_K, Network

SIGMA = 5.670374419e-8  # [W/(m^2*K^4)] Stefan-Boltzmann, CODATA 2018
_NEWTON_TOLERANCE_K = 1.0e-7  # [K]
_NEWTON_ITERATIONS = 200
_STEADY_GUESS_K = 293.15  # [K]
_FLOOR_K = 3.0  # [K] a node with no heat at all settles here (the solver's floor, not physics)


class ThermalSolveError(RuntimeError):
    """The solver did not converge, saying where."""


@dataclass
class Loads:
    """Absorbed environmental heat per node [W] on the run's times."""

    time_s: np.ndarray  # (n,)
    solar_w: np.ndarray  # (n, m)
    albedo_w: np.ndarray  # (n, m)
    infrared_w: np.ndarray  # (n, m)
    emission_w_k4: np.ndarray  # (m,) E_i = sum eps sigma A
    breaks_s: np.ndarray = field(default_factory=lambda: np.zeros(0))  # [s] where the loads jump (eclipse)
    #: (n, m) [W] heat dissipated inside the nodes that follows the run (R14: wheel motors; R7: profiles), or None.
    internal_w: np.ndarray | None = None
    #: (n,) the flown plan's pointing mode (an index into ``schema.thermal.PLAN_MODES``, NaN outside the plan) on
    #: :attr:`time_s`, for heater set points per mode (R7); None without a plan.
    mode: np.ndarray | None = None

    def mode_at(self, t: float) -> float | None:
        """The plan's mode at time ``t`` [s] (the last sample at or
        before it), or None without a plan."""
        if self.mode is None or not len(self.mode):
            return None
        k = int(np.clip(np.searchsorted(self.time_s, t, side="right") - 1, 0, len(self.mode) - 1))
        return float(self.mode[k])

    def total(self) -> np.ndarray:
        total = self.solar_w + self.albedo_w + self.infrared_w
        return total if self.internal_w is None else total + self.internal_w

    def at(self, t: np.ndarray, which: str = "total") -> np.ndarray:
        """Loads interpolated linearly at times ``t`` (k,) -> (k, m);
        ``which`` "internal" is zero without :attr:`internal_w`."""
        if which == "internal" and self.internal_w is None:
            return np.zeros((len(np.atleast_1d(t)), self.solar_w.shape[1]))
        values = self.total() if which == "total" else getattr(self, f"{which}_w")
        return np.column_stack([np.interp(t, self.time_s, values[:, i]) for i in range(values.shape[1])])


def loads(network: Network, time_s: np.ndarray, solar: np.ndarray, albedo: np.ndarray,
          infrared: np.ndarray) -> Loads:
    """The :class:`Loads` of ``network`` from incident fluxes per facet
    (n, f) [W/m^2] (``Environment.fluxes``)."""
    if network.sparse:
        return _sparse_loads(network, time_s, solar, albedo, infrared)
    m = len(network.names)
    w_vis = np.zeros((solar.shape[1], m))
    w_ir = np.zeros((solar.shape[1], m))
    emission = np.zeros(m)
    for facet in network.facets:
        w_vis[facet.facet, facet.node] += facet.absorptance * facet.area_m2
        w_ir[facet.facet, facet.node] += facet.emissivity * facet.area_m2
        emission[facet.node] += SIGMA * facet.emission_m2
    absorbed = solar @ w_vis
    total = absorbed.sum(axis=1)
    # Times around a jump of the loads (eclipse entry and exit between two recorded samples): the solver
    # steps on them, so the loads are linear within every step and the integration keeps its order.
    jump = np.abs(np.diff(total)) > 0.05 * max(float(np.abs(total).max()), 1.0e-12)
    breaks = np.unique(np.concatenate([np.asarray(time_s, float)[:-1][jump], np.asarray(time_s, float)[1:][jump]]))
    return Loads(np.asarray(time_s, float), absorbed, albedo @ w_vis, infrared @ w_ir, emission, breaks)


def _per_node(network: Network, values: np.ndarray, coefficients: np.ndarray, facet: np.ndarray,
              node: np.ndarray) -> np.ndarray:
    """``(n, m)``: per node, the sum over its facets of ``values[:, facet]
    * coefficient`` (one node per facet), without a dense facet-by-node
    matrix (a meshed network, TM-03)."""
    out = np.zeros((values.shape[0], len(network.names)))
    if not len(facet):
        return out
    order = np.argsort(node, kind="stable")
    contrib = values[:, facet[order]] * coefficients[order]
    sorted_nodes = node[order]
    starts = np.r_[0, np.nonzero(np.diff(sorted_nodes))[0] + 1]
    out[:, sorted_nodes[starts]] = np.add.reduceat(contrib, starts, axis=1)
    return out


def _sparse_loads(network: Network, time_s: np.ndarray, solar: np.ndarray, albedo: np.ndarray,
                  infrared: np.ndarray) -> Loads:
    """:func:`loads` for a meshed network: the same sums, per facet."""
    facet = np.array([f.facet for f in network.facets], dtype=np.int64)
    node = np.array([f.node for f in network.facets], dtype=np.int64)
    vis = np.array([f.absorptance * f.area_m2 for f in network.facets])
    ir = np.array([f.emissivity * f.area_m2 for f in network.facets])
    emission = np.bincount(node, np.array([SIGMA * f.emission_m2 for f in network.facets]),
                           minlength=len(network.names)) if len(node) else np.zeros(len(network.names))
    absorbed = _per_node(network, solar, vis, facet, node)
    total = absorbed.sum(axis=1)
    jump = np.abs(np.diff(total)) > 0.05 * max(float(np.abs(total).max()), 1.0e-12)
    breaks = np.unique(np.concatenate([np.asarray(time_s, float)[:-1][jump], np.asarray(time_s, float)[1:][jump]]))
    return Loads(np.asarray(time_s, float), absorbed, _per_node(network, albedo, vis, facet, node),
                 _per_node(network, infrared, ir, facet, node), emission, breaks)


@dataclass
class Integration:
    """One integration: temperatures [K] at the solver's times, the heaters'
    and heat pipes' states (on during the step ending there)."""

    time_s: np.ndarray  # (k,)
    temperature_k: np.ndarray  # (k, m)
    heater_on: np.ndarray  # (k, h) bool
    pipe_on: np.ndarray  # (k, p) bool


def grid(start_s: float, end_s: float, step_s: float, breaks_s: np.ndarray | None = None) -> np.ndarray:
    """Times from ``start_s`` to ``end_s`` by ``step_s``, the last step
    shortened to end exactly at ``end_s``, with ``breaks_s`` (where the
    loads jump) added and any step shorter than a tenth of ``step_s`` that
    they make merged away."""
    count = max(int(np.ceil((end_s - start_s) / step_s - 1.0e-9)), 1)
    times = start_s + step_s * np.arange(count + 1)
    times[-1] = end_s
    if breaks_s is None or not len(breaks_s):
        return times
    inside = breaks_s[(breaks_s > start_s) & (breaks_s < end_s)]
    merged = np.unique(np.concatenate([times, inside]))
    keep = [merged[0]]
    for t in merged[1:-1]:
        if t - keep[-1] >= 0.1 * step_s or t in inside:
            if keep[-1] not in inside and t in inside and t - keep[-1] < 0.1 * step_s and len(keep) > 1:
                keep[-1] = t
            else:
                keep.append(t)
    if merged[-1] - keep[-1] < 0.1 * step_s and len(keep) > 1 and keep[-1] not in inside:
        keep[-1] = merged[-1]
    else:
        keep.append(merged[-1])
    return np.asarray(keep)


def _pipe_matrix(network: Network, temperature: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m = len(network.names)
    k = np.zeros((m, m))
    on = np.zeros(len(network.heat_pipes), dtype=bool)
    for index, pipe in enumerate(network.heat_pipes):
        hot = max(temperature[pipe.i], temperature[pipe.j])
        on[index] = pipe.low_k <= hot <= pipe.high_k
        g = pipe.on_w_k if on[index] else pipe.off_w_k
        k[pipe.i, pipe.i] -= g
        k[pipe.j, pipe.j] -= g
        k[pipe.i, pipe.j] += g
        k[pipe.j, pipe.i] += g
    return k, on


def _pipe_links(network: Network, temperature: np.ndarray) -> tuple[tuple, np.ndarray]:
    """The heat pipes of a sparse network as links ``(i, j, g)`` and their
    states, as :func:`_pipe_matrix` takes them."""
    on = np.zeros(len(network.heat_pipes), dtype=bool)
    g = np.zeros(len(network.heat_pipes))
    for index, pipe in enumerate(network.heat_pipes):
        hot = max(temperature[pipe.i], temperature[pipe.j])
        on[index] = pipe.low_k <= hot <= pipe.high_k
        g[index] = pipe.on_w_k if on[index] else pipe.off_w_k
    i = np.array([p.i for p in network.heat_pipes], dtype=np.int64)
    j = np.array([p.j for p in network.heat_pipes], dtype=np.int64)
    return (i, j, g), on


def _newton_sparse(network: Network, base: np.ndarray, guess: np.ndarray, source: np.ndarray, k_links: tuple,
                   c_over_dt: np.ndarray, emission: np.ndarray, where: str, factor: float = 0.0,
                   enthalpy_base: np.ndarray | None = None) -> np.ndarray:
    """:func:`_newton` for a meshed network (``thermal.sparse``): the
    conductors' conductances and the heat pipes' links ``k_links``
    (``(g, (i, j, g))``), the radiative links by their secant
    conductance."""
    g_cond, (pi, pj, pg) = k_links
    ci, cj, _value = network.link_arrays("conductors")
    ri, rj, rea = network.link_arrays("links")
    i = np.concatenate([ci, pi, ri])
    j = np.concatenate([cj, pj, rj])
    fixed_g = np.concatenate([g_cond, pg])
    t = guess.copy()
    for _ in range(_NEWTON_ITERATIONS):
        t3 = t * t * t
        if enthalpy_base is None:
            storage, storage_jac = c_over_dt * (t - base), c_over_dt
        else:
            storage, storage_jac = factor * (network.enthalpy(t) - enthalpy_base), factor * network.heat_capacity(t)
        rad_q, h = sparse.secant_radiation(ri, rj, rea, SIGMA, t)
        g = np.concatenate([fixed_g, h])
        residual = storage - (source - emission * t3 * t + sparse.flow_in(i[:len(fixed_g)], j[:len(fixed_g)],
                                                                           fixed_g, t) + rad_q)
        try:
            delta = sparse.solve_spd(storage_jac + 4.0 * emission * t3, i, j, g, -residual,
                                     network._arrays.setdefault("preconditioner", sparse.Preconditioner()))
        except sparse.SparseSolveError as exc:
            raise ThermalSolveError(f"{where}: {exc} (a node with no capacitance and no path?)") from exc
        limit = float(np.abs(delta).max())
        if limit > 50.0:
            delta *= 50.0 / limit  # [K] damping far from the solution
            limit = 50.0
        t = np.maximum(t + delta, _FLOOR_K)
        if limit < _NEWTON_TOLERANCE_K or np.all((t <= _FLOOR_K) | (np.abs(delta) < 1e-7)):
            return t
    raise ThermalSolveError(f"{where}: Newton did not converge in {_NEWTON_ITERATIONS} iterations")


def _radiation(network: Network, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Net radiative-link heat into each node [W] and its Jacobian."""
    m = len(network.names)
    q = np.zeros(m)
    jac = np.zeros((m, m))
    for link in network.links:
        c = SIGMA * link.value
        flow = c * (t[link.j] ** 4 - t[link.i] ** 4)
        q[link.i] += flow
        q[link.j] -= flow
        di, dj = 4.0 * c * t[link.i] ** 3, 4.0 * c * t[link.j] ** 3
        jac[link.i, link.i] -= di
        jac[link.i, link.j] += dj
        jac[link.j, link.j] -= dj
        jac[link.j, link.i] += di
    return q, jac


def _heater_power(network: Network, on: np.ndarray, fixed: dict | None) -> np.ndarray:
    power = np.zeros(len(network.names))
    for index, heater in enumerate(network.heaters):
        if fixed is not None and heater.name in fixed:
            value = fixed[heater.name]
        elif on[index]:
            value = heater.power_w
        else:
            continue
        if heater.targets:  # a meshed node: spread by area (TM-04)
            power[list(heater.targets)] += value * np.asarray(heater.shares)
        else:
            power[heater.node] += value
    return power


def _newton(network: Network, base: np.ndarray, guess: np.ndarray, source: np.ndarray, k_matrix: np.ndarray,
            c_over_dt: np.ndarray, emission: np.ndarray, where: str, factor: float = 0.0,
            enthalpy_base: np.ndarray | None = None) -> np.ndarray:
    """Solve ``c_over_dt (T - base) = source - E T^4 + K T + R(T)`` from
    ``guess`` (with ``c_over_dt`` zero: the steady state); with
    ``enthalpy_base`` (a node with a specific-heat table), the storage term
    is ``factor (H(T) - enthalpy_base)`` instead, ``dH/dT = C(T)``."""
    t = guess.copy()
    diagonal = np.diag_indices(len(t))
    links = bool(network.links)
    for _ in range(_NEWTON_ITERATIONS):
        t3 = t * t * t
        if enthalpy_base is None:
            storage, storage_jac = c_over_dt * (t - base), c_over_dt
        else:
            storage, storage_jac = factor * (network.enthalpy(t) - enthalpy_base), factor * network.heat_capacity(t)
        residual = storage - (source - emission * t3 * t + k_matrix @ t)
        jac = -k_matrix
        jac[diagonal] += storage_jac + 4.0 * emission * t3
        if links:
            rad, rad_jac = _radiation(network, t)
            residual -= rad
            jac -= rad_jac
        try:
            delta = np.linalg.solve(jac, -residual)
        except np.linalg.LinAlgError as exc:
            raise ThermalSolveError(f"{where}: the network is singular (a node with no capacitance and no path?)") \
                from exc
        limit = float(np.abs(delta).max())
        if limit > 50.0:
            delta *= 50.0 / limit  # [K] damping far from the solution
            limit = 50.0
        t = np.maximum(t + delta, _FLOOR_K)
        if limit < _NEWTON_TOLERANCE_K or np.all((t <= _FLOOR_K) | (np.abs(delta) < 1e-7)):
            return t
    raise ThermalSolveError(f"{where}: Newton did not converge in {_NEWTON_ITERATIONS} iterations")


def _backup(heater, sensed: float, closed: bool) -> bool:
    """A backup thermostat's state (R7): it opens above its off set
    point and closes below its on set point; always closed without one."""
    if heater.backup_k is None:
        return True
    if sensed > heater.backup_k[1]:
        return False
    if sensed < heater.backup_k[0]:
        return True
    return closed


def _failed(network: Network, on: np.ndarray) -> None:
    """Hold each failed main thermostat (R7): stuck closed, stuck open."""
    for index, heater in enumerate(network.heaters):
        if heater.failure == "stuck_closed":
            on[index] = True
        elif heater.failure == "stuck_open":
            on[index] = False


def integrate(network: Network, loads_: Loads, times: np.ndarray, start_k: np.ndarray,
              heaters_on: np.ndarray | None = None, fixed_heaters: dict | None = None,
              before: tuple[np.ndarray, float] | None = None) -> Integration:
    """BDF2 over ``times`` from ``start_k`` (module docstring).
    ``fixed_heaters`` maps a heater's name to a constant power (sizing).
    ``before`` is ``(temperatures, step)`` one step before the start, so a
    continued integration keeps second order from its first step."""
    if native.core():
        try:
            return Integration(times, *in_cpp.integrate(network, loads_, times, start_k, heaters_on, fixed_heaters,
                                                        before))
        except in_cpp.NotSolved as exc:
            raise ThermalSolveError(f"step to t = {times[exc.step]:.0f} s: {exc}") from exc
    m = len(network.names)
    absorbed = loads_.at(times)
    temperature = np.empty((len(times), m))
    temperature[0] = start_k
    on = np.zeros(len(network.heaters), dtype=bool) if heaters_on is None else heaters_on.copy()
    heater_history = np.zeros((len(times), len(network.heaters)), dtype=bool)
    pipe_history = np.zeros((len(times), len(network.heat_pipes)), dtype=bool)
    # The main thermostat's state (``on``) and a backup thermostat's in series (R7); the heater is on when both
    # are closed. A failed main thermostat is held: stuck closed (on) or stuck open (off).
    closed = np.ones(len(network.heaters), dtype=bool)
    for index, heater in enumerate(network.heaters):
        on[index] = on[index] if heater.sense(start_k) >= heater.set_points(loads_.mode_at(times[0]))[0] else True
        closed[index] = _backup(heater, heater.sense(start_k), True)
    _failed(network, on)
    heater_history[0] = on & closed
    if network.sparse:
        k_fixed = None if network.conductance_tables else network.conductances()
    else:
        k_fixed = None if network.conductance_tables else network.conductance_matrix()
    for step in range(1, len(times)):
        previous = temperature[step - 1]
        mode = loads_.mode_at(times[step - 1])
        for index, heater in enumerate(network.heaters):
            sensed = heater.sense(previous)
            on_k, off_k = heater.set_points(mode)
            if sensed < on_k:
                on[index] = True
            elif sensed > off_k:
                on[index] = False
            closed[index] = _backup(heater, sensed, closed[index])
        _failed(network, on)
        active = on & closed
        if network.sparse:
            k_pipes, pipes_on = _pipe_links(network, previous)
            k_cond = k_fixed if k_fixed is not None else network.conductances(previous)
        else:
            k_pipes, pipes_on = _pipe_matrix(network, previous)
            k_cond = k_fixed if k_fixed is not None else network.conductance_matrix(previous)
        dt = times[step] - times[step - 1]
        source = absorbed[step] + network.dissipation_w + _heater_power(network, active, fixed_heaters)
        if step == 1 and before is not None:  # BDF2 continued from an earlier integration
            w = dt / before[1]
            a0 = (1.0 + 2.0 * w) / (1.0 + w)
            base = ((1.0 + w) * previous - w * w / (1.0 + w) * before[0]) / a0
        elif step == 1:  # backward Euler
            a0, base = 1.0, previous
        else:  # variable-step BDF2
            w = dt / (times[step - 1] - times[step - 2])
            a0 = (1.0 + 2.0 * w) / (1.0 + w)
            base = ((1.0 + w) * previous - w * w / (1.0 + w) * temperature[step - 2]) / a0
        guess = previous if step == 1 else np.maximum(2.0 * previous - temperature[step - 2], _FLOOR_K)
        enthalpy_base = None
        if network.capacitance_tables:  # BDF2 on the enthalpy: the same combination of earlier states
            if step == 1 and before is not None:
                enthalpy_base = ((1.0 + w) * network.enthalpy(previous)
                                 - w * w / (1.0 + w) * network.enthalpy(before[0])) / a0
            elif step == 1:
                enthalpy_base = network.enthalpy(previous)
            else:
                enthalpy_base = ((1.0 + w) * network.enthalpy(previous)
                                 - w * w / (1.0 + w) * network.enthalpy(temperature[step - 2])) / a0
        newton = _newton_sparse if network.sparse else _newton
        k_total = (k_cond, k_pipes) if network.sparse else k_cond + k_pipes
        temperature[step] = newton(network, base, guess, source, k_total,
                                   a0 * network.capacitance_j_k / dt, loads_.emission_w_k4,
                                   f"step to t = {times[step]:.0f} s", a0 / dt, enthalpy_base)
        heater_history[step] = active
        pipe_history[step] = pipes_on
    return Integration(times, temperature, heater_history, pipe_history)


def steady_state(network: Network, mean_loads_w: np.ndarray, emission: np.ndarray,
                 heater_power_w: np.ndarray | None = None) -> np.ndarray:
    """The steady state [K] on constant loads (heaters off unless given);
    heat pipes take the state of the solution (iterated)."""
    source = mean_loads_w + network.dissipation_w + (0.0 if heater_power_w is None else heater_power_w)
    radiating = emission > 0.0
    t = np.full(len(network.names), _STEADY_GUESS_K)
    if radiating.any():  # each radiating node alone in radiative balance with all the heat: a good start
        alone = (max(float(source.sum()), 1.0e-6) / emission[radiating].sum()) ** 0.25
        t[:] = max(alone, _FLOOR_K)
    if network.sparse:
        k_cond = network.conductances(t)
        for _ in range(20):
            k_pipes, _on = _pipe_links(network, t)
            new = _newton_sparse(network, t, t, source, (k_cond, k_pipes), np.zeros(len(t)), emission,
                                 "steady state")
            k_cond = network.conductances(new)
            if np.max(np.abs(new - t)) < 1.0e-6:
                return new
            t = new
        return t
    k_cond = network.conductance_matrix(t)
    for _ in range(20):
        k_pipes, _on = _pipe_matrix(network, t)
        new = _newton(network, t, t, source, k_cond + k_pipes, np.zeros(len(t)), emission, "steady state")
        k_cond = network.conductance_matrix(new)
        if np.max(np.abs(new - t)) < 1.0e-6:
            return new
        t = new
    return t


@dataclass
class Periodic:
    """How the orbit-periodic start converged."""

    orbits: int
    residual_k: float  # [K] largest change of a node over the last orbit
    converged: bool
    period_s: float


@dataclass
class Solution:
    """A solve over the run window (design 2.7)."""

    integration: Integration
    start: str
    periodic: Periodic | None
    energy_residual_j: float  # [J]
    energy_throughput_j: float  # [J]
    step_check_k: float | None  # [K] largest difference with half the step
    warnings: list = field(default_factory=list)

    @property
    def time_s(self) -> np.ndarray:
        return self.integration.time_s

    @property
    def temperature_c(self) -> np.ndarray:
        return self.integration.temperature_k - ZERO_C_K


def _periodic_start(network: Network, loads_: Loads, start_s: float, period_s: float, step_s: float,
                    tolerance_k: float, max_orbits: int, fixed_heaters: dict | None, warm: tuple | None = None) -> tuple:
    """``(T, heaters on, before, Periodic)`` at the start of the converged
    orbit; ``warm`` is a previous solve's ``(T, on, before)`` to start from
    instead of the steady state (sizing, sweeps)."""
    orbit = grid(start_s, start_s + period_s, step_s, loads_.breaks_s)
    if warm is not None:
        t0, on, before = warm
    else:
        mean = loads_.at(orbit)[:-1].mean(axis=0)
        t0 = steady_state(network, mean, loads_.emission_w_k4)
        on, before = None, None
    residual = float("inf")
    # Nodes a thermostat holds cycle at their own pace, not the orbit's: they are bounded by the
    # thermostat and left out of the residual and the drift (T-34), unless every node has one.
    # A meshed network is judged by its named nodes' capacity-weighted means (TM-03): an element beside a
    # thermostat-held unit follows the unit's own pace, as the lumped node holding it never did.
    named = _NamedMeans(network)
    judged = np.ones(named.count, bool)
    for heater in network.heaters:
        judged[named.of(heater.node)] = False
        judged[named.of(list(heater.targets))] = False
    if not judged.any():
        judged[:] = True
    means = []  # each orbit's mean temperature, for the extrapolation (T-34)
    jump = {"last": None, "damping": 1.0}
    for count in range(1, max_orbits + 1):
        run = integrate(network, loads_, orbit, t0, on, fixed_heaters, before)
        end = run.temperature_k[-1]
        mean = named.mean(_orbit_mean(run))[judged]
        change = float(max(np.max(np.abs(named.mean(end) - named.mean(t0))[judged]),
                           np.max(np.abs(mean - means[-1])) if means else float("inf")))
        means.append(mean)
        # What is left to go, not the last orbit's change: a slow mode contracting by rho per orbit
        # still has change * rho / (1 - rho) ahead of it (T-34).
        rho = _contraction(means)
        residual = change / (1.0 - rho) if rho is not None else change
        on = run.heater_on[-1]
        if np.isfinite(residual):
            left = f"{residual:.3g} K left to go"
        else:
            left = "restarted after the jump ahead, nothing to compare with yet" if jump["last"] is not None and \
                len(means) == 1 else "nothing to compare with yet"
        progress.report(progress.ORBIT, f"orbit {count} of at most {max_orbits}: {left} (tolerance {tolerance_k:g} K)",
                        orbit=count, max_orbits=max_orbits, residual_k=residual, tolerance_k=tolerance_k)
        if residual < tolerance_k and before is not None and (rho is not None or count >= max_orbits):
            return end, on, (run.temperature_k[-2], float(orbit[-1] - orbit[-2])), \
                Periodic(count, residual, True, period_s)
        step = _extrapolated(means, jump) if warm is None else None
        if step is not None:
            t0, before = end.copy(), None
            named.jump(t0, judged, step)  # a jump: the next orbit restarts its BDF2 history
            progress.report(progress.STAGE, f"jumping ahead along the slow drift: up to {float(np.max(np.abs(step))):.3g} K "
                            "(extrapolated from the last orbits)")
            jump["last"] = step
            means.clear()
        else:  # a plain orbit, carrying the BDF2 history
            t0 = end
            before = (run.temperature_k[-2], float(orbit[-1] - orbit[-2]))
    return t0, on, before, Periodic(max_orbits, residual, False, period_s)


class _NamedMeans:
    """The temperatures the periodic start judges: each node's own, or for
    a meshed network (``Network.group_of``) each named node's
    capacity-weighted mean of its elements."""

    def __init__(self, network: Network):
        self.groups = network.group_of
        if self.groups is None:
            self.count = len(network.names)
            return
        self.count = int(self.groups.max()) + 1
        self.weights = np.asarray(network.capacitance_j_k, dtype=float)
        self.total = np.bincount(self.groups, self.weights, self.count)

    def of(self, nodes):
        """The judged entries of network node(s) ``nodes``."""
        return nodes if self.groups is None else self.groups[nodes]

    def mean(self, temperature_k: np.ndarray) -> np.ndarray:
        if self.groups is None:
            return temperature_k
        return np.bincount(self.groups, self.weights * temperature_k, self.count) / self.total

    def jump(self, t0: np.ndarray, judged: np.ndarray, step: np.ndarray) -> None:
        """Move ``t0`` by ``step`` (per judged entry), in place."""
        if self.groups is None:
            t0[judged] += step
            return
        moved = np.zeros(self.count)
        moved[judged] = step
        t0 += moved[self.groups]


def _orbit_mean(run: Integration) -> np.ndarray:
    """Each node's time-averaged temperature over an orbit [K]."""
    dt = np.diff(run.time_s)
    mid = 0.5 * (run.temperature_k[1:] + run.temperature_k[:-1])
    return (dt @ mid) / (run.time_s[-1] - run.time_s[0])


def _contraction(means: list) -> float | None:
    """The ratio by which the orbit means' change shrinks per orbit, from
    the last three orbits (0 <= rho < 1), or None before three orbits or
    when the means do not change."""
    if len(means) < 3:
        return None
    d1, d2 = means[-2] - means[-3], means[-1] - means[-2]
    if float(d1 @ d1) < 1.0e-24:
        return 0.0
    rho = float(d2 @ d1) / float(d1 @ d1)
    return min(max(rho, 0.0), 0.999)


def _extrapolated(means: list, jump: dict) -> np.ndarray | None:
    """How far the start should move when one slow mode dominates
    (T-34): with three orbits whose mean temperatures change by a steady
    ratio rho per orbit (two estimates within 5 % of each other, 0.5 <
    rho < 0.999), the remaining drift's geometric sum,
    ``(m_k - m_k-1) rho / (1 - rho)``, at most 50 K; halved for good each
    time the drift turns back after a jump (an overshoot, for instance
    across a thermostat's switching). None otherwise. Fast nodes, whose
    mean does not drift, do not move."""
    if len(means) < 3:
        return None
    d1, d2 = means[-2] - means[-3], means[-1] - means[-2]
    if jump["last"] is not None and len(means) == 3:
        if float((means[-1] - means[-3]) @ jump["last"]) < 0.0:
            jump["damping"] *= 0.5
    if float(d1 @ d1) < 1.0e-18 or len(means) < 4:
        return None
    d0 = means[-3] - means[-4]
    if float(d0 @ d0) < 1.0e-18:
        return None
    rho, rho_before = float(d2 @ d1) / float(d1 @ d1), float(d1 @ d0) / float(d0 @ d0)
    if not 0.5 < rho < 0.999 or abs(rho - rho_before) > 0.05 * rho:
        return None
    step = d2 * rho / (1.0 - rho) * jump["damping"]
    largest = float(np.max(np.abs(step)))
    return step * (50.0 / largest) if largest > 50.0 else step


def energy_balance(network: Network, loads_: Loads, run: Integration,
                   fixed_heaters: dict | None = None) -> tuple[float, float]:
    """``(residual, throughput)`` [J]: the heat stored, ``sum C (T_end -
    T_start)``, minus the trapezoidal integral of the net heat in
    (absorbed, dissipated and heater heat less emission; internal
    exchanges cancel); throughput is all the heat that came in. Heater
    power is constant over each step, as the solver applies it."""
    stored = float(np.sum(network.enthalpy(run.temperature_k[-1]) - network.enthalpy(run.temperature_k[0])))
    dt = np.diff(run.time_s)
    absorbed = loads_.at(run.time_s).sum(axis=1) + network.dissipation_w.sum()
    emitted = (loads_.emission_w_k4 * run.temperature_k ** 4).sum(axis=1)
    heaters = np.array([_heater_power(network, on, fixed_heaters).sum() for on in run.heater_on[1:]])
    smooth = absorbed - emitted
    net = float(np.sum(dt * 0.5 * (smooth[1:] + smooth[:-1])) + np.sum(dt * heaters))
    throughput = float(np.sum(dt * 0.5 * (absorbed[1:] + absorbed[:-1])) + np.sum(dt * heaters))
    return stored - net, throughput


def solve(network: Network, loads_: Loads, solver, period_s: float, start_s: float | None = None,
          end_s: float | None = None, step_check: bool = True, fixed_heaters: dict | None = None,
          warm: tuple | None = None) -> Solution:
    """Solve the network over the run window (``start_s`` to ``end_s``,
    the loads' span by default) with the ``ThermalSolverConfig``
    ``solver`` (module docstring)."""
    start_s = float(loads_.time_s[0]) if start_s is None else start_s
    end_s = float(loads_.time_s[-1]) if end_s is None else end_s
    warnings = []
    periodic = None
    on, before = None, None
    if solver.start == "fixed":
        guess = np.where(np.isnan(network.initial_k),
                         (solver.initial_c + ZERO_C_K) if solver.initial_c is not None else np.nan, network.initial_k)
        if np.isnan(guess).any():
            missing = [n for n, v in zip(network.names, guess, strict=True) if np.isnan(v)]
            raise ThermalSolveError(f"start 'fixed' needs an initial temperature for {', '.join(missing)}")
        t0 = guess
    elif solver.start == "steady" or not np.isfinite(period_s) or start_s + period_s > end_s + 1.0e-6:
        if solver.start == "periodic":
            warnings.append("the run is shorter than an orbit: started from the steady state on its average loads")
        window = grid(start_s, end_s, solver.time_step_s)
        t0 = steady_state(network, loads_.at(window).mean(axis=0), loads_.emission_w_k4)
    else:
        progress.report(progress.STAGE, "finding the orbit-periodic start")
        t0, on, before, periodic = _periodic_start(network, loads_, start_s, period_s, solver.time_step_s,
                                                   solver.tolerance_k, solver.max_orbits, fixed_heaters, warm)
        if not periodic.converged:
            warnings.append(f"the orbit-periodic start did not converge in {periodic.orbits} orbits "
                            f"(last change {periodic.residual_k:.3g} K); raise max_orbits")
    times = grid(start_s, end_s, solver.time_step_s, loads_.breaks_s)
    progress.report(progress.STAGE, f"solving the run window ({len(times) - 1} steps of {solver.time_step_s:g} s)")
    run = integrate(network, loads_, times, t0, on, fixed_heaters, before)
    residual, throughput = energy_balance(network, loads_, run, fixed_heaters)
    check = None
    if step_check:
        progress.report(progress.STAGE, "checking the time step (solving again with half the step)")
        half_before = None if before is None else (before[0], before[1])
        half = integrate(network, loads_, grid(start_s, end_s, solver.time_step_s / 2.0, loads_.breaks_s), t0, on,
                         fixed_heaters,
                         half_before)
        check = float(np.max(np.abs(np.interp(times, half.time_s, half.temperature_k[:, 0]) - run.temperature_k[:, 0])))
        for i in range(1, len(network.names)):
            diff = np.abs(np.interp(times, half.time_s, half.temperature_k[:, i]) - run.temperature_k[:, i])
            check = max(check, float(diff.max()))
    return Solution(run, solver.start, periodic, residual, throughput, check, warnings)


def size_heater(network: Network, loads_: Loads, solver, period_s: float, heater_name: str,
                resolution_w: float = 0.1, start_s: float | None = None) -> float:
    """The least constant power [W] of heater ``heater_name`` that keeps
    its node at or above its ``on`` setpoint over the orbit-periodic
    solution (decision T-12), found by bisection to ``resolution_w``."""
    heater = next(h for h in network.heaters if h.name == heater_name)
    start_s = float(loads_.time_s[0]) if start_s is None else start_s
    span = period_s if np.isfinite(period_s) else float(loads_.time_s[-1] - start_s)

    state: dict = {}

    def margin(power: float) -> float:
        """The node's coldest temperature less its setpoint [K] with the
        heater at ``power``, warm-started from the previous evaluation."""
        with progress.quiet():  # its own orbits and stages are not news; its step is (below)
            sol = solve(network, loads_, solver, span, start_s, start_s + span, step_check=False,
                        fixed_heaters={heater_name: power}, warm=state.get("warm"))
        run = sol.integration
        state["warm"] = (run.temperature_k[-1], run.heater_on[-1], (run.temperature_k[-2],
                                                                     float(run.time_s[-1] - run.time_s[-2])))
        found = float(np.min(heater.sense(run.temperature_k))) - heater.on_k
        state["steps"] = state.get("steps", 0) + 1
        progress.report(progress.SIZING, f"sizing heater {heater_name}, step {state['steps']}: {power:.2f} W keeps "
                        f"it {found:+.3f} K from its 'on' setpoint", heater=heater_name, power_w=power, margin_k=found)
        return found

    low, f_low = 0.0, margin(0.0)
    if f_low >= 0.0:
        return 0.0
    high = max(heater.power_w, 1.0)
    f_high = margin(high)
    while f_high < 0.0:
        low, f_low = high, f_high
        high *= 2.0
        if high > 1.0e5:
            raise ThermalSolveError(f"heater {heater_name!r}: no power up to 100 kW holds its node at its setpoint")
        f_high = margin(high)
    side = 0
    while high - low > resolution_w:  # Illinois (regula falsi): the margin grows smoothly with the power
        mid = high - f_high * (high - low) / (f_high - f_low)
        mid = min(max(mid, low + 0.25 * resolution_w), high - 0.25 * resolution_w)
        f_mid = margin(mid)
        if f_mid >= 0.0:
            high, f_high = mid, f_mid
            if side == 1:
                f_low *= 0.5
            side = 1
        else:
            low, f_low = mid, f_mid
            if side == -1:
                f_high *= 0.5
            side = -1
        if abs(f_mid) < 1.0e-3 and f_mid >= 0.0:  # [K] within a millikelvin above the setpoint
            break
    return high
