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
"""The time steps of the thermal solver in C++ (``cpp/core/thermal.cpp``,
decision CPP-7): what :func:`.solver.integrate` runs where the installation
has the library. The methods and tolerances are those of the numpy code, and
the interpreter lock is free for the whole integration."""

from __future__ import annotations

import ctypes
from ctypes import POINTER, c_double, c_int, c_int64, c_uint8

import numpy as np

from .. import native

_DOUBLES, _INTEGERS, _BYTES = POINTER(c_double), POINTER(c_int64), POINTER(c_uint8)

#: ``sms::thermal::Outcome`` in words, as the numpy code says it.
#: What the reader can look for when the network of a case cannot be solved.
LOOSE = " (a node with no path to space, or a meshed node whose parts do not touch?)"
_WHY = {
    1: "a node has no capacity, no emission and no link" + LOOSE,
    2: "the network matrix is not positive definite" + LOOSE,
    3: "the conjugate gradients did not converge" + LOOSE,
    4: "the network is singular" + LOOSE,
    5: "Newton did not converge",
}


class NotSolved(RuntimeError):
    """The integration stopped: at which step, and why."""

    def __init__(self, step: int, why: str):
        super().__init__(why)
        self.step = step


class _Network(ctypes.Structure):
    """``sms_thermal_network`` of ``sms_core.h``, field by field."""

    _fields_ = [
        ("nodes", c_int64), ("dense", c_int64),
        ("capacitance_j_k", _DOUBLES), ("dissipation_w", _DOUBLES), ("emission_w_k4", _DOUBLES),
        ("conductors", c_int64), ("conductor_nodes", _INTEGERS), ("conductor_w_k", _DOUBLES),
        ("conductor_tables", c_int64), ("conductor_table_of", _INTEGERS), ("conductor_table_factor", _DOUBLES),
        ("conductor_table_start", _INTEGERS), ("conductor_table_rows", _DOUBLES),
        ("pipes", c_int64), ("pipe_nodes", _INTEGERS), ("pipe_values", _DOUBLES),
        ("radiative_links", c_int64), ("radiative_nodes", _INTEGERS), ("radiative_m2", _DOUBLES),
        ("specific_heats", c_int64), ("specific_heat_start", _INTEGERS), ("specific_heat_rows", _DOUBLES),
        ("capacity_tables", c_int64), ("capacity_nodes", _INTEGERS), ("capacity_mass_kg", _DOUBLES),
        ("heaters", c_int64), ("heater_power_w", _DOUBLES), ("heater_flags", _INTEGERS),
        ("heater_backup_k", _DOUBLES),
        ("heater_target_start", _INTEGERS), ("heater_targets", _INTEGERS), ("heater_shares", _DOUBLES),
        ("heater_sensed_start", _INTEGERS), ("heater_sensed", _INTEGERS), ("heater_weights", _DOUBLES),
    ]


class _Filled:
    """The structure of a network, with the arrays it points to."""

    def __init__(self):
        self.structure = _Network()
        self._kept = []

    def set(self, **values) -> None:
        kinds = dict(_Network._fields_)
        for name, value in values.items():
            if kinds[name] is c_int64:
                setattr(self.structure, name, value)
                continue
            array = np.ascontiguousarray(value, dtype=float if kinds[name] is _DOUBLES else np.int64).reshape(-1)
            self._kept.append(array)
            setattr(self.structure, name, array.ctypes.data_as(kinds[name]))


def _starts(lists) -> np.ndarray:
    return np.concatenate([[0], np.cumsum([len(items) for items in lists], dtype=np.int64)])


def _joined(lists) -> np.ndarray:
    return np.concatenate([np.asarray(items, dtype=float).reshape(-1) for items in lists]) if lists else np.zeros(0)


def _pairs(items) -> np.ndarray:
    return np.array([(x.i, x.j) for x in items], dtype=np.int64)


