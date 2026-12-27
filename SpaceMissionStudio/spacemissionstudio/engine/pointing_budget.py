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
"""The pointing error budget of a spacecraft: per requirement, the
contributors that enter its error index, their sum, the value at the
requirement's probability and the margin against its limit
(``docs/developer/pointing-error-budget-design.md``, sections 2 and 3.2;
decisions PE-1 to PE-20 of ``docs/DECISIONS.md``).

Clean room: the concepts are the public ones of the ECSS control
performance standard (error indices, windows, statistical
interpretations, classes of contributors, a summation per index), in
this project's own words and arithmetic. No other tool's rules or numbers.

**Units.** The ``budgets.pointing`` section holds angles in arcsec. This
module computes in radians and seconds. There is one boundary:
:func:`inputs` turns the section's arcsec into radians
(:func:`arcsec_to_rad`), and the rows for display and export turn the
results back (:func:`rad_to_arcsec`). Nothing else converts.

**The selection table** (:data:`SELECTION`, step 1 of the design's 3.2):
which share of a contributor, by its time behaviour, enters each index.
The share multiplies the contributor's mean and its standard deviation.

=============  ========  =====  ========  =====  ===============
behaviour      absolute  mean   relative  drift  reproducibility
=============  ========  =====  ========  =====  ===============
bias           1         1      0         0      0
random         1         0      1         0      0
periodic       1         s_m    s_r       2 s_m  2 s_m
drift          1         1      0         1      1
transient      1         1      1         0      0
=============  ========  =====  ========  =====  ===============

A periodic contributor enters by the share of it that the window sees
(PE-7), for a sinusoid of period ``T`` and a window ``t``, ``r = t / T``:

* ``s_m`` (:func:`mean_share`), the window mean: ``1`` while
  ``pi r <= 1``, else ``1 / (pi r)``. The exact largest window mean is
  ``|sin(pi r)| / (pi r)``; its bound is used, so a term does not vanish
  at whole periods when the period is not exactly known (PE-11);
* ``s_r`` (:func:`relative_share`), the largest distance from the window
  mean, exact: ``1 + |sin(pi r)| / (pi r)`` from one period on, and the
  largest over every phase below it (for half a period
  ``sqrt(1 + 4 / pi^2)``);
* drift and reproducibility, the change of the window mean between two
  windows: at most twice the window mean, ``2 s_m``, whatever their
  distance (PE-12).

**The sum** (PE-4): per index and axis, the means add linearly; within a
correlated group the standard deviations add linearly; the groups and
the independent contributors add root-sum-square. A spread is a
standard deviation for a Gaussian, ``half-width / sqrt(3)`` for a
uniform and ``amplitude / sqrt(2)`` for a sinusoid (PE-13).

**The value at the probability** ``P`` of a requirement about one axis:
``|mean| + k std`` with ``k`` the two-sided standard-normal factor,
``P(|X| <= k) = P``. About the line of sight (a half-cone, PE-6 and
PE-10): from the two axes across it, ``sqrt(mean_a^2 + mean_b^2) +
max(std_a, std_b) sqrt(-2 ln(1 - P))``: the radius that holds ``P`` of
a circular Gaussian with the larger deviation, plus the length of the
mean (exact for equal deviations and no mean, above the true value
otherwise). The margin is the limit minus the value.

**"TBD"** (PE-8): a placeholder, a missing window or period that a
contributor needs, or a probability not known makes every value that
needs it None ("TBD"), never zero. The statistical interpretation is
recorded and shown; the sum is the same for each (PE-14).

**Traces** (slice TR-R1b-03): :func:`pointing_budget` gives each known
figure its trace (``engine.trace``, :attr:`PointingBudget.traces`): each
contributor's share, and each term's mean and standard deviation, each
axis's sums, and each requirement's factor, mean, deviation, value,
margin and status. The traces are in arcsec, as the rows: the figures
the page shows.

**Measured from a run** (scope C, decisions PE-27 to PE-36): the
performance indices of a requirement measured from the attitude error
series that a run recorded, next to the budget's value.
:func:`error_series` reads the series (an angle [deg], turned into
radians: the boundary of the run's side); :func:`measure` gives the index
at the requirement's probability. The absolute error (APE) is the
smallest recorded error that at least ``P`` of the samples do not exceed.
The mean error (MPE) is the same over the means of the consecutive
windows of the observation period; the relative error (RPE) over each
sample's distance from the mean of its window (the stability time, else
the observation period). Only full windows count (:func:`windows`).

Pure Python and NumPy: no Basilisk, no Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from statistics import NormalDist

import numpy as np

from .trace import Quantity, Trace, helper

#: [rad] one arcsecond: pi / (180 * 3600).
ARCSEC_RAD = math.pi / 648000.0

WINDOW = "window"  # a share given by the periodic window rule

#: The share of a contributor in each index, by its behaviour (the module docstring's table).
SELECTION = {
    "bias": {"absolute": 1.0, "mean": 1.0, "relative": 0.0, "drift": 0.0, "reproducibility": 0.0},
    "random": {"absolute": 1.0, "mean": 0.0, "relative": 1.0, "drift": 0.0, "reproducibility": 0.0},
    "periodic": {"absolute": 1.0, "mean": WINDOW, "relative": WINDOW, "drift": WINDOW, "reproducibility": WINDOW},
    "drift": {"absolute": 1.0, "mean": 1.0, "relative": 0.0, "drift": 1.0, "reproducibility": 1.0},
    "transient": {"absolute": 1.0, "mean": 1.0, "relative": 1.0, "drift": 0.0, "reproducibility": 0.0},
}

#: The selection table as text, shown next to each contributor (design note, section 6).
RULES = {
    "bias": "constant: enters absolute and mean; no relative, drift or reproducibility",
    "random": "noise: enters absolute and relative; its window mean goes to zero",
    "periodic": "periodic: absolute in full; mean, relative, drift and reproducibility by the share its window sees",
    "drift": "slow change: enters absolute, mean, drift and reproducibility; not relative",
    "transient": "short event: enters absolute, mean and relative; not drift or reproducibility",
}

#: The standard deviation of a spread of 1, by the distribution (PE-13).
STD_OF_SPREAD = {"gaussian": 1.0, "uniform": 1.0 / math.sqrt(3.0), "sinusoidal": 1.0 / math.sqrt(2.0)}

#: The statuses of a requirement.
MET, NOT_MET, TBD, NO_CONTRIBUTOR = "met", "not met", "TBD", "no contributor"

_PHASES = 720  # [-] phases a relative share below one period is searched over, before its refinement


# -- the boundary: arcsec in, radians inside -----------------------------------------------------------------------

def arcsec_to_rad(value: float | None) -> float | None:
    """[rad] ``value`` [arcsec]; None stays None ("TBD")."""
    return None if value is None else value * ARCSEC_RAD


def rad_to_arcsec(value: float | None) -> float | None:
    """[arcsec] ``value`` [rad]; None stays None ("TBD")."""
    return None if value is None else value / ARCSEC_RAD


# -- the rules (pure) ----------------------------------------------------------------------------------------------

def probability_factor(probability: float) -> float:
    """``k`` with ``P(|X| <= k) = probability`` for a standard normal X: the
    two-sided factor of a value about one axis."""
    if not 0.0 < probability < 1.0:
        raise ValueError("the probability must be in (0, 1)")
    return NormalDist().inv_cdf(0.5 + probability / 2.0)


def cone_factor(probability: float) -> float:
    """``sqrt(-2 ln(1 - P))``: the radius, in standard deviations, that
    holds ``probability`` of a circular two-axis Gaussian (PE-10)."""
    if not 0.0 < probability < 1.0:
        raise ValueError("the probability must be in (0, 1)")
    return math.sqrt(-2.0 * math.log1p(-probability))


def mean_share(ratio: float) -> float:
    """The share of a sinusoid's amplitude in the mean of a window of
    ``ratio`` periods: the bound ``min(1, 1 / (pi ratio))`` of the exact
    ``|sin(pi ratio)| / (pi ratio)`` (PE-11)."""
    if ratio <= 0.0:
        raise ValueError("the window must be longer than zero")
    return 1.0 if math.pi * ratio <= 1.0 else 1.0 / (math.pi * ratio)


def _distance(start: float, width: float) -> float:
    """The largest value of a unit sinusoid over the window that starts at
    phase ``start`` and is ``width`` [rad] long, minus the window's mean."""
    mean = (math.cos(start) - math.cos(start + width)) / width
    holds_crest = (math.pi / 2.0 - start) % (2.0 * math.pi) <= width
    crest = 1.0 if holds_crest else max(math.sin(start), math.sin(start + width))
    return crest - mean


