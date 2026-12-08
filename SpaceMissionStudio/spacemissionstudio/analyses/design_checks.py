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
"""Design checks: the static checks of the 3D model in one report, and
their findings.

- field-of-view obstruction of every mounted viewing item
  (:mod:`.fov`), deployed and stowed;
- the thrusters' torque arms and authority, with the centre-of-mass drift
  from the beginning to the end of life, and plume impingement as
  geometry (:mod:`.thrusters`);
- the mass budget with maturity margins (:mod:`.mass_budget`);
- launcher compatibility of the stowed configuration (:mod:`.launcher`).

A finding is raised for a part in a field of view or a plume cone (any
sampled ray that meets a part is a real blockage: a sampling error can
only under-read it), for a launch mass over the mass limit, a part outside
the launcher's envelope, and a centre of mass beyond a launcher limit. The
limits are the user's, with their source: no limit is assumed.

Each figure the page shows carries its trace (``engine.trace``,
:attr:`DesignReport.traces`, the pattern of ``analyses.mass_budget``; slice
TR-R1b-07, decision TR-80): the blocked share of each cone and its standard
error, each part's share, the centres of mass, each thruster's torque and
arm change, the matrix's rank, each protrusion, the faceting error and the
launcher's mass and centre of mass. The mass budget's own traces
(``MassBudget.traces``) are in it under ``mass/``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field

import numpy as np

from ..engine.findings import Finding
from ..engine.trace import Quantity, Trace, helper
from . import common
from . import fov as fov_module
from . import launcher as launcher_module
from . import mass_budget as mass_module
from . import thrusters as thruster_module


@dataclass
class DesignReport:
    spacecraft: str
    samples: int = common.DEFAULT_SAMPLES  # rays per cone used
    fov: fov_module.FovReport | None = None
    authority: thruster_module.ThrusterAuthority | None = None
    plumes: list = field(default_factory=list)  # list[PlumeImpingement]
    plume_skipped: list = field(default_factory=list)
    mass: mass_module.MassBudget | None = None
    launcher: launcher_module.LauncherCheck | None = None
    #: How each figure was computed (module docstring), by key: ``fov/<item>/<configuration>/blocked``,
    #: ``.../standard_error``, ``.../part/<part>``; ``plume/<thruster>/...`` the same; ``thrusters/com_bol``,
    #: ``thrusters/com_eol``, ``thrusters/rank_bol``, ``thrusters/rank_eol``, ``thruster/<name>/torque_bol``,
    #: ``.../torque_eol``, ``.../arm_change``; ``launcher/part/<part>/outside``, ``launcher/parts_outside``,
    #: ``launcher/faceting_error``, ``launcher/mass``, ``launcher/com_height``, ``launcher/com_lateral``; and
    #: ``mass/<key>`` for each of :attr:`MassBudget.traces`. Each trace's id is ``design/<spacecraft>/<key>``
    #: (the mass budget's keep theirs, ``mass/<spacecraft>/<key>``).
    traces: dict = field(default_factory=dict, compare=False, repr=False)

    def findings(self) -> list[Finding]:
        """The report's findings, as the Problems panel lists them."""
        found: list[Finding] = []
        name = self.spacecraft
        for o in self.fov.obstructions if self.fov is not None else []:
            if o.blocked_fraction > 0.0:
                parts = ", ".join(f"{p} {100.0 * f:.1f} %" for p, f in o.by_part.items())
                found.append(Finding(f"{name}: {o.item}'s field of view ({o.configuration}) is "
                                     f"{100.0 * o.blocked_fraction:.1f} % blocked by {parts}",
                                     "design.fov_obstructed",
                                     actual=f"{100.0 * o.blocked_fraction:.1f} % +- {100.0 * o.standard_error:.1f} % "
                                            f"of the field of view ({o.samples} rays)", limit="0 %"))
        for p in self.plumes:
            if p.blocked_fraction > 0.0:
                parts = ", ".join(f"{q} {100.0 * f:.1f} %" for q, f in p.by_part.items())
                found.append(Finding(f"{name}: thruster {p.thruster}'s plume cone ({p.half_angle_deg:g} deg "
                                     f"half-angle) meets {parts}", "design.plume_impingement",
                                     actual=f"{100.0 * p.blocked_fraction:.1f} % of the cone ({p.samples} rays)",
                                     limit="0 %"))
        if self.mass is not None and self.mass.headroom_kg is not None and self.mass.headroom_kg < 0.0:
            source = f" ({self.mass.limit_source})" if self.mass.limit_source else ""
            found.append(Finding(f"{name}: launch mass with margins {self.mass.launch_mass_kg:.1f} kg is over the "
                                 f"mass limit {self.mass.mass_limit_kg:g} kg{source}", "design.mass_over_limit",
                                 actual=f"{self.mass.launch_mass_kg:.1f} kg",
                                 limit=f"{self.mass.mass_limit_kg:g} kg"))
        if self.launcher is not None:
            check = self.launcher
            for p in check.protrusions:
                found.append(Finding(f"{name}: {p.part} is {1000.0 * p.distance_m:.0f} mm outside the launcher "
                                     f"envelope ({check.envelope}, {p.where}, {check.configuration})",
                                     "design.envelope_protrusion", actual=f"{1000.0 * p.distance_m:.0f} mm outside",
                                     limit="inside the envelope"))
            for problem in check.limit_problems():
                found.append(Finding(f"{name}: launcher ({check.envelope}): {problem}", "design.launcher_limit",
                                     actual=problem.split(" is over")[0], limit=check.envelope))
        return found