def _described(network, emission: np.ndarray, fixed_heaters: dict | None) -> _Filled:
    filled = _Filled()
    filled.set(nodes=len(network.names), dense=int(not network.sparse), capacitance_j_k=network.capacitance_j_k,
               dissipation_w=network.dissipation_w, emission_w_k4=emission,
               conductors=len(network.conductors), conductor_nodes=_pairs(network.conductors),
               conductor_w_k=[c.value for c in network.conductors],
               pipes=len(network.heat_pipes), pipe_nodes=_pairs(network.heat_pipes),
               pipe_values=[(p.on_w_k, p.off_w_k, p.low_k, p.high_k) for p in network.heat_pipes],
               radiative_links=len(network.links), radiative_nodes=_pairs(network.links),
               radiative_m2=[x.value for x in network.links])
    tables = [(index, config, network.table_weights.get(index, 1.0) if network.sparse else 1.0)
              for index, (config, _materials) in network.conductance_tables.items()]
    rows = [config.conductivity_table for _index, config, _weight in tables]
    filled.set(conductor_tables=len(tables), conductor_table_of=[index for index, _config, _weight in tables],
               conductor_table_factor=[config.section_m2 / config.length_m * w for _index, config, w in tables],
               conductor_table_start=_starts(rows), conductor_table_rows=_joined(rows))
    groups = network._table_groups()
    heats = [rows for _nodes, _masses, rows in groups]
    filled.set(specific_heats=len(heats), specific_heat_start=_starts(heats), specific_heat_rows=_joined(heats),
               capacity_tables=sum(len(nodes) for nodes, _masses, _rows in groups),
               capacity_nodes=[(node, k) for k, (nodes, _masses, _rows) in enumerate(groups) for node in nodes],
               capacity_mass_kg=_joined([masses for _nodes, masses, _rows in groups]))
    _describe_heaters(filled, network.heaters, fixed_heaters or {})
    return filled


def _describe_heaters(filled: _Filled, heaters: list, fixed: dict) -> None:
    targets = [h.targets or (h.node,) for h in heaters]
    sensed = [h.sensed or (h.node,) for h in heaters]
    flags = [(h.name in fixed) + 2 * (h.backup_k is not None) + 4 * (h.failure == "stuck_closed")
             + 8 * (h.failure == "stuck_open") for h in heaters]
    filled.set(heaters=len(heaters), heater_power_w=[fixed.get(h.name, h.power_w) for h in heaters],
               heater_flags=flags, heater_backup_k=[h.backup_k or (0.0, 0.0) for h in heaters],
               heater_target_start=_starts(targets), heater_targets=_joined(targets),
               heater_shares=_joined([h.shares if h.targets else (1.0,) for h in heaters]),
               heater_sensed_start=_starts(sensed), heater_sensed=_joined(sensed),
               heater_weights=_joined([h.sensed_weights if h.sensed else (1.0,) for h in heaters]))


def _set_points(network, loads, times: np.ndarray) -> np.ndarray:
    """``(on, off)`` [K] of each heater at each time (n, h, 2), from the
    plan's mode there."""
    found = np.empty((len(times), len(network.heaters), 2))
    found[:] = [heater.set_points() for heater in network.heaters] if network.heaters else 0.0
    if loads.mode is None or not len(loads.mode) or not any(h.mode_k for h in network.heaters):
        return found
    mode = np.array([loads.mode_at(t) for t in times])
    for value in np.unique(mode[~np.isnan(mode)]):
        found[mode == value] = [heater.set_points(float(value)) for heater in network.heaters]
    return found


def integrate(network, loads, times: np.ndarray, start_k: np.ndarray, heaters_on, fixed_heaters: dict | None,
              before: tuple | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(temperatures, heaters on, heat pipes on)`` at ``times``. Raises
    :class:`NotSolved`."""
    n, m, h, p = len(times), len(network.names), len(network.heaters), len(network.heat_pipes)
    filled = _described(network, loads.emission_w_k4, fixed_heaters)
    time_s, absorbed, set_points, start = (np.ascontiguousarray(a, dtype=float) for a in (
        times, loads.at(times), _set_points(network, loads, times), start_k))
    on = None if heaters_on is None else np.ascontiguousarray(heaters_on, dtype=np.uint8)
    earlier = None if before is None else np.ascontiguousarray(before[0], dtype=float)
    temperature = np.empty((n, m))
    heater_on, pipe_on = np.zeros((n, h), dtype=np.uint8), np.zeros((n, p), dtype=np.uint8)
    step = c_int64()

    def at(array, kind):
        return None if array is None else array.ctypes.data_as(kind)

    function = native.core().sms_thermal_integrate
    function.restype = c_int
    function.argtypes = [POINTER(_Network), c_int64, _DOUBLES, _DOUBLES, _DOUBLES, _DOUBLES, _BYTES, _DOUBLES,
                         c_double, _DOUBLES, _BYTES, _BYTES, _INTEGERS]
    outcome = function(filled.structure, n, at(time_s, _DOUBLES), at(absorbed, _DOUBLES), at(set_points, _DOUBLES),
                       at(start, _DOUBLES), at(on, _BYTES), at(earlier, _DOUBLES), 0.0 if before is None else before[1],
                       at(temperature, _DOUBLES), at(heater_on, _BYTES), at(pipe_on, _BYTES), step)
    if outcome in _WHY:
        raise NotSolved(step.value, _WHY[outcome])
    if outcome != 0:
        raise ValueError("the C++ thermal solver refused its arguments")
    return temperature, heater_on.astype(bool), pipe_on.astype(bool)
