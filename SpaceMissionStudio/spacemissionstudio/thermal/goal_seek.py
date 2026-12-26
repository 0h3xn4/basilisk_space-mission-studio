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
"""Goal seek (thermal review R12, decisions GS-01 to GS-06): the value of
one parameter of the thermal model (any path a case's overrides take, a
named parameter's ``parameters[<name>].value`` included) at which a
node's highest, lowest or mean temperature in a case reaches a target,
for example the radiator emissivity or area scale that holds the battery
at 30 °C in the hot case, or the strap conductance that keeps a unit
above its lowest operating temperature in the cold case.

The case is solved on the prepared fluxes (``thermal.sweeps``), nothing
is rerun in Basilisk. The search brackets the target between ``low`` and
``high`` (both solved first; refused, with both temperatures, when the
target is not between them) and closes in by regula falsi with the
Illinois step (Dowell and Jarratt, BIT 11, 1971), which keeps the bracket
and converges superlinearly on the smooth, monotonic responses a
thermal parameter gives. It stops when the temperature is within
``tolerance_k`` of the target or after ``max_solves`` solves."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from . import sweeps

#: The node temperature a goal seek holds at its target.
QUANTITIES = ("max", "min", "mean")
DEFAULT_TOLERANCE_K = 0.1  # [K]
DEFAULT_MAX_SOLVES = 16


@dataclass
class GoalSeek:
    """A goal seek's answer: the value found (the best one when it did not
    converge) and every solve, ``(value, temperature [degC])``."""

    path: str
    node: str
    quantity: str
    target_c: float
    value: float
    achieved_c: float
    converged: bool
    solves: list = field(default_factory=list)

    @property
    def error_k(self) -> float:
        """The temperature found less the target [K]."""
        return self.achieved_c - self.target_c


def _quantity(summary, node: str, quantity: str) -> float:
    row = next(n for n in summary if n.name == node)
    return float(getattr(row, f"{quantity}_c"))


def seek(prepared, case, path: str, node: str, quantity: str, target_c: float, low: float, high: float,
         tolerance_k: float = DEFAULT_TOLERANCE_K, max_solves: int = DEFAULT_MAX_SOLVES,
         progress: Callable[[str], None] | None = None) -> GoalSeek:
    """The value of ``path`` between ``low`` and ``high`` at which
    ``node``'s ``quantity`` (:data:`QUANTITIES`) in ``case`` is
    ``target_c`` (module docstring). Raises ``sweeps.SweepError`` for a
    path, node or bracket that cannot be used."""
    if quantity not in QUANTITIES:
        raise sweeps.SweepError(f"quantity must be one of {list(QUANTITIES)}")
    if not low < high:
        raise sweeps.SweepError(f"low ({low:g}) must be below high ({high:g})")
    if not tolerance_k > 0.0 or max_solves < 3:
        raise sweeps.SweepError("give a tolerance above 0 K and at least 3 solves")
    resolved = sweeps._resolved(prepared, case)
    sweeps.current_value(resolved, path, prepared.spacecraft)  # refuse a bad path before solving
    nodes = [n.name for n in resolved.nodes]
    if node not in nodes:
        raise sweeps.SweepError(f"{node!r} is not a node ({', '.join(nodes)})")
    solves = []

    def solve(value: float) -> float:
        if progress is not None:
            progress(f"{path} = {value:.6g} (solve {len(solves) + 1} of at most {max_solves})")
        found = _quantity(sweeps._solve(prepared, case, {path: float(value)}).summary, node, quantity)
        solves.append((float(value), found))
        return found - target_c

    def answer(value: float, error: float, converged: bool) -> GoalSeek:
        return GoalSeek(path, node, quantity, float(target_c), float(value), float(error + target_c), converged,
                        solves)

    a, fa = float(low), solve(low)
    if abs(fa) <= tolerance_k:
        return answer(a, fa, True)
    b, fb = float(high), solve(high)
    if abs(fb) <= tolerance_k:
        return answer(b, fb, True)
    if (fa > 0.0) == (fb > 0.0):
        raise sweeps.SweepError(
            f"{node} {quantity} is {fa + target_c:.2f} degC at {low:g} and {fb + target_c:.2f} degC at {high:g}: "
            f"{target_c:g} degC is not between them, so no value from {low:g} to {high:g} reaches it")
    best = (a, fa) if abs(fa) < abs(fb) else (b, fb)
    while len(solves) < max_solves:
        c = b - fb * (b - a) / (fb - fa)
        fc = solve(c)
        if abs(fc) < abs(best[1]):
            best = (c, fc)
        if abs(fc) <= tolerance_k:
            return answer(c, fc, True)
        if (fc > 0.0) != (fb > 0.0):
            a, fa = b, fb
        else:  # the same end kept again: its value halved (Illinois), so the bracket keeps closing from both sides
            fa /= 2.0
        b, fb = c, fc
    return answer(best[0], best[1], False)