@lru_cache(maxsize=4096)
def relative_share(ratio: float) -> float:
    """The largest distance, in amplitudes, between a sinusoid and its mean
    over a window of ``ratio`` periods, over every phase and instant: exact,
    ``1 + |sin(pi ratio)| / (pi ratio)`` from one period on; below it the
    largest over :data:`_PHASES` phases, then refined around it by a
    golden-section search (to about 1e-12)."""
    if ratio <= 0.0:
        raise ValueError("the window must be longer than zero")
    if ratio >= 1.0:
        return 1.0 + abs(math.sin(math.pi * ratio)) / (math.pi * ratio)
    width = 2.0 * math.pi * ratio
    start = np.linspace(0.0, 2.0 * math.pi, _PHASES, endpoint=False)
    mean = (np.cos(start) - np.cos(start + width)) / width
    holds_crest = np.mod(math.pi / 2.0 - start, 2.0 * math.pi) <= width
    crest = np.where(holds_crest, 1.0, np.maximum(np.sin(start), np.sin(start + width)))
    distances = crest - mean  # the trough side is the same at the opposite phase
    best = int(np.argmax(distances))
    step = 2.0 * math.pi / _PHASES
    low, high = start[best] - step, start[best] + step
    golden = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(30):
        left, right = high - golden * (high - low), low + golden * (high - low)
        if _distance(left, width) < _distance(right, width):
            low = left
        else:
            high = right
    return max(float(distances[best]), _distance((low + high) / 2.0, width))


def periodic_share(index: str, period_s: float, window_s: float) -> float:
    """The share of a periodic contributor in ``index`` for a window of
    ``window_s`` [s] (the module docstring's rule)."""
    if index == "absolute":
        return 1.0
    ratio = window_s / period_s
    if index == "mean":
        return mean_share(ratio)
    if index == "relative":
        return relative_share(ratio)
    return 2.0 * mean_share(ratio)  # drift and reproducibility


# -- the inputs, in radians ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Contributor:
    """A contributor in the engine's units: per axis its mean and its
    spread [rad] (an axis left out does not have one; None: "TBD")."""

    name: str
    kind: str  # "performance", "knowledge" or "both"
    behaviour: str
    distribution: str
    mean_rad: dict  # {axis: float | None}
    spread_rad: dict  # {axis: float | None}
    period_s: float | None = None  # [s] None: not known
    group: str = ""

    def enters(self, kind: str) -> bool:
        return self.kind in (kind, "both")


@dataclass(frozen=True)
class Requirement:
    """A requirement in the engine's units (None: "TBD")."""

    name: str
    index: str
    kind: str
    axis: str
    limit_rad: float | None
    probability: float | None
    interpretation: str = "temporal"
    window_s: float | None = None
    stability_s: float | None = None
    modes: tuple = ()

    def window_for(self, index: str) -> float | None:
        """[s] the window of ``index``: the stability time for relative
        when it is given, else the observation period."""
        if index == "relative" and self.stability_s is not None:
            return self.stability_s
        return self.window_s


def _known(value) -> float | None:
    return None if value is None else value.known


def inputs(pointing) -> tuple[str, list[Requirement], list[Contributor]]:
    """``(line_of_sight, requirements, contributors)`` of a
    ``schema.budgets.PointingConfig``, the angles turned from arcsec to
    radians: the one conversion of the inputs."""
    requirements = [Requirement(r.name, r.index, r.kind, r.axis, arcsec_to_rad(r.limit_arcsec.known),
                                r.probability.known, r.interpretation, _known(r.window_s), _known(r.stability_s),
                                tuple(r.modes)) for r in pointing.requirements]
    contributors = [Contributor(c.name, c.kind, c.behaviour, c.distribution,
                                {axis: arcsec_to_rad(v.known) for axis, v in c.mean_arcsec.items()},
                                {axis: arcsec_to_rad(v.known) for axis, v in c.spread_arcsec.items()},
                                _known(c.period_s), c.group) for c in pointing.contributors]
    return pointing.line_of_sight, requirements, contributors


# -- the results ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Term:
    """One contributor about one axis in one requirement's index: its share
    and what enters (the share times its mean and its standard deviation)
    [rad]. None: "TBD"."""

    contributor: str
    axis: str
    behaviour: str
    group: str
    share: float | None
    mean_rad: float | None
    std_rad: float | None
    rule: str


@dataclass(frozen=True)
class AxisSum:
    """The sum about one axis: the mean and the standard deviation [rad]
    (None: "TBD") and whether any contributor entered."""

    axis: str
    mean_rad: float | None
    std_rad: float | None
    entered: bool


@dataclass(frozen=True)
class RequirementResult:
    """One requirement's budget. For the line of sight, ``mean_rad`` is the
    length of the mean across it and ``std_rad`` the larger deviation of
    its two axes; ``factor`` is the factor of the probability that gives
    the value (two-sided normal, or the cone's)."""

    requirement: str
    index: str
    kind: str
    axis: str
    interpretation: str
    modes: tuple
    probability: float | None
    factor: float | None
    mean_rad: float | None
    std_rad: float | None
    value_rad: float | None
    limit_rad: float | None
    margin_rad: float | None
    status: str
    sums: tuple  # tuple[AxisSum]
    terms: tuple  # tuple[Term]
    notes: tuple  # tuple[str]: why a value is "TBD"


def _share(contributor: Contributor, requirement: Requirement, notes: list) -> float | None:
    share = SELECTION[contributor.behaviour][requirement.index]
    if share != WINDOW:
        return share
    if requirement.index == "absolute":
        return 1.0
    window = requirement.window_for(requirement.index)
    if contributor.period_s is None:
        notes.append(f"the period of {contributor.name} is TBD, so its share of the {requirement.index} index is TBD")
        return None
    if window is None:
        what = "stability time or observation period" if requirement.index == "relative" else "observation period"
        notes.append(f"the {what} of {requirement.name} is TBD, so the share of the periodic {contributor.name} "
                     "is TBD")
        return None
    return periodic_share(requirement.index, contributor.period_s, window)


def _term(contributor: Contributor, axis: str, share: float | None, notes: list) -> Term | None:
    """The term of ``contributor`` about ``axis``, or None when it does not
    act on that axis or does not enter the index (share 0)."""
    if axis not in contributor.mean_rad and axis not in contributor.spread_rad:
        return None
    if share == 0.0:
        return None
    mean = contributor.mean_rad.get(axis, 0.0)
    spread = contributor.spread_rad.get(axis, 0.0)
    if mean is None or spread is None:
        notes.append(f"{contributor.name}: a value about {axis} is TBD")
    std = None if spread is None else spread * STD_OF_SPREAD[contributor.distribution]
    return Term(contributor.name, axis, contributor.behaviour, contributor.group, share,
                None if share is None or mean is None else share * mean,
                None if share is None or std is None else share * std, RULES[contributor.behaviour])


def sum_terms(axis: str, terms: list) -> AxisSum:
    """The means linearly; within a correlated group the deviations
    linearly; the groups and the independent terms root-sum-square (PE-4)."""
    if any(term.mean_rad is None for term in terms):
        mean = None
    else:
        mean = math.fsum(term.mean_rad for term in terms)
    if any(term.std_rad is None for term in terms):
        std = None
    else:
        groups: dict = {}
        independent = []
        for term in terms:
            if term.group:
                groups[term.group] = groups.get(term.group, 0.0) + term.std_rad
            else:
                independent.append(term.std_rad)
        std = math.sqrt(math.fsum(value * value for value in independent + list(groups.values())))
    return AxisSum(axis, mean, std, bool(terms))


def _cross_axes(line_of_sight: str) -> tuple:
    return tuple(axis for axis in ("x", "y", "z") if axis != line_of_sight)


