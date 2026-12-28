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
"""A preliminary re-entry casualty-risk estimate in the manner of NASA's
DAS, from the 3D model's parts (model analyses, Phase D). Labelled
"preliminary" everywhere: it is no substitute for DAS, DRAMA or SESAM.

1. **Break-up** at ``reentry.breakup_altitude_km`` (78 km: DAS 3.0 User's
   Guide, NASA/TP-2019-220300, Sec. 3.8): every part with mass becomes a
   fragment with its own mass, surface area ``S`` and material.
2. **Descent** of each fragment: planar flight over a spherical,
   non-rotating Earth with point-mass gravity, from the circular speed at
   the break-up altitude and a flight-path angle of zero, in the U.S.
   Standard Atmosphere 1976 (Basilisk's table). A convex body tumbling at
   random in Newtonian flow has an orientation-averaged drag ``q S / 4``:
   ``C_d = 1`` on its mean projected area ``S / 4`` (Cauchy).
3. **Heating**: the Sutton–Graves stagnation-point flux
   ``q_s = k sqrt(rho / R_n) V^3`` with ``k = 1.748e-4 kg^0.5/m``,
   derived from Sutton and Graves's ``K_air`` (NASA TR R-376, Table II;
   decision D-15), ``R_n`` the radius of the sphere with the same mean
   projected area. The heat absorbed is ``q_s S / 4`` (the windward
   ``cos`` law averaged over a tumbling convex body), less the
   re-radiation ``eps sigma S T^4``.
4. **Demise**: a lumped energy balance from 300 K: the fragment heats at
   ``m c_p`` to its melting temperature, then melts as it absorbs
   ``m h_f``. A fragment that lands partly melted keeps the unmelted mass.
   No emissivity at re-entry temperatures could be sourced, so each
   fragment is computed twice, with ``eps = 0`` (the most heat: demise-
   prone) and ``eps = 1`` (survival-prone); the survival-prone result is
   the one reported (decision D-14).
5. **Casualty area**: each fragment landing with more than
   ``reentry.casualty_energy_j`` (15 J: NASA-STD-8719.14B, via the DAS
   guide) adds ``(0.6 + sqrt(A_i))^2`` (Kelley, NTRS 20120002794, Eq. 1;
   0.6 m the root of a standing person's cross-section), ``A_i = S / 4``.
6. **Risk**: ``E_c = A_c rho_pop`` with the population density the user
   gives (no default, decision D-16), against ``reentry.casualty_risk_limit``
   (1:10,000, NASA-STD-8719.14B Req. 4.7-1a, via the DAS guide).

A part with no material, or a material without the thermal values
(melting temperature, heat of fusion, specific heat), cannot
demise here: it is counted as surviving whole, and said so.

Each figure carries its trace (``engine.trace``,
:attr:`ReentryEstimate.traces`; slice TR-R1b-09, decision TR-83): each
fragment's demise altitude, surviving mass, impact energy and casualty
area, in both bounds, and the two casualty areas, the risk and its
verdict. The descent itself is a numerical integration: its trace gives
the energy it found and the thresholds the fragment is judged by.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..config import materials as library
from ..config import registry
from ..constants import EARTH_EQUATORIAL_RADIUS_M, EARTH_GM_M3_S2
from ..engine.trace import Quantity, Trace, helper

SUTTON_GRAVES_K = 0.1113 / (2.0 * math.sqrt(101325.0))  # [kg^0.5/m] K_air / (2 sqrt(1 atm)), decision D-15
STEFAN_BOLTZMANN = 5.670374419e-8  # [W/(m^2 K^4)] CODATA 2018 (exact in the 2019 SI)
INITIAL_TEMPERATURE_K = 300.0  # [K] the lumped start temperature (DAS's assumption, Sec. 4.1.3)
_STEP_S = 0.05  # [s] RK4 step
_THERMAL = ("melting_temperature_k", "heat_of_fusion_j_kg", "specific_heat_j_kg_k")


@dataclass
class Fragment:
    part: str
    material: str
    mass_kg: float  # [kg]
    area_m2: float  # [m^2] surface S
    demise_altitude_km: float | None = None  # [km] None: it lands
    surviving_mass_kg: float = 0.0  # [kg]
    impact_energy_j: float = 0.0  # [J]
    casualty_area_m2: float = 0.0  # [m^2]
    note: str = ""
    # What the traces need (TR-R1b-09): the descent's result and the values it used.
    emissivity: float = field(default=1.0, compare=False)  # [-]
    absorbed_j: float = field(default=0.0, compare=False)  # [J] heat stored above 300 K when it ended
    impact_speed_m_s: float = field(default=0.0, compare=False)  # [m/s]
    thermal: dict | None = field(default=None, compare=False, repr=False)  # the material's thermal values


@dataclass
class ReentryEstimate:
    spacecraft: str
    breakup_altitude_km: float
    fragments: list = field(default_factory=list)  # list[Fragment], survival-prone (eps = 1): the reported
    demise_prone: list = field(default_factory=list)  # list[Fragment], eps = 0
    population_density_per_km2: float | None = None
    risk_limit: float = 1e-4
    notes: list = field(default_factory=list)
    label: str = "Preliminary estimate (DAS-like, simplified): not a substitute for DAS, DRAMA or SESAM."
    casualty_energy_j: float = 15.0  # [J] the energy over which a fragment counts (reentry.casualty_energy_j)
    #: How each figure was computed (module docstring), by key: ``fragment/<part>/<figure>`` (the reported,
    #: survival-prone bound) and ``demise_prone/<part>/<figure>``, each figure one of ``demise_altitude``,
    #: ``surviving_mass``, ``impact_energy`` and ``casualty_area``; ``casualty_area``,
    #: ``casualty_area_demise_prone``, and with a population density ``risk`` and ``verdict``. Each trace's id
    #: is ``reentry/<spacecraft>/<key>``.
    traces: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def casualty_area_m2(self) -> float:
        return sum(f.casualty_area_m2 for f in self.fragments)

    @property
    def casualty_area_demise_prone_m2(self) -> float:
        return sum(f.casualty_area_m2 for f in self.demise_prone)

    @property
    def risk(self) -> float | None:
        """Expected casualties ``A_c rho_pop`` (1/km^2 to 1/m^2), or None
        without a population density."""
        if self.population_density_per_km2 is None:
            return None
        return self.casualty_area_m2 * self.population_density_per_km2 * 1e-6

    @property
    def compliant(self) -> bool | None:
        return None if self.risk is None else self.risk <= self.risk_limit

    def rows(self) -> list[dict]:
        rows = []
        for survival, demise in zip(self.fragments, self.demise_prone):
            rows.append({"part": survival.part, "material": survival.material, "mass_kg": survival.mass_kg,
                         "surface_m2": survival.area_m2,
                         "demise_altitude_km": survival.demise_altitude_km,
                         "surviving_mass_kg": survival.surviving_mass_kg,
                         "impact_energy_j": survival.impact_energy_j,
                         "casualty_area_m2": survival.casualty_area_m2,
                         "demise_prone_surviving_mass_kg": demise.surviving_mass_kg,
                         "demise_prone_casualty_area_m2": demise.casualty_area_m2, "note": survival.note})
        return rows


def thermal_values(model, name: str) -> dict | None:
    """The material ``name``'s thermal values
    ``{melting_temperature_k, heat_of_fusion_j_kg, specific_heat_j_kg_k}``
    from the model's own materials or the library, or None when one is
    missing."""
    own = next((m for m in model.materials if m.name == name), None)
    if own is not None:
        values = {key: getattr(own, key) for key in _THERMAL}
    elif name in library.MATERIALS:
        entry = library.MATERIALS[name]
        values = {key: getattr(entry, key).value if getattr(entry, key) is not None else None for key in _THERMAL}
    else:
        return None
    return values if all(v is not None for v in values.values()) else None


class _Atmosphere:
    """US76 density by altitude [m] (Basilisk's table, read once)."""

    _cached = None

    def __init__(self):
        if _Atmosphere._cached is None:
            from ..engine import atmosphere_tables, kernels

            path = kernels.cached_path(atmosphere_tables.data_file("us_standard_1976"))
            altitudes, densities, _temperatures = atmosphere_tables.load("us_standard_1976", path)
            _Atmosphere._cached = (np.asarray(altitudes, float), np.log(np.asarray(densities, float)))
        self.altitudes, self.log_density = _Atmosphere._cached

    def density(self, altitude_m: float) -> float:
        return float(np.exp(np.interp(altitude_m, self.altitudes, self.log_density)))


def descend(mass_kg, area_m2, thermal, emissivity, breakup_m, atmosphere) -> tuple:
    """``(demise altitude [m] or None, surviving mass [kg], impact speed
    [m/s])`` of one fragment (module docstring)."""
    return descent(mass_kg, area_m2, thermal, emissivity, breakup_m, atmosphere)[:3]


def descent(mass_kg, area_m2, thermal, emissivity, breakup_m, atmosphere) -> tuple:
    """:func:`descend`'s result and the heat stored above 300 K when the
    descent ended [J] (its trace's input)."""
    radius = EARTH_EQUATORIAL_RADIUS_M
    mu = EARTH_GM_M3_S2
    projected = area_m2 / 4.0  # [m^2]
    nose = math.sqrt(projected / math.pi)  # [m]
    melt_t, fusion, cp = (thermal["melting_temperature_k"], thermal["heat_of_fusion_j_kg"],
                          thermal["specific_heat_j_kg_k"]) if thermal else (None, None, None)
    h, v, gamma = float(breakup_m), math.sqrt(mu / (radius + breakup_m)), 0.0  # [m], [m/s], [rad] flight-path angle
    energy = 0.0  # [J] stored above 300 K
    sensible = mass_kg * cp * (melt_t - INITIAL_TEMPERATURE_K) if thermal else math.inf  # [J]
    to_melt = mass_kg * fusion if thermal else math.inf  # [J]

    def temperature(energy):
        if not thermal:
            return INITIAL_TEMPERATURE_K
        return INITIAL_TEMPERATURE_K + min(energy, sensible) / (mass_kg * cp)

    def derivative(h, v, gamma, energy):
        r = radius + h
        g = mu / r ** 2
        rho = atmosphere.density(h)
        drag = 0.5 * rho * v * v * projected / mass_kg  # [m/s^2] C_d = 1
        heat = SUTTON_GRAVES_K * math.sqrt(rho / nose) * v ** 3 * projected  # [W]
        heat -= emissivity * STEFAN_BOLTZMANN * area_m2 * temperature(energy) ** 4
        return (v * math.sin(gamma), -drag - g * math.sin(gamma), (v / r - g / v) * math.cos(gamma),
                heat if thermal else 0.0)

    # Runge-Kutta 4 on plain numbers: a light fragment takes 70 000 steps, and arrays cost three times as long.
    half, sixth = 0.5 * _STEP_S, _STEP_S / 6.0  # [s]
    while h > 0.0:
        a1, b1, c1, d1 = derivative(h, v, gamma, energy)
        a2, b2, c2, d2 = derivative(h + half * a1, v + half * b1, gamma + half * c1, energy + half * d1)
        a3, b3, c3, d3 = derivative(h + half * a2, v + half * b2, gamma + half * c2, energy + half * d2)
        a4, b4, c4, d4 = derivative(h + _STEP_S * a3, v + _STEP_S * b3, gamma + _STEP_S * c3, energy + _STEP_S * d3)
        h = h + sixth * (a1 + 2 * a2 + 2 * a3 + a4)
        v = v + sixth * (b1 + 2 * b2 + 2 * b3 + b4)
        gamma = gamma + sixth * (c1 + 2 * c2 + 2 * c3 + c4)
        energy = max(energy + sixth * (d1 + 2 * d2 + 2 * d3 + d4), 0.0)
        if energy >= sensible + to_melt:
            return h, 0.0, 0.0, energy
    melted = min(max(energy - sensible, 0.0), to_melt)
    surviving = mass_kg * (1.0 - melted / to_melt) if thermal else mass_kg
    return None, surviving, v, energy


def _surface_areas(model, derived) -> dict:
    """Each built part's whole surface [m^2], hidden parts too (they have
    mass): the shape's true faces, or a mesh's triangles."""
    from ..model3d import shapes

    built = {p.name: p for p in derived.parts if p.mesh is not None}
    areas = {}
    for part in model.parts:
        if part.name not in built:
            continue
        if part.shape == "mesh":
            a, b, c = built[part.name].mesh.corners()
            areas[part.name] = float(0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum())
        else:
            dims = {k: float(v) for k, v in part.dimensions_m.items()}
            areas[part.name] = float(sum(face.area_m2 for face in shapes.faces(part.shape, dims, sides=part.sides)))
    return areas


def reentry_estimate(sc, base_dir=None, population_density_per_km2=None, scenario=None) -> ReentryEstimate:
    """The :class:`ReentryEstimate` of spacecraft ``sc``'s 3D model."""
    from . import common

    if sc.model is None:
        raise common.AnalysisError(f"{sc.name}: the re-entry estimate needs a 3D model (its parts and materials)")
    breakup_km = registry.value("reentry.breakup_altitude_km", scenario)
    energy_limit = registry.value("reentry.casualty_energy_j", scenario)
    estimate = ReentryEstimate(sc.name, breakup_km, population_density_per_km2=population_density_per_km2,
                               risk_limit=registry.value("reentry.casualty_risk_limit", scenario),
                               casualty_energy_j=energy_limit)
    derived, _scene = common.derived_and_scene(sc, "deployed", base_dir)
    areas = _surface_areas(sc.model, derived)
    atmosphere = _Atmosphere()
    ended: dict = {}  # a detailed satellite has many like parts: each different one falls once
    for part in sc.model.parts:
        if not part.counts_toward_mass or part.mass_kg <= 0.0 or areas.get(part.name, 0.0) <= 0.0:
            continue
        thermal = thermal_values(sc.model, part.material) if part.material else None
        note = "" if thermal else ("no material: counted as surviving whole" if not part.material else
                                   f"{part.material} has no melting temperature, heat of fusion or specific heat: "
                                   "counted as surviving whole")
        for emissivity, out in ((1.0, estimate.fragments), (0.0, estimate.demise_prone)):
            fragment = Fragment(part.name, part.material, float(part.mass_kg), areas[part.name], note=note,
                                emissivity=emissivity, thermal=thermal)
            # Without thermal values the emissivity has no part in the descent.
            like = (part.mass_kg, areas[part.name], part.material, emissivity) if thermal else \
                (part.mass_kg, areas[part.name])
            if like not in ended:
                ended[like] = descent(part.mass_kg, areas[part.name], thermal, emissivity, breakup_km * 1000.0,
                                      atmosphere)
            demise_m, surviving, speed, absorbed = ended[like]
            if demise_m is not None:
                fragment.demise_altitude_km = float(demise_m) / 1000.0
            fragment.surviving_mass_kg = surviving
            fragment.absorbed_j, fragment.impact_speed_m_s = absorbed, speed
            fragment.impact_energy_j = 0.5 * surviving * speed ** 2
            if fragment.impact_energy_j > energy_limit:
                fragment.casualty_area_m2 = (0.6 + math.sqrt(areas[part.name] / 4.0)) ** 2
            out.append(fragment)
    if population_density_per_km2 is None:
        estimate.notes.append("no population density given: the casualty area only (decision D-16)")
    estimate.notes.append("the mass of the parts as given; equipment items and propellant are not fragments")
    estimate.traces = _traces(estimate, sc)
    return estimate


# -- the traces (TR-R1b-09) -------------------------------------------------------------------------------------

_DAS = "NASA DAS 3.0 User's Guide (NASA/TP-2019-220300), simplified"
_KELLEY = "Kelley, NTRS 20120002794, Eq. 1"
_STANDARD = "NASA-STD-8719.14B Req. 4.7-1a"


def _material_source(model, name: str) -> str:
    if any(m.name == name for m in model.materials):
        return f"scenario: model.materials[{name}]"
    return f"constant: the material {name} of config/materials.py"


@helper
def _fragment_traces(prefix: str, bound: str, fragment: Fragment, estimate: ReentryEstimate, model) -> dict:
    """The four traces of one fragment in one bound."""
    key = f"{bound}/{fragment.part}/"
    which = "survival-prone, eps = 1" if bound == "fragment" else "demise-prone, eps = 0"
    part = f"model.parts[{fragment.part}]"
    mass = Quantity(f"mass of {fragment.part}", "m", fragment.mass_kg, "[kg]", f"scenario: {part}.mass_kg")
    descent_notes = (f"{which}: the descent from {estimate.breakup_altitude_km:g} km is integrated with RK4 at "
                     f"{_STEP_S:g} s steps (analyses.reentry.descent)",)
    traces = {}
    thermal = fragment.thermal
    if thermal:
        source = _material_source(model, fragment.material)
        thermal_inputs = (
            Quantity(f"specific heat of {fragment.material}", "c_p", thermal["specific_heat_j_kg_k"], "[J/(kg*K)]",
                     source),
            Quantity(f"melting temperature of {fragment.material}", "T_m", thermal["melting_temperature_k"], "[K]",
                     source),
            Quantity("start temperature", "T_0", INITIAL_TEMPERATURE_K, "[K]",
                     "constant: analyses.reentry.INITIAL_TEMPERATURE_K (DAS, Sec. 4.1.3)"),
            Quantity(f"heat of fusion of {fragment.material}", "h_f", thermal["heat_of_fusion_j_kg"], "[J/kg]", source))
        absorbed = Quantity("heat stored above T_0 when the descent ended", "E", fragment.absorbed_j, "[J]",
                            "computed: the descent (Sutton-Graves heating less re-radiation)")
    if fragment.demise_altitude_km is not None:
        traces[key + "demise_altitude"] = Trace(
            f"Demise altitude of {fragment.part} ({which})", "h_d", fragment.demise_altitude_km, "[km]",
            "h_d = the altitude where E >= m c_p (T_m - T_0) + m h_f", _DAS,
            inputs=(Quantity("altitude when the heat stored reached the threshold", "h", 1000.0 *
                             fragment.demise_altitude_km, "[m]", "computed: the descent"),
                    absorbed, mass) + thermal_inputs,
            notes=descent_notes, equation_id="reentry.demise_altitude", id=prefix + key + "demise_altitude")
        traces[key + "surviving_mass"] = Trace(
            f"Surviving mass of {fragment.part} ({which})", "m_s", fragment.surviving_mass_kg, "[kg]",
            "m_s = 0: the fragment demised", _DAS,
            inputs=(Quantity("demise altitude", "h_d", fragment.demise_altitude_km, "[km]",
                             f"trace: {prefix}{key}demise_altitude"),),
            equation_id="reentry.demised", id=prefix + key + "surviving_mass")
    elif thermal:
        traces[key + "surviving_mass"] = Trace(
            f"Surviving mass of {fragment.part} ({which})", "m_s", fragment.surviving_mass_kg, "[kg]",
            "m_s = m (1 - min(max(E - m c_p (T_m - T_0), 0), m h_f) / (m h_f))", _DAS,
            inputs=(mass, absorbed) + thermal_inputs, notes=descent_notes,
            equation_id="reentry.surviving_mass", id=prefix + key + "surviving_mass")
    else:
        traces[key + "surviving_mass"] = Trace(
            f"Surviving mass of {fragment.part} ({which})", "m_s", fragment.surviving_mass_kg, "[kg]",
            "m_s = m: no thermal values, so no demise", _DAS, inputs=(mass,), notes=(fragment.note,),
            equation_id="reentry.no_demise", id=prefix + key + "surviving_mass")
    traces[key + "impact_energy"] = Trace(
        f"Impact energy of {fragment.part} ({which})", "E_i", fragment.impact_energy_j, "[J]", "E_i = m_s v^2 / 2",
        _DAS,
        inputs=(Quantity("surviving mass", "m_s", fragment.surviving_mass_kg, "[kg]",
                         f"trace: {prefix}{key}surviving_mass"),
                Quantity("impact speed", "v", fragment.impact_speed_m_s, "[m/s]", "computed: the descent")),
        equation_id="reentry.impact_energy", id=prefix + key + "impact_energy")
    counts = fragment.impact_energy_j > estimate.casualty_energy_j
    traces[key + "casualty_area"] = Trace(
        f"Casualty area of {fragment.part} ({which})", "A_c", fragment.casualty_area_m2, "[m^2]",
        "A_c = (0.6 + sqrt(S / 4))^2 when E_i > E_lim, else 0", _KELLEY,
        inputs=(Quantity(f"surface of {fragment.part}", "S", fragment.area_m2, "[m^2]",
                         f"computed: the faces of {part}"),
                Quantity("impact energy", "E_i", fragment.impact_energy_j, "[J]", f"trace: {prefix}{key}impact_energy"),
                Quantity("energy over which a fragment counts", "E_lim", estimate.casualty_energy_j, "[J]",
                         "parameter: reentry.casualty_energy_j")),
        notes=("0.6 m: the root of a standing person's cross-section",) if counts else
              ("the impact energy is not over the limit: no casualty area",),
        equation_id="reentry.casualty_area", id=prefix + key + "casualty_area")
    return traces


@helper
def _total_trace(prefix: str, key: str, quantity: str, fragments: list, bound: str) -> Trace:
    return Trace(quantity, "A_c", sum(f.casualty_area_m2 for f in fragments), "[m^2]", "A_c = sum of A_c,i", _DAS,
                 inputs=tuple(Quantity(f"casualty area of {f.part}", f"A_{i + 1}", f.casualty_area_m2, "[m^2]",
                                       f"trace: {prefix}{bound}/{f.part}/casualty_area")
                              for i, f in enumerate(fragments)),
                 equation_id="reentry.total_area", id=prefix + key)


def _traces(estimate: ReentryEstimate, sc) -> dict:
    """Every figure's trace (:attr:`ReentryEstimate.traces`)."""
    prefix = f"reentry/{estimate.spacecraft}/"
    traces = {}
    for bound, fragments in (("fragment", estimate.fragments), ("demise_prone", estimate.demise_prone)):
        for fragment in fragments:
            traces.update(_fragment_traces(prefix, bound, fragment, estimate, sc.model))
    traces["casualty_area"] = _total_trace(prefix, "casualty_area", "Casualty area, survival-prone bound",
                                           estimate.fragments, "fragment")
    traces["casualty_area_demise_prone"] = _total_trace(prefix, "casualty_area_demise_prone",
                                                        "Casualty area, demise-prone", estimate.demise_prone,
                                                        "demise_prone")
    if estimate.risk is not None:
        traces["risk"] = Trace(
            "Casualty risk", "E_c", estimate.risk, "[-]", "E_c = A_c rho_pop 1e-6", _DAS,
            inputs=(Quantity("casualty area, survival-prone bound", "A_c", estimate.casualty_area_m2, "[m^2]",
                             f"trace: {prefix}casualty_area"),
                    Quantity("population density", "rho_pop", estimate.population_density_per_km2, "[1/km^2]",
                             "option: the page's population density")),
            notes=("1e-6: per square kilometre to per square metre",), equation_id="reentry.risk",
            id=prefix + "risk")
        traces["verdict"] = Trace(
            "Casualty risk against the limit", "status", "within" if estimate.compliant else "over", "[-]",
            "within when E_c <= E_lim", _STANDARD,
            inputs=(Quantity("casualty risk", "E_c", estimate.risk, "[-]", f"trace: {prefix}risk"),
                    Quantity("limit", "E_lim", estimate.risk_limit, "[-]", "parameter: reentry.casualty_risk_limit")),
            equation_id="reentry.verdict", id=prefix + "verdict")
    return traces
