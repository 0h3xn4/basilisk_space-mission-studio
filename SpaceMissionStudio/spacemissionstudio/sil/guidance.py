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
"""The attitude error of each step of a SIL run, kept so the run can be
judged against requirements (FSW review slice SW-11). It is the guidance
message (``AttGuidMsg``: ``sigma_BR`` and ``omega_BR_B``) computed from
the spacecraft's state as flown: the program's guidance input when the
guidance runs outside the program, else the built-in guidance module's
reference answer. Either way it comes from the simulation, not from the
program under test.

:class:`GuidanceTap` wraps the run's recorder: it passes every call on
and copies the two fields at each step. A run with no guidance message
keeps no series.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from ..fsw_export.model import leaves

_FIELDS = ("sigma_BR", "omega_BR_B")


def _guidance_port(inputs: Sequence, layouts: dict) -> tuple[int, dict] | None:
    """The index of the first input port with both guidance fields, and
    each field's ``(offset, dtype)``; None when no port has them."""
    for k, port in enumerate(inputs):
        found = {name: (offset, np.dtype(kind)) for offset, count, kind, name in
                 leaves(layouts.get(port.message_type, {})) if name in _FIELDS and count == 3}
        if len(found) == len(_FIELDS):
            return k, found
    return None


class GuidanceTap:
    """The run's recorder (``inner``), plus a copy of the guidance message
    of each step. ``inputs`` are the run's input ports, ``compared`` its
    output and telemetry ports (the reference payloads, in that order),
    ``layouts`` their message layouts by message type."""

    def __init__(self, inner, inputs: Sequence, compared: Sequence, layouts: dict):
        self.inner = inner
        self.folder = getattr(inner, "folder", None)
        found = _guidance_port(inputs, layouts)
        self._source = ("inputs", *found) if found is not None else None
        if self._source is None:
            found = _guidance_port(compared, layouts)
            self._source = ("reference", *found) if found is not None else None
        self._exchange = None
        self.times_ns: list[int] = []
        self.values: list[np.ndarray] = []  # each step's [sigma_BR, omega_BR_B], 6 numbers

    def join(self, exchange) -> None:
        """Before the first step of a run whose bridge is in C++: it keeps the numbers then."""
        self.inner.join(exchange)
        if self._source is not None:
            where, index, fields = self._source
            places = [(offset + k * kind.itemsize, kind) for offset, kind in (fields[name] for name in _FIELDS) for k in range(3)]
            exchange.setKept(where == "inputs", index, [offset for offset, _ in places],
                             " ".join(kind.str[1:] for _, kind in places))
            self._exchange = exchange

    def reset(self, time_ns: int, payloads) -> None:
        self.inner.reset(time_ns, payloads)

    def step(self, time_ns: int, inputs, reply, reference) -> None:
        self.inner.step(time_ns, inputs, reply, reference)
        if self._source is None:
            return
        where, index, fields = self._source
        payload = (inputs if where == "inputs" else reference)[index]
        if payload is None:
            return
        self.times_ns.append(int(time_ns))
        self.values.append(np.concatenate([np.frombuffer(payload, dtype=kind, count=3, offset=offset)
                                           for offset, kind in (fields[name] for name in _FIELDS)]))

    def close(self, report) -> None:
        self.inner.close(report)

    def keep(self, report) -> None:
        """Puts the guidance series into ``report.guidance`` (in memory
        only), when the run had a guidance message. Not into the run's
        result: a SIL run's series stay those of a normal run."""
        if self._exchange is not None:
            self.times_ns = [int(ns) for ns in self._exchange.series(self._exchange.KeptTimes, 0)]
            self.values = list(np.reshape(self._exchange.series(self._exchange.Kept, 0), (-1, 6)))
        if not self.values:
            return
        data = np.vstack(self.values).astype(float)
        report.guidance = {"time_s": np.asarray(self.times_ns, dtype=np.int64) * 1e-9, "sigma_BR": data[:, :3],
                           "omega_BR_B": data[:, 3:], "source": self._source[0]}