def evaluate(requirement: Requirement, contributors: list, line_of_sight: str = "") -> RequirementResult:
    """The budget of ``requirement`` (the module docstring's rules)."""
    notes: list = []
    cone = requirement.axis == "line_of_sight"
    if cone and line_of_sight not in ("x", "y", "z"):
        notes.append("the line of sight's body axis is not stated, so the half-cone value is TBD")
        axes: tuple = ()
    else:
        axes = _cross_axes(line_of_sight) if cone else (requirement.axis,)
    entering = [c for c in contributors if c.enters(requirement.kind)]
    terms: list = []
    sums = []
    shares: dict = {}
    for axis in axes:
        axis_terms = []
        for contributor in entering:
            if axis not in contributor.mean_rad and axis not in contributor.spread_rad:
                continue
            if contributor.name not in shares:
                shares[contributor.name] = _share(contributor, requirement, notes)
            term = _term(contributor, axis, shares[contributor.name], notes)
            if term is not None:
                axis_terms.append(term)
        terms += axis_terms
        sums.append(sum_terms(axis, axis_terms))
    probability = requirement.probability
    if probability is None:
        notes.append(f"the probability of {requirement.name} is TBD")
    factor = mean = std = value = None
    if axes:
        if cone:
            known = all(s.mean_rad is not None for s in sums)
            mean = math.hypot(*(s.mean_rad for s in sums)) if known else None
            std = max(s.std_rad for s in sums) if all(s.std_rad is not None for s in sums) else None
            factor = cone_factor(probability) if probability is not None else None
        else:
            mean = abs(sums[0].mean_rad) if sums[0].mean_rad is not None else None
            std = sums[0].std_rad
            factor = probability_factor(probability) if probability is not None else None
        if None not in (mean, std, factor):
            value = mean + factor * std
    limit = requirement.limit_rad
    if limit is None:
        notes.append(f"the limit of {requirement.name} is TBD")
    margin = None if value is None or limit is None else limit - value
    if axes and not terms:
        status = NO_CONTRIBUTOR
        notes.append(f"no contributor enters the {requirement.kind} {requirement.index} index of {requirement.name}")
    elif margin is None:
        status = TBD
    else:
        status = MET if margin >= 0.0 else NOT_MET
    return RequirementResult(requirement.name, requirement.index, requirement.kind, requirement.axis,
                             requirement.interpretation, requirement.modes, probability, factor, mean, std, value,
                             limit, margin, status, tuple(sums), tuple(terms), tuple(dict.fromkeys(notes)))


@dataclass
class PointingBudget:
    """A spacecraft's pointing error budget: one result per requirement, in
    the section's order. :meth:`rows` and :meth:`term_rows` give it in
    arcsec, for display and export (the boundary's other side)."""

    spacecraft: str
    line_of_sight: str = ""
    results: list = field(default_factory=list)  # list[RequirementResult]
    contributors: int = 0  # [-] contributors in the section
    #: How each known figure was computed (module docstring), by key: ``<requirement>/term/<contributor>/share``,
    #: ``<requirement>/term/<contributor>/<axis>/mean|std``, ``<requirement>/axis/<axis>/mean|std``,
    #: ``<requirement>/axis/<axis>/group/<group>`` and ``<requirement>/factor|mean|std|value|margin|status``;
    #: each trace's id is ``pointing/<spacecraft>/<key>``.
    traces: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def complete(self) -> bool:
        """Every requirement has a value and a margin."""
        return all(result.margin_rad is not None for result in self.results)

    def result(self, name: str) -> RequirementResult:
        return next(r for r in self.results if r.requirement == name)

    def rows(self) -> list[dict]:
        """One row per requirement, angles in arcsec (None: "TBD")."""
        return [{"requirement": r.requirement, "index": r.index, "kind": r.kind, "axis": r.axis,
                 "interpretation": r.interpretation, "probability": r.probability, "factor": r.factor,
                 "mean_arcsec": rad_to_arcsec(r.mean_rad), "std_arcsec": rad_to_arcsec(r.std_rad),
                 "value_arcsec": rad_to_arcsec(r.value_rad), "limit_arcsec": rad_to_arcsec(r.limit_rad),
                 "margin_arcsec": rad_to_arcsec(r.margin_rad), "status": r.status} for r in self.results]

    def term_rows(self) -> list[dict]:
        """One row per requirement, axis and contributor that enters it,
        angles in arcsec (None: "TBD")."""
        return [{"requirement": r.requirement, "contributor": t.contributor, "axis": t.axis,
                 "behaviour": t.behaviour, "group": t.group, "share": t.share,
                 "mean_arcsec": rad_to_arcsec(t.mean_rad), "std_arcsec": rad_to_arcsec(t.std_rad), "rule": t.rule}
                for r in self.results for t in r.terms]


def pointing_budget(sc) -> PointingBudget:
    """The :class:`PointingBudget` of spacecraft ``sc`` (empty without a
    ``budgets.pointing`` section)."""
    section = sc.budgets.pointing if sc.budgets is not None else None
    if section is None:
        return PointingBudget(sc.name)
    line_of_sight, requirements, contributors = inputs(section)
    budget = PointingBudget(sc.name, line_of_sight, [evaluate(r, contributors, line_of_sight) for r in requirements],
                            len(contributors))
    for requirement, result in zip(requirements, budget.results):
        budget.traces.update(_requirement_traces(f"pointing/{sc.name}/", requirement, result, contributors,
                                                 line_of_sight))
    return budget


# -- the traces (TR-R1b-03) ----------------------------------------------------------------------------------------

_REFERENCE = "ECSS control performance concepts, in this project's own arithmetic (PE-1 to PE-20)"
_SECTION = "budgets.pointing"


def _as(value):
    """[arcsec] of [rad], None stays None."""
    return rad_to_arcsec(value)


def _requirement_source(requirement: Requirement, name: str) -> str:
    return f"scenario: {_SECTION}.requirements[{requirement.name}].{name}"


def _contributor_source(contributor: Contributor, name: str) -> str:
    return f"scenario: {_SECTION}.contributors[{contributor.name}].{name}"


@helper
def _pointing_trace(prefix: str, key: str, quantity: str, symbol: str, value, unit: str, equation: str,
                    inputs: tuple, equation_id: str, intermediates: tuple = (), notes: tuple = ()) -> tuple:
    return key, Trace(quantity, symbol, value, unit, equation, _REFERENCE, inputs=inputs,
                      intermediates=intermediates, notes=notes, equation_id=equation_id, id=prefix + key)


def _share_trace(prefix: str, key: str, contributor: Contributor, requirement: Requirement, share: float) -> tuple:
    """The share of ``contributor`` in ``requirement``'s index: the
    selection table's, or the periodic window rule's."""
    quantity = f"Share of {contributor.name} in {requirement.name}"
    behaviour = Quantity("behaviour", "b", contributor.behaviour, "[-]", _contributor_source(contributor, "behaviour"))
    table = SELECTION[contributor.behaviour][requirement.index]
    if table != WINDOW or requirement.index == "absolute":
        return _pointing_trace(prefix, key, quantity, "s", share, "[-]",
                               f"s = the selection table's share of a {contributor.behaviour} contributor in the "
                               f"{requirement.index} index",
                               (behaviour, Quantity("the table's share", "s_table", 1.0 if table == WINDOW else table,
                                                    "[-]", "constant: the selection table (PE-7)")),
                               equation_id="pointing.share_table", notes=(RULES[contributor.behaviour],))
    window_name = "stability_s" if (requirement.index == "relative" and requirement.stability_s is not None) \
        else "window_s"
    window = requirement.window_for(requirement.index)
    ratio = window / contributor.period_s
    inputs_ = (behaviour, Quantity("period", "T", contributor.period_s, "[s]", _contributor_source(contributor,
                                                                                                    "period_s")),
               Quantity("window", "t", window, "[s]", _requirement_source(requirement, window_name)))
    intermediates = (Quantity("window in periods", "r", ratio, "[-]", "computed: r = t / T"),)
    if requirement.index == "mean":
        equation, entry = "s = min(1, 1 / (pi r)), r = t / T", "pointing.share_mean_window"
    elif requirement.index == "relative":
        equation, entry = ("s = the largest distance from the window mean, 1 + |sin(pi r)| / (pi r) from one "
                           "period on, r = t / T"), "pointing.share_relative_window"
    else:
        equation, entry = "s = 2 min(1, 1 / (pi r)), r = t / T", "pointing.share_change_window"
    return _pointing_trace(prefix, key, quantity, "s", share, "[-]", equation, inputs_, equation_id=entry,
                           intermediates=intermediates, notes=(RULES[contributor.behaviour],))


