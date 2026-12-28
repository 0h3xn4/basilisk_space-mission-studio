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
"""The mass budget with maturity margins.

Each part with mass (that counts toward the model's mass), each mounted
unit with mass, each flexible solar array and the propellant are a line.
A part or unit carries a maturity category of the policy in force
(``model.mass_budget.policy``; by default AIAA S-120-2006's mass growth
allowance, decision D-13) and a subsystem, which picks the policy's column.
A line with no category has no margin and is counted as such.

Totals: the basic (current best estimate) dry mass, the growth allowance,
the dry mass with it, an optional system margin on that (``system_margin_
percent``), the propellant, and the launch mass, compared with the mass
limit and its source. The model's typed or imported mass properties, when
they replace the parts', are noted: the budget is always of the parts.

The spacecraft's equipment list (its ``budgets`` section, ``schema.budgets``)
adds a line, of kind "equipment list", for each item whose mass the 3D
model does not hold (``mass_in_model`` false); its ``mass_column`` picks
the policy's column. Without a 3D model, or with one whose parts carry no
mass (template 23, decision MDL-2), those items replace the one line of
``dry_mass_kg``, which the run still uses (a note compares the two). An
item whose mass is a placeholder has a line with no mass: the totals leave
it out and are incomplete (:attr:`MassBudget.unknown`). A spacecraft
without a section has the lines it always had.

Each figure carries its trace (``engine.trace``, :attr:`MassBudget.traces`,
the pattern of ``engine.propellant_budget``; slice TR-R1b-01): each line's
growth allowance in percent and in kilograms, and each total, built from
the values the budget computes with. A line's trace names its field of the
spacecraft; a total names the lines or the totals it adds.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..config import materials as library
from ..engine.trace import Quantity, Trace, helper

_POLICY_REFERENCE = "the mass margin policy in force (model.mass_budget.policy)"
_OWN = "SpaceMissionStudio's own"


@dataclass
class MassLine:
    item: str
    kind: str  # "part", "equipment", "equipment list", "solar array" or "propellant"
    subsystem: str
    maturity: str  # the category's label, or "" for none
    mass_kg: float | None  # [kg] basic; None: unknown (a placeholder of the equipment list)
    margin_percent: float  # [%]
    column: str  # the policy's column used
    path: str = field(default="", compare=False)  # its mass field, relative to the spacecraft
    maturity_key: str = field(default="", compare=False)  # the category's key in the policy

    @property
    def margin_kg(self) -> float | None:
        return None if self.mass_kg is None else self.mass_kg * self.margin_percent / 100.0


@dataclass
class MassBudget:
    spacecraft: str
    policy: str
    policy_source: str
    lines: list = field(default_factory=list)  # list[MassLine], dry lines
    propellant_kg: float = 0.0  # [kg]
    system_margin_percent: float = 0.0  # [%]
    mass_limit_kg: float | None = None  # [kg]
    limit_source: str = ""
    notes: list = field(default_factory=list)
    #: How each figure was computed (module docstring): ``line/<n>/growth_percent``,
    #: ``line/<n>/growth_kg`` for line ``n`` with a known mass, and ``basic_dry``, ``growth``,
    #: ``system_margin``, ``propellant``, ``launch_mass`` and, with a limit, ``headroom``.
    traces: dict = field(default_factory=dict, compare=False, repr=False)
    propellant_sources: list = field(default_factory=list, compare=False, repr=False)  # [(name, path, kg)]

    @property
    def unknown(self) -> list[str]:
        """The lines of unknown mass: when there is one, every total leaves
        it out and is incomplete."""
        return [line.item for line in self.lines if line.mass_kg is None]

    @property
    def basic_dry_kg(self) -> float:
        return sum(line.mass_kg for line in self.lines if line.mass_kg is not None)

    @property
    def growth_kg(self) -> float:
        return sum(line.margin_kg for line in self.lines if line.mass_kg is not None)

    @property
    def dry_with_growth_kg(self) -> float:
        return self.basic_dry_kg + self.growth_kg

    @property
    def system_margin_kg(self) -> float:
        return self.dry_with_growth_kg * self.system_margin_percent / 100.0

    @property
    def dry_with_margins_kg(self) -> float:
        return self.dry_with_growth_kg + self.system_margin_kg

    @property
    def launch_mass_kg(self) -> float:
        return self.dry_with_margins_kg + self.propellant_kg

    @property
    def headroom_kg(self) -> float | None:
        """The mass limit less the launch mass with margins (negative: over)."""
        return None if self.mass_limit_kg is None else self.mass_limit_kg - self.launch_mass_kg

    def by_subsystem(self) -> dict:
        """``{subsystem: (basic, growth)}`` [kg]."""
        groups: dict = {}
        for line in self.lines:
            if line.mass_kg is None:
                continue
            basic, growth = groups.get(line.subsystem or "(none)", (0.0, 0.0))
            groups[line.subsystem or "(none)"] = (basic + line.mass_kg, growth + line.margin_kg)
        return groups

    def rows(self) -> list[dict]:
        return [{"item": line.item, "kind": line.kind, "subsystem": line.subsystem, "maturity": line.maturity,
                 "basic_mass_kg": line.mass_kg, "growth_percent": line.margin_percent, "growth_kg": line.margin_kg,
                 "mass_with_growth_kg": None if line.mass_kg is None else line.mass_kg + line.margin_kg,
                 "column": line.column} for line in self.lines]


def _moving_parts(sc) -> list[tuple]:
    """``(part, kind, subsystem, field)`` of what moves on the body with a
    mass of its own: the solar arrays and the segments of arms and booms
    (a segment without mass is only a joint)."""
    return [(part, kind, subsystem, key)
            for key, kind, subsystem in (("solar_arrays", "solar array", "solar_array"),
                                         ("hinged_segments", "arm or boom", "mechanisms"),
                                         ("sliding_segments", "arm or boom", "mechanisms"))
            for part in getattr(sc, key, None) or [] if part.mass_kg > 0.0]


def mass_budget(sc) -> MassBudget:
    """The :class:`MassBudget` of spacecraft ``sc``."""
    settings = sc.model.mass_budget if sc.model is not None else None
    policy = library.mass_policy(settings.policy if settings is not None else "")
    budget = MassBudget(sc.name, policy.name, policy.source)
    if settings is not None:
        if settings.system_margin_percent is not None:
            budget.system_margin_percent = float(settings.system_margin_percent)
        budget.mass_limit_kg = settings.mass_limit_kg
        budget.limit_source = settings.limit_source

    def line(item, kind, subsystem, maturity, mass, path=""):
        if maturity and mass is None and subsystem == "electronics":  # the bracket needs the mass
            margins = policy.categories[maturity][1]
            margin = max(v for k, v in margins.items() if k.startswith("electronics"))
            column, label = "electronics (mass unknown: the largest bracket)", policy.categories[maturity][0]
        elif maturity:
            margin, column = library.growth_allowance(policy, maturity, subsystem, 0.0 if mass is None else mass)
            label = policy.categories[maturity][0]
        else:
            margin, column, label = 0.0, "no maturity category", ""
        budget.lines.append(MassLine(item, kind, subsystem, label, None if mass is None else float(mass),
                                     float(margin), column, path, maturity or ""))

    section = getattr(sc, "budgets", None)
    listed = [item for item in section.equipment if not item.mass_in_model] if section is not None else []

    model_mass = False  # the model holds mass of its own (parts or equipment)
    if sc.model is not None:
        for part in sc.model.parts:
            if part.counts_toward_mass and part.mass_kg > 0.0:
                line(part.name, "part", part.subsystem, part.maturity, part.mass_kg,
                     f"model.parts[{part.name}].mass_kg")
        for item in sc.model.equipment:
            if item.mass_kg > 0.0:
                line(item.name, "equipment", item.subsystem, item.maturity, item.mass_kg,
                     f"model.equipment[{item.name}].mass_kg")
        model_mass = bool(budget.lines)
        if sc.model.mass_properties_source != "computed" and (model_mass or not listed):
            budget.notes.append(f"the model's mass properties are {sc.model.mass_properties_source}: the budget is "
                                "of its parts, which the run does not use")
    elif not listed:
        line(sc.name, "spacecraft", "", "", sc.dry_mass_kg, "dry_mass_kg")
        budget.notes.append("no 3D model: the budget is the spacecraft's dry mass as one line")
    for item in listed:
        line(item.name, "equipment list", item.mass_column, item.maturity, item.mass_kg.known,
             f"budgets.equipment[{item.name}].mass_kg")
    for part, kind, subsystem, key in _moving_parts(sc):
        line(part.name, kind, subsystem, "", part.mass_kg, f"{key}[{part.name}].mass_kg")
    for name, key in (("fuel tank", "fuel_tank"), ("station keeping", "station_keeping"),
                      ("GEO station keeping", "geo_station_keeping"),
                      ("libration station keeping", "libration_station_keeping"), ("constant thrust", "constant_thrust")):
        holder = getattr(sc, key)
        attribute = "propellant_mass_kg"
        mass = getattr(holder, attribute, None) if holder is not None else None
        if mass is None and holder is not None:
            attribute = "propellant_kg"
            mass = getattr(holder, attribute, None)
        if mass:
            budget.propellant_kg += float(mass)
            budget.propellant_sources.append((name, f"{key}.{attribute}", float(mass)))
            budget.notes.append(f"propellant: {mass:g} kg in {name}")
    if listed and not model_mass:
        budget.notes.append(("no 3D model" if sc.model is None else "the 3D model's parts carry no mass")
                            + f": the budget is the equipment list, basic dry mass {budget.basic_dry_kg:g} "
                            f"kg; the run uses dry_mass_kg, {sc.dry_mass_kg:g} kg")
    elif listed:
        budget.notes.append(f"{len(listed)} equipment list item(s) are not in the 3D model (mass_in_model false): "
                            "the run's dry mass, from the model, leaves them out")
    if budget.unknown:
        budget.notes.append(f"{len(budget.unknown)} line(s) of unknown mass (a placeholder): the totals leave them "
                            "out and are incomplete: " + ", ".join(budget.unknown[:6])
                            + ("..." if len(budget.unknown) > 6 else ""))
    unclassified = [ln.item for ln in budget.lines if not ln.maturity and ln.kind != "spacecraft"]
    if unclassified:
        budget.notes.append(f"{len(unclassified)} line(s) without a maturity category carry no growth allowance: "
                            + ", ".join(unclassified[:6]) + ("..." if len(unclassified) > 6 else ""))
    budget.traces = _traces(budget, policy, settings is not None)
    return budget


# -- the traces (TR-R1b-01) -------------------------------------------------------------------------------------

@helper
def _line_traces(prefix: str, index: int, entry: MassLine, policy) -> dict:
    """The two traces of a line with a known mass: its growth allowance in
    percent (the policy's table) and in kilograms."""
    where = f"line {index + 1}, {entry.item}"
    key = f"line/{index}/"
    field_source = f"scenario: {entry.path}" if entry.path else ""
    if entry.maturity:
        record = entry.path.rsplit(".", 1)[0]
        percent = Trace(
            f"Growth allowance of {entry.item}", "p", entry.margin_percent, "[%]",
            "p = the policy's allowance for the line's maturity and column", policy.source,
            inputs=(Quantity(f"maturity category ({entry.maturity})", "cat", entry.maturity_key, "[-]",
                             f"scenario: {record}.maturity"),
                    Quantity("the policy's column", "col", entry.column, "[-]",
                             "computed: the line's subsystem; an electronics unit by its mass bracket"),
                    Quantity("allowance in the table", "p_table", entry.margin_percent, "[%]",
                             f"constant: the {policy.name} table, category {entry.maturity_key}")),
            notes=(where,), equation_id="mass.growth_percent", id=prefix + key + "growth_percent")
    else:
        percent = Trace(f"Growth allowance of {entry.item}", "p", entry.margin_percent, "[%]",
                        "p = 0: no maturity category", _OWN,
                        notes=(f"{where}: no maturity category, so no growth allowance",),
                        equation_id="mass.no_category", id=prefix + key + "growth_percent")
    kg = Trace(f"Growth allowance of {entry.item}, mass", "m_g", entry.margin_kg, "[kg]", "m_g = m * p / 100",
               _POLICY_REFERENCE,
               inputs=(Quantity(f"basic mass of {entry.item}", "m", entry.mass_kg, "[kg]", field_source),
                       Quantity("growth allowance", "p", entry.margin_percent, "[%]",
                                f"trace: {prefix}{key}growth_percent")),
               notes=(where,), equation_id="mass.line_growth", id=prefix + key + "growth_kg")
    return {key + "growth_percent": percent, key + "growth_kg": kg}


@helper
def _sum_trace(quantity: str, symbol: str, value: float, parts: list, equation_id: str, trace_id: str,
               notes=()) -> Trace:
    """A total as the sum of ``parts``: ``(name, value, source)`` each [kg]."""
    inputs = tuple(Quantity(name, f"{symbol}_{i + 1}", part, "[kg]", source)
                   for i, (name, part, source) in enumerate(parts))
    return Trace(quantity, symbol, value, "[kg]", f"{symbol} = sum of the {len(parts)} term(s)", _OWN,
                 inputs=inputs, notes=tuple(notes), equation_id=equation_id, id=trace_id)


def _traces(budget: MassBudget, policy, has_settings: bool) -> dict:
    """Every figure's trace (:attr:`MassBudget.traces`), its id
    ``mass/<spacecraft>/<key>``."""
    prefix = f"mass/{budget.spacecraft}/"
    traces: dict = {}
    known = [(i, entry) for i, entry in enumerate(budget.lines) if entry.mass_kg is not None]
    for index, entry in known:
        traces.update(_line_traces(prefix, index, entry, policy))
    left_out = (f"left out, mass unknown: {', '.join(budget.unknown)}",) if budget.unknown else ()
    traces["basic_dry"] = _sum_trace(
        "Basic dry mass", "m_b", budget.basic_dry_kg,
        [(f"basic mass of {e.item}", e.mass_kg, f"scenario: {e.path}" if e.path else "") for _, e in known],
        equation_id="mass.sum", trace_id=prefix + "basic_dry", notes=left_out)
    traces["growth"] = _sum_trace(
        "Growth allowance", "m_g", budget.growth_kg,
        [(f"growth allowance of {e.item}", e.margin_kg, f"trace: {prefix}line/{i}/growth_kg") for i, e in known],
        equation_id="mass.sum", trace_id=prefix + "growth", notes=left_out)
    traces["propellant"] = _sum_trace(
        "Propellant", "m_p", budget.propellant_kg,
        [(f"propellant in {name}", kg, f"scenario: {path}") for name, path, kg in budget.propellant_sources],
        equation_id="mass.sum", trace_id=prefix + "propellant")
    margin_source = ("scenario: model.mass_budget.system_margin_percent" if has_settings
                     else "computed: no model.mass_budget, so no system margin")
    traces["system_margin"] = Trace(
        "System margin", "m_sm", budget.system_margin_kg, "[kg]", "m_sm = (m_b + m_g) * p_sys / 100",
        _POLICY_REFERENCE,
        inputs=(Quantity("basic dry mass", "m_b", budget.basic_dry_kg, "[kg]", f"trace: {prefix}basic_dry"),
                Quantity("growth allowance", "m_g", budget.growth_kg, "[kg]", f"trace: {prefix}growth"),
                Quantity("system margin", "p_sys", budget.system_margin_percent, "[%]", margin_source)),
        equation_id="mass.system_margin", id=prefix + "system_margin")
    traces["launch_mass"] = Trace(
        "Launch mass", "m_L", budget.launch_mass_kg, "[kg]", "m_L = m_b + m_g + m_sm + m_p", _OWN,
        inputs=(Quantity("basic dry mass", "m_b", budget.basic_dry_kg, "[kg]", f"trace: {prefix}basic_dry"),
                Quantity("growth allowance", "m_g", budget.growth_kg, "[kg]", f"trace: {prefix}growth"),
                Quantity("system margin", "m_sm", budget.system_margin_kg, "[kg]", f"trace: {prefix}system_margin"),
                Quantity("propellant", "m_p", budget.propellant_kg, "[kg]", f"trace: {prefix}propellant")),
        notes=left_out, equation_id="mass.launch_mass", id=prefix + "launch_mass")
    if budget.mass_limit_kg is not None:
        traces["headroom"] = Trace(
            "Headroom", "H", budget.headroom_kg, "[kg]", "H = m_lim - m_L", _OWN,
            inputs=(Quantity("launch mass limit", "m_lim", budget.mass_limit_kg, "[kg]",
                             "scenario: model.mass_budget.mass_limit_kg"),
                    Quantity("launch mass", "m_L", budget.launch_mass_kg, "[kg]", f"trace: {prefix}launch_mass")),
            notes=(f"the limit's source: {budget.limit_source}",) if budget.limit_source else (),
            equation_id="mass.headroom", id=prefix + "headroom")
    return traces