def design_checks(sc, samples: int | None = None, base_dir=None) -> DesignReport:
    """:class:`DesignReport` of spacecraft ``sc``."""
    report = DesignReport(sc.name, common.samples_for(sc, samples))
    report.mass = mass_module.mass_budget(sc)
    authority = thruster_module.thruster_authority(sc)
    report.authority = authority if authority.columns else None
    if sc.model is not None:
        report.fov = fov_module.fov_obstruction(sc, samples=samples, base_dir=base_dir)
        report.plumes, report.plume_skipped = thruster_module.plume_impingement(sc, samples, base_dir)
        report.launcher = launcher_module.launcher_check(sc, base_dir)
    report.traces = _traces(report, sc)
    return report


# The findings of each spacecraft as last checked: the editor checks the scenario at every edit
# (engine.scenario_checks), and an edit elsewhere must not cast the rays again.
_FINDINGS: dict = {}  # (spacecraft hash, base_dir) -> list[Finding]
_MAX_FINDINGS = 32


def _spacecraft_key(sc, base_dir) -> tuple:
    text = json.dumps(asdict(sc), sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest(), str(base_dir)


def design_findings(scenario, base_dir=None) -> list[Finding]:
    """Every spacecraft's design findings (none for a spacecraft without a
    3D model, mounts, mass limit or launcher), remembered per spacecraft
    content until it changes."""
    found: list[Finding] = []
    for sc in scenario.spacecraft:
        if sc.model is None:
            continue
        key = _spacecraft_key(sc, base_dir)
        if key not in _FINDINGS:
            if len(_FINDINGS) >= _MAX_FINDINGS:
                _FINDINGS.pop(next(iter(_FINDINGS)))
            _FINDINGS[key] = design_checks(sc, base_dir=base_dir).findings()
        found += _FINDINGS[key]
    return found


# -- the traces (TR-R1b-07) -------------------------------------------------------------------------------------

_OWN = "SpaceMissionStudio's own"
_RAYS = "ray casting against the model's parts (model3d.raycast), a cone sampled uniformly in solid angle"
_AXES = ("x", "y", "z")


def vector_text(vector) -> str:
    """A vector as a trace's value: its components, six significant figures."""
    return " ".join(f"{float(v):.6g}" for v in vector)


@helper
def _components(name: str, symbol: str, vector, unit: str, source: str) -> tuple:
    """A vector's components as three inputs ``<symbol>_x`` and so on."""
    return tuple(Quantity(f"{name}, {axis}", f"{symbol}_{axis}", float(value), unit, source)
                 for axis, value in zip(_AXES, vector))


def _samples_source(sc) -> str:
    return ("scenario: model_analyses.samples" if sc.model_analyses is not None
            else f"computed: the default, {common.DEFAULT_SAMPLES} rays (no model_analyses section)")


@helper
def _cone_traces(prefix: str, what: str, fraction: float, by_part: dict, samples: int, inputs: tuple,
                 samples_source: str) -> dict:
    """The blocked share of a cone, its standard error and each part's
    share, in percent, from the count of rays."""
    hits = int(round(fraction * samples))
    rays = Quantity("rays cast", "n", samples, "[-]", samples_source)
    traces = {"blocked": Trace(
        f"Blocked share of {what}", "B", 100.0 * fraction, "[%]", "B = 100 n_b / n", _RAYS,
        inputs=(Quantity("rays that meet a part", "n_b", hits, "[-]", "computed: ray casting"), rays) + inputs,
        notes=("the part the item is mounted on is left out",), equation_id="design.blocked_share",
        id=prefix + "blocked")}
    traces["standard_error"] = Trace(
        f"Standard error of the blocked share of {what}", "sigma", 100.0 * ((fraction * (1.0 - fraction) / samples)
                                                                           ** 0.5),
        "[%]", "sigma = 100 sqrt(b (1 - b) / n)", "the binomial standard error",
        inputs=(Quantity("blocked fraction", "b", fraction, "[-]", f"trace: {prefix}blocked"), rays),
        equation_id="design.standard_error", id=prefix + "standard_error")
    for part, share in by_part.items():
        traces[f"part/{part}"] = Trace(
            f"Share of {what} that {part} blocks", "B_k", 100.0 * share, "[%]", "B_k = 100 n_k / n", _RAYS,
            inputs=(Quantity(f"rays that meet {part} first", "n_k", int(round(share * samples)), "[-]",
                             "computed: ray casting"), rays),
            equation_id="design.part_share", id=f"{prefix}part/{part}")
    return traces


def _fov_traces(report: DesignReport, sc, prefix: str) -> dict:
    traces = {}
    for o in report.fov.obstructions if report.fov is not None else []:
        key = f"fov/{o.item}/{o.configuration}/"
        record = f"scenario: {o.path}" if o.path else ""
        inputs = (Quantity("field of view, full cone", "FOV", o.field_of_view_deg, "[deg]", record),
                  Quantity("configuration", "cfg", o.configuration, "[-]",
                           "computed: deployed, and stowed when the model has stowed poses"))
        found = _cone_traces(prefix + key, f"{o.item}'s field of view ({o.configuration})", o.blocked_fraction,
                             o.by_part, o.samples, inputs, _samples_source(sc))
        traces.update({key + name: trace for name, trace in found.items()})
    for p in report.plumes:
        key = f"plume/{p.thruster}/"
        inputs = (Quantity("plume half-angle", "theta", p.half_angle_deg, "[deg]",
                           f"scenario: {p.path}" if p.path else ""),)
        found = _cone_traces(prefix + key, f"thruster {p.thruster}'s plume cone", p.blocked_fraction, p.by_part,
                             p.samples, inputs, _samples_source(sc))
        traces.update({key + name: trace for name, trace in found.items()})
    return traces


def _rank_trace(prefix: str, which: str, matrix) -> Trace:
    values = np.linalg.svd(matrix, compute_uv=False) if matrix.size else np.zeros(0)
    tolerance = float(values.max() * max(matrix.shape) * np.finfo(float).eps) if values.size else 0.0
    life = "beginning" if which == "bol" else "end"
    return Trace(
        f"Rank of the thrusters' force and torque matrix, {life} of life", "r", int(np.sum(values > tolerance)),
        "[-]", "r = number of singular values over the tolerance", "numpy.linalg.matrix_rank (SVD)",
        inputs=(Quantity("thrusters (columns)", "N", int(matrix.shape[1]), "[-]", "computed: thrusters with a "
                         "position and a direction"),
                Quantity("tolerance", "tol", tolerance, "[-]", "computed: s_max * max(6, N) * machine epsilon")),
        intermediates=tuple(Quantity(f"singular value {k + 1}", f"s_{k + 1}", float(v), "[-]", "computed: SVD")
                            for k, v in enumerate(values)),
        notes=("6 is full authority: every force and torque direction",),
        equation_id="design.rank", id=f"{prefix}thrusters/rank_{which}")


def _thruster_traces(report: DesignReport, sc, prefix: str) -> dict:
    authority = report.authority
    if authority is None:
        return {}
    traces = {}
    m_dry, c_dry = float(sc.dry_mass_kg), np.asarray(sc.center_of_mass_b_m, dtype=float)
    if authority.propellant_kg > 0.0:
        tank = np.asarray(sc.fuel_tank.tank_position_b_m, dtype=float)
        traces["thrusters/com_bol"] = Trace(
            "Centre of mass, beginning of life (fuel tank full)", "c_bol", vector_text(authority.com_bol_b_m),
            "[m]", "c_bol = (m_dry c_dry + m_p r_tank) / (m_dry + m_p)", _OWN,
            inputs=(Quantity("dry mass", "m_dry", m_dry, "[kg]", "scenario: dry_mass_kg"),
                    *_components("dry centre of mass", "c_dry", c_dry, "[m]", "scenario: center_of_mass_b_m"),
                    Quantity("propellant in the fuel tank", "m_p", authority.propellant_kg, "[kg]",
                             "scenario: fuel_tank.propellant_mass_kg"),
                    *_components("tank position", "r_tank", tank, "[m]", "scenario: fuel_tank.tank_position_b_m")),
            intermediates=_components("centre of mass", "c", authority.com_bol_b_m, "[m]", "computed"),
            equation_id="design.com_full", id=prefix + "thrusters/com_bol")
    else:
        traces["thrusters/com_bol"] = Trace(
            "Centre of mass, beginning of life", "c_bol", vector_text(authority.com_bol_b_m), "[m]", "c_bol = c_dry",
            _OWN, inputs=_components("dry centre of mass", "c_dry", c_dry, "[m]", "scenario: center_of_mass_b_m"),
            intermediates=_components("centre of mass", "c", authority.com_bol_b_m, "[m]", "computed"),
            notes=("no fuel tank with propellant: the centre of mass does not move",),
            equation_id="design.com_empty", id=prefix + "thrusters/com_bol")
    traces["thrusters/com_eol"] = Trace(
        "Centre of mass, end of life (fuel tank empty)", "c_eol", vector_text(authority.com_eol_b_m), "[m]",
        "c_eol = c_dry", _OWN,
        inputs=_components("dry centre of mass", "c_dry", c_dry, "[m]", "scenario: center_of_mass_b_m"),
        intermediates=_components("centre of mass", "c", authority.com_eol_b_m, "[m]", "computed"),
        notes=("station-keeping and constant-thrust propellant have no position: they move nothing here",),
        equation_id="design.com_empty", id=prefix + "thrusters/com_eol")
    for k, column in enumerate(authority.columns):
        record = f"scenario: {column.path}" if column.path else ""
        for which, arm, matrix in (("bol", column.arm_bol_m, authority.matrix_bol),
                                   ("eol", column.arm_eol_m, authority.matrix_eol)):
            life = "beginning" if which == "bol" else "end"
            key = f"thruster/{column.name}/torque_{which}"
            traces[key] = Trace(
                f"Torque of {column.name} at full thrust, {life} of life", "tau", vector_text(matrix[3:, k]),
                "[N*m]", "tau = F (r - c) x t", _OWN,
                inputs=(Quantity("thrust", "F", column.thrust_n, "[N]", column.thrust_source),
                        *_components("force direction on the spacecraft", "t", column.direction_b, "[-]", record),
                        *_components("thruster position", "r", column.position_b_m, "[m]", record),
                        *_components(f"centre of mass, {life} of life", "c", column.position_b_m - arm, "[m]",
                                     f"trace: {prefix}thrusters/com_{which}")),
                intermediates=(*_components("torque arm", "a", arm, "[m]", "computed: r - c"),
                               *_components("torque", "tau", matrix[3:, k], "[N*m]", "computed")),
                equation_id="design.torque", id=prefix + key)
        key = f"thruster/{column.name}/arm_change"
        traces[key] = Trace(
            f"Movement of {column.name}'s torque arm from the beginning to the end of life", "d",
            1000.0 * float(np.linalg.norm(column.arm_eol_m - column.arm_bol_m)), "[mm]", "d = 1000 |a_eol - a_bol|",
            _OWN,
            inputs=(*_components("arm, beginning of life", "a_bol", column.arm_bol_m, "[m]",
                                 f"trace: {prefix}thruster/{column.name}/torque_bol"),
                    *_components("arm, end of life", "a_eol", column.arm_eol_m, "[m]",
                                 f"trace: {prefix}thruster/{column.name}/torque_eol")),
            equation_id="design.arm_change", id=prefix + key)
    traces["thrusters/rank_bol"] = _rank_trace(prefix, "bol", authority.matrix_bol)
    traces["thrusters/rank_eol"] = _rank_trace(prefix, "eol", authority.matrix_eol)
    return traces


#: What the envelope's limit is, by ``Protrusion.where``, for a trace's inputs.
_MEASURES = {"below the separation plane": ("depth below the separation plane", "the plane itself"),
             "top": ("height above the separation plane", "the envelope's height"),
             "radius": ("distance from the axis (outside the profile's heights: the height)",
                        "the envelope's radius there (or the profile's end)"),
             "width": ("distance along the width axis", "half the envelope's width"),
             "depth": ("distance along the depth axis", "half the envelope's depth")}


def _launcher_traces(report: DesignReport, sc, prefix: str) -> dict:
    check = report.launcher
    if check is None:
        return {}
    traces = {}
    envelope = ("scenario: model.launcher" if check.envelope == "custom"
                else f"constant: the envelope {check.envelope} of config/envelopes.py ({check.source})")
    for p in check.protrusions:
        measured, limit = _MEASURES.get(p.where, ("the coordinate", "the limit"))
        key = f"launcher/part/{p.part}/outside"
        traces[key] = Trace(
            f"Distance of {p.part} outside the launcher envelope ({p.where})", "d", 1000.0 * p.distance_m, "[mm]",
            "d = 1000 (x - x_lim)", _OWN,
            inputs=(Quantity(f"{measured}, the part's farthest vertex", "x", p.measured_m, "[m]",
                             f"computed: the vertices of model.parts[{p.part}], {check.configuration}"),
                    Quantity(limit, "x_lim", p.allowed_m, "[m]", envelope)),
            notes=(f"envelope {check.envelope}, {check.shape}",), equation_id="design.protrusion", id=prefix + key)
    traces["launcher/parts_outside"] = Trace(
        "Parts outside the launcher envelope", "N", len(check.protrusions), "[-]", "N = number of parts with d > 0",
        _OWN, inputs=tuple(Quantity(f"distance of {p.part} outside", f"d_{i + 1}", 1000.0 * p.distance_m, "[mm]",
                                    f"trace: {prefix}launcher/part/{p.part}/outside")
                           for i, p in enumerate(check.protrusions)),
        equation_id="design.count", id=prefix + "launcher/parts_outside")
    segments = launcher_module.CHECK_SEGMENTS
    traces["launcher/faceting_error"] = Trace(
        "Largest faceting error of the envelope check", "e", 1000.0 * check.largest_faceting_error_m, "[mm]",
        "e = 1000 r (1 - cos(pi / n))", _OWN,
        inputs=(Quantity(f"radius of {check.faceting_part}" if check.faceting_part else "radius (no curved part)",
                         "r", check.faceting_radius_m, "[m]",
                         f"scenario: model.parts[{check.faceting_part}].dimensions_m" if check.faceting_part else
                         "computed: no curved part"),
                Quantity("sides of a curved part for this check", "n", segments, "[-]",
                         "constant: analyses.launcher.CHECK_SEGMENTS")),
        notes=("the largest protrusion can be under-read by at most this much",),
        equation_id="design.faceting_error", id=prefix + "launcher/faceting_error")
    if check.mass_kg is not None:
        traces["launcher/mass"] = Trace(
            "Launch mass checked against the launcher", "m", check.mass_kg, "[kg]", "m = m_stowed + m_p", _OWN,
            inputs=(Quantity("the stowed parts' computed mass", "m_stowed", check.stowed_mass_kg, "[kg]",
                             "computed: the model's mass properties"),
                    Quantity("propellant", "m_p", check.propellant_kg, "[kg]",
                             f"trace: mass/{report.spacecraft}/propellant")),
            equation_id="design.launcher_mass", id=prefix + "launcher/mass")
        frame = (*_components("centre of mass", "c", check.com_b_m, "[m]",
                              "computed: the stowed parts' mass properties"),
                 *_components("separation plane origin", "o", check.origin_b_m, "[m]",
                              "scenario: model.launcher.origin_b_m"),
                 *_components("envelope axis, unit", "u", check.axis_b, "[-]", "scenario: model.launcher.axis_b"))
        traces["launcher/com_height"] = Trace(
            "Centre of mass above the separation plane", "h", check.com_height_m, "[m]", "h = (c - o) . u", _OWN,
            inputs=frame, notes=("the propellant sits at the dry centre of mass",),
            equation_id="design.com_height", id=prefix + "launcher/com_height")
        traces["launcher/com_lateral"] = Trace(
            "Centre of mass off the envelope axis", "rho", check.com_lateral_m, "[m]",
            "rho = |(c - o) - u ((c - o) . u)|", _OWN, inputs=frame,
            equation_id="design.com_lateral", id=prefix + "launcher/com_lateral")
    return traces


def _traces(report: DesignReport, sc) -> dict:
    """Every figure's trace (:attr:`DesignReport.traces`)."""
    prefix = f"design/{report.spacecraft}/"
    traces = {}
    traces.update(_fov_traces(report, sc, prefix))
    traces.update(_thruster_traces(report, sc, prefix))
    traces.update(_launcher_traces(report, sc, prefix))
    if report.mass is not None:
        traces.update({f"mass/{key}": trace for key, trace in report.mass.traces.items()})
    return traces