def _requirement_traces(prefix: str, requirement: Requirement, result: RequirementResult, contributors: list,
                        line_of_sight: str) -> dict:
    """Every known figure of one requirement's budget."""
    found = []
    req = requirement.name
    by_name = {c.name: c for c in contributors}
    shared = set()
    for term in result.terms:
        contributor = by_name[term.contributor]
        base = f"{req}/term/{term.contributor}/"
        if term.share is not None and term.contributor not in shared:
            shared.add(term.contributor)
            found.append(_share_trace(prefix, base + "share", contributor, requirement, term.share))
        share = Quantity("share", "s", term.share, "[-]", f"trace: {prefix}{base}share")
        if term.mean_rad is not None:
            given = term.axis in contributor.mean_rad
            mean_source = _contributor_source(contributor, f"mean_arcsec[{term.axis}]") if given \
                else f"computed: {contributor.name} has no mean about {term.axis}"
            found.append(_pointing_trace(
                prefix, f"{base}{term.axis}/mean", f"Mean of {term.contributor} about {term.axis} in {req}", "m",
                _as(term.mean_rad), "[arcsec]", "m = s * mu",
                (share, Quantity("contributor's mean", "mu", _as(contributor.mean_rad.get(term.axis, 0.0)), "[arcsec]",
                                 mean_source)), equation_id="pointing.term_mean"))
        if term.std_rad is not None:
            given = term.axis in contributor.spread_rad
            spread_source = _contributor_source(contributor, f"spread_arcsec[{term.axis}]") if given \
                else f"computed: {contributor.name} has no spread about {term.axis}"
            found.append(_pointing_trace(
                prefix, f"{base}{term.axis}/std", f"Standard deviation of {term.contributor} about {term.axis} in {req}",
                "sigma", _as(term.std_rad), "[arcsec]", "sigma = s * w * f",
                (share, Quantity("contributor's spread", "w", _as(contributor.spread_rad.get(term.axis, 0.0)),
                                 "[arcsec]", spread_source),
                 Quantity(f"standard deviation of a spread of 1, {contributor.distribution}", "f",
                          STD_OF_SPREAD[contributor.distribution], "[-]",
                          _contributor_source(contributor, "distribution"))),
                equation_id="pointing.term_std", notes=(f"PE-13: a {contributor.distribution} spread",)))
    for axis_sum in result.sums:
        axis = axis_sum.axis
        terms = [t for t in result.terms if t.axis == axis]
        base = f"{req}/axis/{axis}/"
        if axis_sum.mean_rad is not None:
            found.append(_pointing_trace(
                prefix, base + "mean", f"Mean about {axis} in {req}", "m_" + axis, _as(axis_sum.mean_rad), "[arcsec]",
                f"m_{axis} = sum of the terms' means",
                tuple(Quantity(f"mean of {t.contributor}", f"m_{i + 1}", _as(t.mean_rad), "[arcsec]",
                               f"trace: {prefix}{req}/term/{t.contributor}/{axis}/mean") for i, t in enumerate(terms)),
                equation_id="pointing.sum_means"))
        if axis_sum.std_rad is not None:
            rss = []
            groups = list(dict.fromkeys(t.group for t in terms if t.group))
            for group in groups:
                members = [t for t in terms if t.group == group]
                value = _as(math.fsum(t.std_rad for t in members))
                found.append(_pointing_trace(
                    prefix, f"{base}group/{group}", f"Correlated group {group} about {axis} in {req}", "sigma_g",
                    value, "[arcsec]", "sigma_g = sum of the group's deviations",
                    tuple(Quantity(f"deviation of {t.contributor}", f"sigma_{i + 1}", _as(t.std_rad), "[arcsec]",
                                   f"trace: {prefix}{req}/term/{t.contributor}/{axis}/std")
                          for i, t in enumerate(members)), equation_id="pointing.group_sum"))
                rss.append((f"group {group}", value, f"trace: {prefix}{base}group/{group}"))
            rss += [(f"deviation of {t.contributor}", _as(t.std_rad), f"trace: {prefix}{req}/term/{t.contributor}/{axis}/std")
                    for t in terms if not t.group]
            found.append(_pointing_trace(
                prefix, base + "std", f"Standard deviation about {axis} in {req}", "sigma_" + axis,
                _as(axis_sum.std_rad), "[arcsec]", f"sigma_{axis} = sqrt(sum of the squares)",
                tuple(Quantity(name, f"x_{i + 1}", value, "[arcsec]", source)
                      for i, (name, value, source) in enumerate(rss)),
                equation_id="pointing.root_sum_square", notes=("PE-4: the groups and the independent terms add "
                                                               "root-sum-square",)))
    cone = requirement.axis == "line_of_sight"
    probability = Quantity("probability", "P", result.probability, "[-]",
                           _requirement_source(requirement, "probability"))
    if result.factor is not None:
        if cone:
            found.append(_pointing_trace(prefix, f"{req}/factor", f"Factor of the probability of {req}", "k",
                                         result.factor, "[-]", "k = sqrt(-2 ln(1 - P))", (probability,),
                                         equation_id="pointing.cone_factor",
                                         notes=("PE-10: the radius that holds P of a circular Gaussian",)))
        else:
            found.append(_pointing_trace(prefix, f"{req}/factor", f"Factor of the probability of {req}", "k",
                                         result.factor, "[-]", "k: P(|X| <= k) = P for a standard normal X",
                                         (probability,), equation_id="pointing.normal_factor"))
    axes = [s.axis for s in result.sums]
    if result.mean_rad is not None:
        terms_ = tuple(Quantity(f"mean about {a}", f"m_{a}", _as(s.mean_rad), "[arcsec]",
                                f"trace: {prefix}{req}/axis/{a}/mean") for a, s in zip(axes, result.sums))
        if cone:
            found.append(_pointing_trace(prefix, f"{req}/mean", f"Mean of {req}", "m", _as(result.mean_rad),
                                         "[arcsec]", f"m = sqrt({' + '.join(f'm_{a}^2' for a in axes)})", terms_,
                                         equation_id="pointing.cone_mean",
                                         notes=(f"the two axes across the line of sight, body {line_of_sight}",)))
        else:
            found.append(_pointing_trace(prefix, f"{req}/mean", f"Mean of {req}", "m", _as(result.mean_rad),
                                         "[arcsec]", f"m = |m_{axes[0]}|", terms_, equation_id="pointing.axis_mean"))
    if result.std_rad is not None:
        terms_ = tuple(Quantity(f"deviation about {a}", f"sigma_{a}", _as(s.std_rad), "[arcsec]",
                                f"trace: {prefix}{req}/axis/{a}/std") for a, s in zip(axes, result.sums))
        if cone:
            found.append(_pointing_trace(prefix, f"{req}/std", f"Standard deviation of {req}", "sigma",
                                         _as(result.std_rad), "[arcsec]",
                                         f"sigma = max({', '.join(f'sigma_{a}' for a in axes)})", terms_,
                                         equation_id="pointing.cone_std"))
        else:
            found.append(_pointing_trace(prefix, f"{req}/std", f"Standard deviation of {req}", "sigma",
                                         _as(result.std_rad), "[arcsec]", f"sigma = sigma_{axes[0]}", terms_,
                                         equation_id="pointing.axis_std"))
    if result.value_rad is not None:
        found.append(_pointing_trace(
            prefix, f"{req}/value", f"Value of {req} at its probability", "v", _as(result.value_rad), "[arcsec]",
            "v = m + k * sigma",
            (Quantity("mean", "m", _as(result.mean_rad), "[arcsec]", f"trace: {prefix}{req}/mean"),
             Quantity("factor of the probability", "k", result.factor, "[-]", f"trace: {prefix}{req}/factor"),
             Quantity("standard deviation", "sigma", _as(result.std_rad), "[arcsec]", f"trace: {prefix}{req}/std")),
            equation_id="pointing.value", notes=(f"interpretation {result.interpretation}: the sum is the same for "
                                                 "each (PE-14)",)))
    if result.margin_rad is not None:
        limit = Quantity("limit", "L", _as(result.limit_rad), "[arcsec]", _requirement_source(requirement,
                                                                                             "limit_arcsec"))
        found.append(_pointing_trace(
            prefix, f"{req}/margin", f"Margin of {req}", "M", _as(result.margin_rad), "[arcsec]", "M = L - v",
            (limit, Quantity("value", "v", _as(result.value_rad), "[arcsec]", f"trace: {prefix}{req}/value")),
            equation_id="pointing.margin"))
        found.append(_pointing_trace(
            prefix, f"{req}/status", f"Status of {req}", "status", result.status, "[-]", "met when M >= 0",
            (Quantity("margin", "M", _as(result.margin_rad), "[arcsec]", f"trace: {prefix}{req}/margin"),),
            equation_id="pointing.status"))
    return dict(found)


