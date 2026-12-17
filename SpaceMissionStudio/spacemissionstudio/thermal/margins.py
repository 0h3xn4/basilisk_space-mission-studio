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
"""The worst case per node over every solved case, with the margins a
design review applies (thermal review R5, TH-05; ECSS-E-ST-31C):

- the coldest temperature over all cases and the case that gives it, and
  the hottest and its case (decision TW-02: over all cases, not only the
  cases called cold and hot, so no case is left out);
- the predicted range: that range widened by the uncertainty margin
  ``thermal.margins.uncertainty_k`` on both sides;
- the margins of the predicted range to the operating limits and the
  status against the survival, then the operating limits
  (:func:`thermal.results.limit_status`);
- the acceptance range (the operating range widened by ``acceptance_k``)
  and the qualification range (that widened by ``qualification_k``),
  the test temperatures, when the section sets them.

With no margins the predicted range is the computed one, so the status
is the one each case's summary gives (version 1's verdicts).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..engine.findings import Finding
from .results import limit_status


@dataclass
class WorstCase:
    """One node's worst case (module docstring)."""

    name: str
    min_c: float  # [degC] the coldest temperature over every case
    cold_case: str
    max_c: float  # [degC] the hottest temperature over every case
    hot_case: str
    operating_c: tuple | None  # [degC]
    survival_c: tuple | None  # [degC]
    uncertainty_k: float = 0.0  # [K]
    acceptance_k: float | None = None  # [K]
    qualification_k: float | None = None  # [K]

    @property
    def predicted_c(self) -> tuple[float, float]:
        """``(lowest, highest)`` [degC]: the computed range widened by the
        uncertainty margin."""
        return self.min_c - self.uncertainty_k, self.max_c + self.uncertainty_k

    @property
    def cold_margin_k(self) -> float | None:
        """Predicted lowest less the operating minimum [K] (negative: below)."""
        return None if self.operating_c is None else self.predicted_c[0] - self.operating_c[0]

    @property
    def hot_margin_k(self) -> float | None:
        """Operating maximum less the predicted highest [K] (negative: above)."""
        return None if self.operating_c is None else self.operating_c[1] - self.predicted_c[1]

    @property
    def acceptance_c(self) -> tuple[float, float] | None:
        """The acceptance range [degC]: the operating range widened by
        ``acceptance_k`` (None without either)."""
        if self.operating_c is None or self.acceptance_k is None:
            return None
        return self.operating_c[0] - self.acceptance_k, self.operating_c[1] + self.acceptance_k

    @property
    def qualification_c(self) -> tuple[float, float] | None:
        """The qualification range [degC]: the acceptance range widened by
        ``qualification_k`` (None without either)."""
        acceptance = self.acceptance_c
        if acceptance is None or self.qualification_k is None:
            return None
        return acceptance[0] - self.qualification_k, acceptance[1] + self.qualification_k

    @property
    def status(self) -> str:
        """The predicted range against the limits (``limit_status``)."""
        return limit_status(self)

    @property
    def computed_status(self) -> str:
        """The computed range against the limits, without the margin."""
        return limit_status(WorstCase(self.name, self.min_c, self.cold_case, self.max_c, self.hot_case,
                                      self.operating_c, self.survival_c))


def worst_cases(cases, margins=None) -> list[WorstCase]:
    """A :class:`WorstCase` per node of ``cases`` (``thermal.results.
    CaseResult``, the first case's node order), with ``margins``
    (a ``ThermalMarginsConfig`` or None)."""
    if not cases:
        return []
    uncertainty = 0.0 if margins is None else float(margins.uncertainty_k)
    acceptance = None if margins is None else margins.acceptance_k
    qualification = None if margins is None else margins.qualification_k
    found = []
    for index, first in enumerate(cases[0].summary):
        rows = [(case.name, case.summary[index]) for case in cases]
        cold_case, cold = min(rows, key=lambda row: row[1].min_c)
        hot_case, hot = max(rows, key=lambda row: row[1].max_c)
        found.append(WorstCase(first.name, cold.min_c, cold_case, hot.max_c, hot_case, first.operating_c,
                               first.survival_c, uncertainty, acceptance, qualification))
    return found


def rows(found: list[WorstCase]) -> list[dict]:
    """The worst-case table for the record and the CSV, one row per node."""
    out = []
    for item in found:
        low, high = item.predicted_c
        acceptance, qualification = item.acceptance_c, item.qualification_c
        out.append({"node": item.name, "min_c": item.min_c, "cold_case": item.cold_case, "max_c": item.max_c,
                    "hot_case": item.hot_case, "uncertainty_k": item.uncertainty_k,
                    "predicted_low_c": low, "predicted_high_c": high,
                    "operating_low_c": None if item.operating_c is None else item.operating_c[0],
                    "operating_high_c": None if item.operating_c is None else item.operating_c[1],
                    "cold_margin_k": item.cold_margin_k, "hot_margin_k": item.hot_margin_k,
                    "acceptance_low_c": None if acceptance is None else acceptance[0],
                    "acceptance_high_c": None if acceptance is None else acceptance[1],
                    "qualification_low_c": None if qualification is None else qualification[0],
                    "qualification_high_c": None if qualification is None else qualification[1],
                    "status": item.status})
    return out


def findings(found: list[WorstCase], spacecraft: str) -> list[Finding]:
    """A finding per node whose computed range keeps its limits but whose
    predicted range (the uncertainty margin added) does not: the cases'
    own findings already name every computed violation."""
    out = []
    for item in found:
        if not item.uncertainty_k or item.computed_status not in ("within", "none") or item.status == "within":
            continue
        if item.status == "none":
            continue
        low, high = item.predicted_c
        side = "lowest" if item.status.startswith("below") else "highest"
        value = low if side == "lowest" else high
        kind = item.status.split()[1]
        limits = item.survival_c if kind == "survival" else item.operating_c
        limit = limits[0] if side == "lowest" else limits[1]
        case = item.cold_case if side == "lowest" else item.hot_case
        out.append(Finding(f"{spacecraft}: thermal worst case: {item.name} is within its limits as computed, but "
                           f"with the {item.uncertainty_k:g} K uncertainty margin its {side} predicted temperature "
                           f"({value:.1f} degC, {case} case) is {item.status} [{limits[0]:g}, {limits[1]:g}] degC",
                           "thermal.margin", actual=f"{value:.1f} degC", limit=f"{limit:g} degC"))
    return out