# -- text and CSV --------------------------------------------------------------------------------------------------

def number(value: float | None, digits: int = 4) -> str:
    """``value`` with ``digits`` significant figures, or "TBD"."""
    return TBD if value is None else f"{value:.{digits}g}"


RESULT_HEADER = ("Requirement", "Index", "Kind", "Axis", "Probability [-]", "Mean [arcsec]", "Std [arcsec]",
                 "Value [arcsec]", "Limit [arcsec]", "Margin [arcsec]", "Status")


def result_cells(result: RequirementResult) -> tuple:
    """The cells of :data:`RESULT_HEADER` for ``result``."""
    return (result.requirement, result.index, result.kind, axis_label(result.axis), number(result.probability, 6),
            number(rad_to_arcsec(result.mean_rad)), number(rad_to_arcsec(result.std_rad)),
            number(rad_to_arcsec(result.value_rad)), number(rad_to_arcsec(result.limit_rad)),
            number(rad_to_arcsec(result.margin_rad)), result.status)


def axis_label(axis: str) -> str:
    return "line of sight" if axis == "line_of_sight" else axis


def report_lines(budget: PointingBudget) -> list[str]:
    """The budget as text: the results as a table, then for each
    requirement the contributors that enter it with their share and rule,
    and why a value is "TBD"."""
    lines = [f"{budget.spacecraft}: pointing error budget, {len(budget.results)} requirement(s), "
             f"{budget.contributors} contributor(s)" + ("" if budget.complete else "; incomplete (TBD below)")]
    if budget.line_of_sight:
        lines.append(f"  line of sight along body {budget.line_of_sight}")
    table = [RESULT_HEADER] + [result_cells(result) for result in budget.results]
    widths = [max(len(row[k]) for row in table) for k in range(len(RESULT_HEADER))]
    numeric = range(4, 10)
    for row in table:
        lines.append("  " + "  ".join(cell.rjust(w) if k in numeric else cell.ljust(w)
                                      for k, (cell, w) in enumerate(zip(row, widths))).rstrip())
    for result in budget.results:
        lines.append(f"  {result.requirement} ({result.kind} {result.index}, {axis_label(result.axis)}, "
                     f"{result.interpretation}):")
        for term in result.terms:
            lines.append(f"    {term.contributor} about {term.axis}: share {number(term.share)}, mean "
                         f"{number(rad_to_arcsec(term.mean_rad))} arcsec, std {number(rad_to_arcsec(term.std_rad))} "
                         f"arcsec{', group ' + term.group if term.group else ''} ({term.rule})")
        for note in result.notes:
            lines.append(f"    TBD: {note}" if result.status == TBD else f"    note: {note}")
    return lines


def csv_rows(budget: PointingBudget) -> list[tuple]:
    """The budget as CSV rows: the results, a blank row, the terms."""
    results = budget.rows()
    terms = budget.term_rows()
    rows: list = [tuple(results[0]) if results else ("no requirement",)]
    rows += [tuple(row.values()) for row in results]
    rows.append(())
    rows.append(tuple(terms[0]) if terms else ("no contributor enters a requirement",))
    rows += [tuple(row.values()) for row in terms]
    return rows


# -- the scenario's sensors as contributors (option B) -------------------------------------------------------------

#: The sensor kinds Add Scenario Sensors reads, with the parameter that holds their noise.
SENSOR_NOISE = {"star_tracker": "noise_arcsec", "imu": "gyro_noise_rad_s", "coarse_sun_sensor": "noise_std"}
#: [deg] The sun angle at which a sun sensor's output noise is turned into an angle: the angle the device
#: catalog derives its sun sensors' output noise at (engine.device_catalog, the SS200 and nanoSSOC entries).
SUN_SENSOR_REFERENCE_ANGLE_DEG = 45.0
#: [s] The tick the device catalog states a gyroscope's rate noise ``gyro_noise_rad_s`` for: it converts the
#: published angle random walk for a 1 s tick (engine.device_catalog, the gyroscope entries).
GYRO_NOISE_TICK_S = 1.0


def gyro_angle_error_rad(noise_rad_s: float, interval_s: float) -> float:
    """[rad] The 1-sigma angle error that a gyroscope's rate noise builds
    up between two attitude fixes (decision PE-21): a random walk of
    ``interval_s / GYRO_NOISE_TICK_S`` independent ticks, each with an
    angle error of ``noise_rad_s * GYRO_NOISE_TICK_S``, so
    ``noise_rad_s * sqrt(interval_s * GYRO_NOISE_TICK_S)``. With the
    catalog's 1 s tick this is the angle random walk [rad/sqrt(s)] times
    the square root of the interval [s]."""
    return noise_rad_s * math.sqrt(interval_s * GYRO_NOISE_TICK_S)


def _noise_source(sc, sensor, key: str) -> tuple:
    """``(value, source)`` of a sensor's noise parameter: the catalog
    product its name names when the value is that product's, else the
    scenario; ``(None, reason)`` when the scenario does not give it."""
    from .. import idm_devices

    where = f"{sc.name}.sensors[{sensor.name}].params.{key}"
    value = sensor.params.get(key)
    if value is None:
        return None, f"TBD: {where} is not given (the run models no noise)"
    product = idm_devices.catalog_product(sensor.name, sensor.kind)
    if product is not None and product.params.get(key) == value:
        return float(value), f"catalog: {product.display_name}, {product.source_url}"
    return float(value), f"scenario: {where}"


def sensor_contributor(sc, sensor, fix_interval=None):
    """The knowledge contributor of a star tracker, gyroscope or sun sensor
    of ``sc`` (a ``schema.budgets.PointingContributorConfig``, arcsec), or
    None for another kind (PE-15, PE-21):

    * a star tracker: its 1-sigma ``noise_arcsec`` about each axis;
    * a sun sensor: its output noise as an angle, ``noise_std /
      sin(45 deg)`` [rad] (:data:`SUN_SENSOR_REFERENCE_ANGLE_DEG`), about
      each axis;
    * a gyroscope: the angle error its rate noise builds up over the time
      between attitude fixes ``fix_interval`` (a ``SourcedValue`` [s], the
      pointing budget's ``attitude_fix_interval_s``), by
      :func:`gyro_angle_error_rad`, about each axis; "TBD", with its rate
      noise in the source, while that time is not given or is TBD.
    """
    from ..schema.budgets import POINTING_AXES, PointingContributorConfig, SourcedValue

    key = SENSOR_NOISE.get(sensor.kind)
    if key is None:
        return None
    value, source = _noise_source(sc, sensor, key)
    if sensor.kind == "imu":
        interval = fix_interval.known if fix_interval is not None else None
        if value is not None and interval is not None:
            source = (f"{source}; as an angle: random walk of the rate noise over the time between attitude fixes, "
                      f"{value:g} rad/s x sqrt({interval:g} s x {GYRO_NOISE_TICK_S:g} s) (the rate noise is for a "
                      f"{GYRO_NOISE_TICK_S:g} s tick); time between attitude fixes: {fix_interval.source}")
            value = rad_to_arcsec(gyro_angle_error_rad(value, interval))
        else:
            if value is not None:
                source = (f"TBD: rate noise {value:g} rad/s ({source}); the angle error it gives depends on the "
                          "time between attitude fixes")
            value = None
    elif sensor.kind == "coarse_sun_sensor" and value is not None:
        angle = math.sin(math.radians(SUN_SENSOR_REFERENCE_ANGLE_DEG))
        source = (f"{source}; as an angle: {value:g} / sin({SUN_SENSOR_REFERENCE_ANGLE_DEG:g} deg), the catalog's "
                  "reference sun angle")
        value = rad_to_arcsec(value / angle)
    spread = {axis: SourcedValue(value, source) for axis in POINTING_AXES}
    return PointingContributorConfig(f"{sensor.name} noise", kind="knowledge", behaviour="random",
                                     distribution="gaussian", spread_arcsec=spread, sensor=sensor.name)


def sensor_contributors(sc, pointing) -> list:
    """The contributors of ``sc``'s star trackers, gyroscopes and sun
    sensors that ``pointing`` does not hold yet (by the sensor's name),
    each with a name not taken."""
    have = {c.sensor for c in pointing.contributors if c.sensor}
    names = {c.name for c in pointing.contributors}
    added = []
    for sensor in sc.sensors:
        if sensor.name in have:
            continue
        contributor = sensor_contributor(sc, sensor, pointing.attitude_fix_interval_s)
        if contributor is None:
            continue
        stem, number_ = contributor.name, 2
        while contributor.name in names:
            contributor.name = f"{stem} {number_}"
            number_ += 1
        names.add(contributor.name)
        added.append(contributor)
    return added


# -- the indices measured from a run (scope C) ---------------------------------------------------------------------

#: The recorded series of a spacecraft's attitude error, in the order they are read: the Mission Plan's executor,
#: then the comms pointing and the pointing modes. Each is the angle of the flight software's attitude error [deg] (PE-27).
ERROR_SERIES = ("plan.pointing_error_deg", "comms_pointing.pointing_error_deg", "pointing_modes.pointing_error_deg")
#: The indices measured from a run.
MEASURED_INDICES = ("absolute", "mean", "relative")
#: The status of a requirement that a run does not measure.
NOT_MEASURED = "not measured"


@dataclass(frozen=True)
class ErrorSeries:
    """A run's attitude error series: the sample times [s] and the angle of
    the attitude error [rad] (one value per sample, at least zero)."""

    name: str
    time_s: np.ndarray
    error_rad: np.ndarray


def error_series(result, spacecraft: str) -> ErrorSeries | None:
    """The attitude error series of ``spacecraft`` in the run ``result`` (an
    ``engine.results.ResultSet``), or None when the run records none
    (:data:`ERROR_SERIES`). The series' degrees become radians here: the
    one conversion on the run's side. Samples that are not finite are
    left out."""
    for suffix in ERROR_SERIES:
        series = result.series.get(f"{spacecraft}.{suffix}")
        if series is None or not len(series.time_s):
            continue
        time_s = np.asarray(series.time_s, dtype=float)
        error = np.abs(np.radians(np.asarray(series.data, dtype=float).reshape(len(time_s), -1)[:, 0]))
        finite = np.isfinite(time_s) & np.isfinite(error)
        return ErrorSeries(series.name, time_s[finite], error[finite])
    return None


def sample_quantile(values: np.ndarray, probability: float) -> float:
    """The smallest of ``values`` that at least ``probability`` of them do
    not exceed (the inverse of the samples' distribution function; no
    interpolation, so the result is a recorded value)."""
    if not len(values):
        raise ValueError("no samples")
    if not 0.0 < probability < 1.0:
        raise ValueError("the probability must be in (0, 1)")
    ordered = np.sort(np.asarray(values, dtype=float))
    rank = math.ceil(probability * len(ordered) - 1e-12)  # [-] 1-based; the tolerance keeps exact products exact
    return float(ordered[min(max(rank, 1), len(ordered)) - 1])


def windows(series: ErrorSeries, length_s: float) -> list[np.ndarray]:
    """The consecutive windows of ``length_s`` [s] over ``series``, from its
    first sample: the samples of each as an array of their errors [rad].
    Each sample stands for the series' typical step (the median time
    between samples), so ``n`` samples a step apart cover ``n`` steps. A
    last window that the series does not cover in full is left out
    (PE-34). The samples are in time order, as a run records them."""
    if length_s <= 0.0:
        raise ValueError("the window must be longer than zero")
    time_s = series.time_s
    if not len(time_s):
        return []
    step = float(np.median(np.diff(time_s))) if len(time_s) > 1 else 0.0  # [s]
    span = float(time_s[-1] - time_s[0]) + step  # [s] the time the samples cover
    count = int(math.floor(span / length_s + 1e-9))  # [-] full windows
    index = np.floor((time_s - time_s[0]) / length_s + 1e-9)  # [-] each sample's window, in time order
    bounds = np.searchsorted(index, np.arange(count + 1), side="left")
    return [series.error_rad[a:b] for a, b in zip(bounds[:-1], bounds[1:]) if b > a]


def _window_values(index: str, parts: list) -> np.ndarray:
    """The values whose sample quantile is the index: the window means
    (mean), or each sample's distance from its window's mean (relative)."""
    if index == "mean":
        return np.array([float(np.mean(part)) for part in parts])
    return np.concatenate([np.abs(part - np.mean(part)) for part in parts])


@dataclass(frozen=True)
class Measured:
    """One requirement's index measured from a run [rad] (None: "TBD" or
    not measured), beside the budget's value of the same requirement."""

    requirement: str
    index: str
    kind: str
    axis: str
    probability: float | None
    series: str  # the series' name, "" without one
    samples: int  # [-] samples the value is taken from
    windows: int  # [-] windows the value is taken from (0 for the absolute index)
    value_rad: float | None
    limit_rad: float | None
    margin_rad: float | None
    budget_rad: float | None  # the budget's value at the same probability
    status: str
    notes: tuple  # tuple[str]


def measure(requirement: Requirement, series: ErrorSeries | None, budget_rad: float | None = None) -> Measured:
    """The index of ``requirement`` measured from ``series`` (PE-27 to
    PE-36): the absolute error at the requirement's probability over every
    sample, the mean error over the window means, the relative error over
    the samples' distances from their window's mean. A knowledge
    requirement, an index a run does not measure, a missing series or
    window, a run shorter than one window or a probability that is TBD
    gives no value, with a note that says why."""
    notes: list = []
    value = None
    samples = windows_ = 0
    probability = requirement.probability
    if requirement.kind != "performance" or requirement.index not in MEASURED_INDICES:
        notes.append(f"a run does not measure the {requirement.kind} {requirement.index} index")
        status = NOT_MEASURED
    elif series is None:
        notes.append("the run records no attitude error series for this spacecraft (a Mission Plan or comms "
                     "pointing records one)")
        status = NOT_MEASURED
    elif not len(series.error_rad):
        notes.append(f"{series.name} has no finite sample")
        status = NOT_MEASURED
    elif requirement.index != "absolute" and requirement.window_for(requirement.index) is None:
        what = "stability time or observation period" if requirement.index == "relative" else "observation period"
        notes.append(f"the {what} of {requirement.name} is TBD")
        status = TBD
    elif probability is None:
        notes.append(f"the probability of {requirement.name} is TBD")
        status = TBD
    elif requirement.index == "absolute":
        samples = len(series.error_rad)
        value = sample_quantile(series.error_rad, probability)
        status = TBD
    else:
        length = requirement.window_for(requirement.index)
        parts = windows(series, length)
        if not parts:
            notes.append(f"the run is shorter than one window of {length:g} s")
            status = NOT_MEASURED
        else:
            samples = sum(len(part) for part in parts)
            windows_ = len(parts)
            value = sample_quantile(_window_values(requirement.index, parts), probability)
            status = TBD
    if value is not None and requirement.index == "relative":
        notes.append("the series is the angle of the error, not its direction: a change of direction at the same "
                     "angle does not show, so the true relative error can be larger")
    elif value is not None:
        notes.append("the series is the angle of the whole attitude error: about one axis or across the line "
                     "of sight the error is at most this angle")
        if requirement.interpretation != "temporal":
            notes.append(f"one run gives the temporal view only; the {requirement.interpretation} "
                         "interpretation needs the runs of a Monte Carlo batch")
    limit = requirement.limit_rad
    if value is not None and limit is None:
        notes.append(f"the limit of {requirement.name} is TBD")
    margin = None if value is None or limit is None else limit - value
    if margin is not None:
        status = MET if margin >= 0.0 else NOT_MET
    return Measured(requirement.name, requirement.index, requirement.kind, requirement.axis, probability,
                    series.name if series is not None else "", samples, windows_, value, limit, margin, budget_rad,
                    status, tuple(dict.fromkeys(notes)))


def measured_indices(sc, result) -> list[Measured]:
    """The indices of each requirement of ``sc``'s ``budgets.pointing``
    measured from the run ``result``, in the section's order, each with
    the budget's value beside it (empty without the section)."""
    section = sc.budgets.pointing if sc.budgets is not None else None
    if section is None:
        return []
    line_of_sight, requirements, contributors = inputs(section)
    series = error_series(result, sc.name)
    return [measure(requirement, series, evaluate(requirement, contributors, line_of_sight).value_rad)
            for requirement in requirements]


# -- the measured indices as text and CSV ----------------------------------------------------------------------------

MEASURED_HEADER = ("Requirement", "Index", "Axis", "Probability [-]", "Samples [-]", "Windows [-]",
                   "Budget [arcsec]", "Measured [arcsec]", "Limit [arcsec]", "Margin [arcsec]", "Status")


def measured_cells(measured: Measured) -> tuple:
    """The cells of :data:`MEASURED_HEADER` for ``measured``: a value that
    is not measured is empty, a TBD value "TBD"."""
    def value(rad):
        return "" if measured.status == NOT_MEASURED and rad is None else number(rad_to_arcsec(rad))

    return (measured.requirement, measured.index, axis_label(measured.axis), number(measured.probability, 6),
            str(measured.samples), str(measured.windows), number(rad_to_arcsec(measured.budget_rad)),
            value(measured.value_rad), number(rad_to_arcsec(measured.limit_rad)), value(measured.margin_rad),
            measured.status)


def measured_lines(measured: list, run: str) -> list[str]:
    """The measured indices as text: a table, then each requirement's
    notes. ``run`` names the run (for example "run 3")."""
    series = next((m.series for m in measured if m.series), "")
    lines = [f"Measured from {run}" + (f" ({series})" if series else "; it records no attitude error series")
             + f": {len(measured)} requirement(s)"]
    table = [MEASURED_HEADER] + [measured_cells(m) for m in measured]
    widths = [max(len(row[k]) for row in table) for k in range(len(MEASURED_HEADER))]
    numeric = range(3, 10)
    for row in table:
        lines.append("  " + "  ".join(cell.rjust(w) if k in numeric else cell.ljust(w)
                                      for k, (cell, w) in enumerate(zip(row, widths))).rstrip())
    for m in measured:
        for note in m.notes:
            lines.append(f"  {m.requirement}: {note}")
    return lines


def measured_rows(measured: list) -> list[dict]:
    """One row per requirement, angles in arcsec (None: "TBD" or not
    measured)."""
    return [{"requirement": m.requirement, "index": m.index, "kind": m.kind, "axis": m.axis,
             "probability": m.probability, "series": m.series, "samples": m.samples, "windows": m.windows,
             "budget_arcsec": rad_to_arcsec(m.budget_rad), "measured_arcsec": rad_to_arcsec(m.value_rad),
             "limit_arcsec": rad_to_arcsec(m.limit_rad), "margin_arcsec": rad_to_arcsec(m.margin_rad),
             "status": m.status, "notes": "; ".join(m.notes)} for m in measured]


def measured_csv_rows(measured: list) -> list[tuple]:
    """The measured indices as CSV rows: a header, then one row per
    requirement."""
    rows = measured_rows(measured)
    return [tuple(rows[0]) if rows else ("no requirement",)] + [tuple(row.values()) for row in rows]


# -- the indices over a Monte Carlo batch (scope D) ------------------------------------------------------------------

def pointing_spacecraft(scenario) -> list[str]:
    """The spacecraft of ``scenario`` whose ``budgets.pointing`` has a
    requirement: a Monte Carlo batch keeps their attitude error series
    (PEB-D, decision PE-38)."""
    return [sc.name for sc in scenario.spacecraft
            if sc.budgets is not None and sc.budgets.pointing is not None and sc.budgets.pointing.requirements]


def retained_errors(result, names) -> dict:
    """What a Monte Carlo run keeps of the attitude error of each of
    ``names`` (PE-38): ``{name: {"series", "time_s", "error_rad"}}``, every
    k-th finite sample so that at most ``monte_carlo_results.MAX_SAMPLES``
    stay (the same stride as the batch's orbits). A spacecraft that records
    no error series is left out."""
    from .monte_carlo_results import stride_for

    kept = {}
    for name in names:
        series = error_series(result, name)
        if series is None or not len(series.time_s):
            continue
        stride = stride_for(len(series.time_s))
        kept[name] = {"series": series.name, "time_s": series.time_s[::stride].tolist(),
                      "error_rad": series.error_rad[::stride].tolist()}
    return kept


#: How a batch's runs give one index for each statistical interpretation (ECSS-E-ST-60-10; PE-39).
BATCH_RULES = {
    "temporal": "each run's own value at the probability over its time; the batch shows the worst run",
    "ensemble": "at each time, the value at the probability over the runs; the batch shows the largest over time",
    "mixed": "every sample of every run together, the value at the probability",
}


@dataclass(frozen=True)
class BatchMeasured:
    """One requirement's index over a Monte Carlo batch [rad] (scope D,
    PE-38 to PE-43). ``runs`` is N, the runs judged: the runs with the
    series and the crashed runs (a crashed run counts as not meeting the
    requirement, PE-40). For the temporal interpretation, ``not_met`` is k,
    the runs whose own value exceeds the limit (crashed included), and
    ``bound`` the exact upper bound of k/N at the requirement's probability
    as confidence (PE-41); None otherwise."""

    requirement: str
    index: str
    kind: str
    axis: str
    probability: float | None
    interpretation: str
    series: str
    runs: int
    crashed: int
    samples: int  # [-] samples of one run the value is taken from
    windows: int  # [-] windows of one run (0 for the absolute index)
    value_rad: float | None
    worst_run: int | None  # the run of the temporal value
    not_met: int | None
    bound: float | None
    limit_rad: float | None
    margin_rad: float | None
    budget_rad: float | None
    status: str
    notes: tuple


def _run_values(requirement: Requirement, series: ErrorSeries) -> tuple[np.ndarray, int]:
    """(the values whose sample quantile is the index, the windows) of one
    run, in time order: its samples (absolute), its window means (mean),
    or each sample's distance from its window's mean (relative)."""
    if requirement.index == "absolute":
        return series.error_rad, 0
    length = requirement.window_for(requirement.index)
    if length is None:  # batch_measure checked it: TBD
        return np.zeros(0), 0
    parts = windows(series, length)
    return (_window_values(requirement.index, parts) if parts else np.zeros(0)), len(parts)


def _batch_unjudged(requirement: Requirement, has_errors: bool, any_rows: bool,
                    crashed: int) -> tuple[str, str] | None:
    """``(status, note)`` when a batch cannot judge ``requirement``
    (:func:`batch_measure`): an index a run does not measure, no series,
    or a TBD window or probability; None when it can."""
    if requirement.kind != "performance" or requirement.index not in MEASURED_INDICES:
        return NOT_MEASURED, f"a run does not measure the {requirement.kind} {requirement.index} index"
    if not has_errors:
        return NOT_MEASURED, ("the batch keeps no attitude error series of this spacecraft: a batch made before "
                              "2.31, or runs without a Mission Plan or comms pointing; run the batch again")
    if not any_rows and not crashed:
        return NOT_MEASURED, "no run of the batch recorded the attitude error series"
    if requirement.index != "absolute" and requirement.window_for(requirement.index) is None:
        what = "stability time or observation period" if requirement.index == "relative" else "observation period"
        return TBD, f"the {what} of {requirement.name} is TBD"
    if requirement.probability is None:
        return TBD, f"the probability of {requirement.name} is TBD"
    return None


def _batch_notes(requirement: Requirement, interpretation: str, value: float | None, status: str,
                 crashed: int) -> list:
    """The notes :func:`batch_measure` adds after the value: the crashed
    runs, what the series is, the batch rule and a reinterpretation."""
    notes = []
    if crashed and (value is not None or status == NOT_MET):
        notes.append(f"{crashed} crashed run(s) count as not meeting {requirement.name}")
    if value is not None and requirement.index == "relative":
        notes.append("the series is the angle of the error, not its direction: a change of direction at the same "
                     "angle does not show, so the true relative error can be larger")
    elif value is not None:
        notes.append("the series is the angle of the whole attitude error: about one axis or across the line "
                     "of sight the error is at most this angle")
    if status != NOT_MEASURED and requirement.kind == "performance" and requirement.probability is not None:
        notes.append(f"{interpretation}: {BATCH_RULES[interpretation]}")
    if interpretation != requirement.interpretation:
        notes.append(f"the interpretation {requirement.interpretation!r} is read as temporal")
    return notes


def batch_measure(requirement: Requirement, time_s: np.ndarray | None, errors_rad: np.ndarray | None,
                  runs: list, crashed: int, series_name: str = "",
                  budget_rad: float | None = None) -> BatchMeasured:
    """The index of ``requirement`` over a batch (PE-39): ``errors_rad`` is
    each run's angle [rad], shape (runs, samples), on ``time_s`` [s]; a
    row of NaN is a run without the series (not judged). ``crashed`` runs
    count as not meeting the requirement: as an error larger than any
    limit (PE-40). The rules of :data:`BATCH_RULES`; the values within a
    run are those of :func:`measure` (PE-30, PE-34, PE-35)."""
    notes: list = []
    value = worst = not_met = bound = None
    samples = windows_ = judged = 0
    probability = requirement.probability
    interpretation = requirement.interpretation if requirement.interpretation in BATCH_RULES else "temporal"
    rows = [] if errors_rad is None else [k for k in range(errors_rad.shape[0]) if np.isfinite(errors_rad[k]).any()]
    unjudged = _batch_unjudged(requirement, errors_rad is not None, bool(rows), crashed)
    if unjudged is not None:
        status, note = unjudged
        notes.append(note)
    else:
        # for the type checker: _batch_unjudged lets only a batch with errors, times and a probability on
        assert time_s is not None and errors_rad is not None and probability is not None  # noqa: S101
        per_run = []
        for k in rows:
            finite = np.isfinite(errors_rad[k])
            values, windows_ = _run_values(requirement, ErrorSeries(series_name, time_s[finite],
                                                                   errors_rad[k][finite]))
            if len(values):
                per_run.append((k, values))
        judged = len(per_run) + crashed
        if not per_run:
            notes.append(f"no run is longer than one window of {requirement.window_for(requirement.index):g} s"
                         if rows else "every run of the batch crashed")
            status = NOT_MEASURED if rows else NOT_MET
        else:
            samples = max(int(np.isfinite(errors_rad[k]).sum()) for k, _values in per_run)
            if interpretation == "temporal":
                own = [(sample_quantile(values, probability), runs[k]) for k, values in per_run]
                value, worst = max(own)
            else:
                length = min(len(values) for _k, values in per_run)
                table = np.vstack([values[:length] for _k, values in per_run]
                                  + [np.full(length, np.inf)] * crashed)
                if interpretation == "ensemble":
                    value = max(sample_quantile(table[:, j], probability) for j in range(length))
                else:
                    value = sample_quantile(table.ravel(), probability)
                if not math.isfinite(value):
                    notes.append("the crashed runs are more than the requirement's probability allows: the value "
                                 "at the probability is a crashed run's")
                    value = None
            status = TBD if value is not None else NOT_MET
            if interpretation == "temporal" and requirement.limit_rad is not None:
                from .monte_carlo_requirements import clopper_pearson_upper

                not_met = sum(1 for v, _run in own if v > requirement.limit_rad) + crashed
                bound = clopper_pearson_upper(not_met, judged, probability)
    notes += _batch_notes(requirement, interpretation, value, status, crashed)
    limit = requirement.limit_rad
    if value is not None and limit is None:
        notes.append(f"the limit of {requirement.name} is TBD")
    margin = None if value is None or limit is None else limit - value
    if margin is not None:
        status = MET if margin >= 0.0 and not (interpretation == "temporal" and not_met) else NOT_MET
    return BatchMeasured(requirement.name, requirement.index, requirement.kind, requirement.axis, probability,
                         interpretation, series_name, judged, crashed, samples, windows_, value, worst, not_met,
                         bound, limit, margin, budget_rad, status, tuple(dict.fromkeys(notes)))


def batch_measured_indices(sc, batch) -> list[BatchMeasured]:
    """The indices of each requirement of ``sc``'s ``budgets.pointing`` over
    the Monte Carlo ``batch`` (a ``monte_carlo_results.MonteCarloBatch``),
    in the section's order, each with the budget's value beside it (empty
    without the section; PE-38 to PE-43)."""
    section = sc.budgets.pointing if sc.budgets is not None else None
    if section is None:
        return []
    line_of_sight, requirements, contributors = inputs(section)
    errors = batch.pointing_errors_rad.get(sc.name)
    time_s = batch.pointing_time_s.get(sc.name)
    name = batch.pointing_series.get(sc.name, "")
    crashed = len(batch.failed)
    return [batch_measure(requirement, time_s, errors, list(batch.runs), crashed, name,
                          evaluate(requirement, contributors, line_of_sight).value_rad)
            for requirement in requirements]


BATCH_HEADER = ("Requirement", "Index", "Interpretation", "Axis", "Probability [-]", "Runs [-]", "Not met [-]",
                "Upper bound [-]", "Budget [arcsec]", "Measured [arcsec]", "Worst run", "Limit [arcsec]",
                "Margin [arcsec]", "Status")


def batch_cells(measured: BatchMeasured) -> tuple:
    """The cells of :data:`BATCH_HEADER`: a value that is not measured is
    empty, a TBD value "TBD"; "Not met" and "Upper bound" are the temporal
    interpretation's only."""
    def value(rad):
        return "" if measured.status == NOT_MEASURED and rad is None else number(rad_to_arcsec(rad))

    return (measured.requirement, measured.index, measured.interpretation, axis_label(measured.axis),
            number(measured.probability, 6), str(measured.runs),
            "" if measured.not_met is None else str(measured.not_met),
            "" if measured.bound is None else number(measured.bound), number(rad_to_arcsec(measured.budget_rad)),
            value(measured.value_rad), "" if measured.worst_run is None else str(measured.worst_run),
            number(rad_to_arcsec(measured.limit_rad)), value(measured.margin_rad), measured.status)


def batch_lines(measured: list, batch_name: str) -> list[str]:
    """The indices over a batch as text: a table, then each requirement's
    notes. ``batch_name`` names the batch (for example its folder)."""
    series = next((m.series for m in measured if m.series), "")
    lines = [f"Measured over the Monte Carlo batch {batch_name}" + (f" ({series})" if series else "")
             + f": {len(measured)} requirement(s)"]
    table = [BATCH_HEADER] + [batch_cells(m) for m in measured]
    widths = [max(len(row[k]) for row in table) for k in range(len(BATCH_HEADER))]
    numeric = (4, 5, 6, 7, 8, 9, 10, 11, 12)
    for row in table:
        lines.append("  " + "  ".join(cell.rjust(w) if k in numeric else cell.ljust(w)
                                      for k, (cell, w) in enumerate(zip(row, widths))).rstrip())
    for m in measured:
        for note in m.notes:
            lines.append(f"  {m.requirement}: {note}")
    return lines


def batch_csv_rows(measured: list) -> list[tuple]:
    """The indices over a batch as CSV rows: a header, then one row per
    requirement, angles in arcsec."""
    rows = [{"requirement": m.requirement, "index": m.index, "kind": m.kind, "axis": m.axis,
             "probability": m.probability, "interpretation": m.interpretation, "series": m.series, "runs": m.runs,
             "crashed": m.crashed, "not_met": m.not_met, "upper_bound": m.bound,
             "budget_arcsec": rad_to_arcsec(m.budget_rad), "measured_arcsec": rad_to_arcsec(m.value_rad),
             "worst_run": m.worst_run, "limit_arcsec": rad_to_arcsec(m.limit_rad),
             "margin_arcsec": rad_to_arcsec(m.margin_rad), "status": m.status, "notes": "; ".join(m.notes)}
            for m in measured]
    return [tuple(rows[0]) if rows else ("no requirement",)] + [tuple(row.values()) for row in rows]
