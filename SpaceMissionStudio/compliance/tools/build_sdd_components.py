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
"""Generate ``compliance/docs/SDD_components.md``, the SDD's component
descriptions (ECSS-E-ST-40C F.2.1<5.3>, <5.4>, <6>; remediation R14).

For every module of the ``spacemissionstudio`` package it lists, read from
the source with :mod:`ast` (nothing is imported):

* identifier (the dotted module path: hierarchical, parent first);
* type (Python module; its public classes and functions are its
  subordinates);
* purpose (the docstring's first sentence) and the SRS requirements it
  implements (from :data:`SRS_TO_COMPONENTS`);
* dependencies: the package modules it imports, and the third-party
  packages;
* size in lines.

It also writes the forward (requirement -> components) and backward
(component -> requirements) traceability. The build fails if the map names a
module that does not exist or an SRS requirement that ``SRS.md`` does not
define, or if an SRS requirement that is not retired is not mapped. Usage::

    python compliance/tools/build_sdd_components.py            # write it
    python compliance/tools/build_sdd_components.py --check    # compare only

The line counts change with nearly every pull request, so pull requests do
not commit the file: the release regenerates it (``packaging/records.py``,
decision REC-4) and the release check runs ``--check``. The checks above
(the map against the modules and the SRS) run in both modes, on every pull
request.
"""

from __future__ import annotations

import ast
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT.parent / "spacemissionstudio"

#: SRS requirement -> the package modules that implement it (paths relative
#: to the package, without ``.py``). Kept by hand; checked by :func:`build`.
SRS_TO_COMPONENTS = {
    "SRS-F-01": ["schema/scenario", "schema/migrations", "schema/validation"],
    "SRS-F-02": ["schema/scenario", "engine/tle", "engine/service"],
    "SRS-F-03": ["engine/service", "engine/gravity_field", "engine/long_run", "engine/environment_models",
                 "engine/facets"],
    "SRS-F-04": ["engine/planet_rotation", "engine/geodetic_atmosphere", "engine/geodesy", "engine/step_modules",
                 "engine/native_modules"],
    "SRS-F-05": ["engine/spaceweather", "engine/service"],
    "SRS-F-06": ["engine/earth_orientation", "engine/service"],
    "SRS-F-07": ["engine/time_system", "engine/results"],
    "SRS-F-08": ["engine/geodesy", "engine/service", "engine/scenario_checks"],
    "SRS-F-09": ["engine/fsw", "engine/device_catalog", "engine/service", "schema/flight_software",
                 "engine/fsw_chain", "engine/mode_manager", "gui/flight_software_editor"],
    "SRS-F-10": ["engine/orbit_maintenance", "engine/formation_control", "engine/geo_station_keeping",
                 "engine/formation", "engine/propellant_bookkeeping"],
    "SRS-F-11": ["schema/command", "engine/mission_engine"],
    "SRS-F-12": ["engine/results", "engine/series_names", "engine/frames"],
    "SRS-F-13": ["engine/lifetime", "engine/propellant_budget", "engine/monte_carlo", "engine/link_budget",
                 "engine/constellation", "engine/formation", "engine/orbit_design", "gui/monte_carlo_process",
                 "engine/monte_carlo_results", "engine/monte_carlo_requirements", "engine/monte_carlo_statistics",
                 "engine/monte_carlo_report"],
    "SRS-F-14": ["engine/ccsds_odm", "engine/tle", "ccsds_files", "gui/ccsds_dialogs"],
    "SRS-F-15": ["gui/main_window", "gui/scenario_editor", "gui/results_widget", "gui/mission_dashboard_widget",
                 "gui/mission_output_widget", "gui/data_panel_widget", "gui/help_dialog", "gui/scenario_explainer_widget",
                 "gui/event_timeline_widget", "gui/time_cursor", "engine/events", "gui/command_palette",
                 "gui/undo_history", "gui/run_history", "engine/scenario_diff",
                 "gui/spacecraft_editor", "gui/orbit_ic_widget", "gui/sensor_actuator_editor", "gui/facet_editor",
                 "gui/ground_station_editor", "gui/propagation_setup_dialog", "gui/monte_carlo_editor",
                 "gui/budget_widget", "gui/lifetime_widget", "gui/constellation_dialog",
                 "gui/phasing_formation_dialog", "gui/satellite_gallery_dialog", "gui/app",
                 "gui/webengine_setup", "gui/json_view", "gui/code_editor", "gui/json_positions",
                 "gui/json_assist", "schema/fields", "gui/json_refactor", "gui/breakout"],
    "SRS-F-16": ["engine/scene3d", "engine/live_view", "engine/live_readings", "gui/mission_view_widget", "gui/breakout", "gui/live_scene",
                 "gui/ground_map_widget", "gui/ground_map_cameras", "gui/ground_map_paths", "engine/footprint",
                 "gui/ground_map_targets", "gui/map_targets", "gui/target_watch", "gui/target_panel", "analyses/target_views"],
    "SRS-F-17": ["dependencies", "engine/service", "output_provenance"],
    "SRS-F-18": ["fsw_export/catalog", "fsw_export/sources", "fsw_export/cdecl", "fsw_export/model",
                 "fsw_export/capture", "fsw_export/generate", "fsw_export/documents", "fsw_export/digest",
                 "fsw_export/records", "fsw_export/traceability", "gui/fsw_workbench_widget", "engine/service"],
    "SRS-F-19": ["sil/contract", "sil/transport", "sil/session", "sil/report", "sil/runner", "sil/bridge", "sil/native",
                 "sil/process", "sil/batch", "sil/commands", "sil/telemetry_link", "fsw_export/capture", "gui/sil_others", "gui/sil_messages",
                 "fil/compilers", "fil/recipe", "gui/build_commands_dialog", "gui/sil_dialog", "gui/sil_comparison_widget", "gui/fsw_workbench_widget", "gui/run_worker",
                 "engine/service"],
    "SRS-F-20": ["model3d/geometry", "model3d/shapes", "model3d/mass_properties", "model3d/obj_io",
                 "model3d/surfaces", "model3d/model", "model3d/mass_import", "engine/service",
                 "engine/scenario_checks", "schema/scenario", "cli", "gui/model_editor_dialog",
                 "gui/model_view_widget", "gui/spacecraft_editor"],
    "SRS-F-21": ["engine/roe", "engine/roe_formation", "engine/service", "engine/events", "engine/scenario_explainer",
                 "schema/scenario", "cli", "gui/roe_formation_editor", "gui/roe_formation_dialog",
                 "gui/roe_diagram_widget", "gui/spacecraft_editor"],
    "SRS-F-22": ["engine/opnav", "engine/optical_navigation", "engine/service", "engine/scenario_explainer",
                 "schema/scenario", "gui/spacecraft_editor", "plot_categories"],
    "SRS-F-23": ["engine/small_bodies", "engine/polyhedron", "engine/landmarks", "engine/landmark_navigation",
                 "engine/service", "engine/planet_rotation", "engine/scenario_explainer", "engine/scenario_checks",
                 "engine/reference_data", "schema/scenario", "cli", "gui/spacecraft_editor",
                 "gui/propagation_setup_dialog", "gui/data_panel_widget", "plot_categories"],
    "SRS-F-24": ["engine/fsw", "engine/service", "engine/kernels", "engine/series_names", "schema/scenario",
                 "gui/propagation_setup_dialog", "plot_categories"],
    "SRS-F-25": ["model3d/raycast", "model3d/equipment", "model3d/model", "model3d/surfaces", "config/materials",
                 "config/envelopes", "schema/scenario", "schema/references", "analyses/common", "analyses/fov",
                 "analyses/thrusters", "analyses/mass_budget", "analyses/launcher", "analyses/design_checks",
                 "analyses/records", "engine/findings", "engine/scenario_checks", "cli", "api",
                 "gui/design_checks_widget", "gui/model_analyses_editor", "gui/spacecraft_editor"],
    "SRS-F-26": ["engine/disturbance_recorder", "engine/service", "engine/series_names", "engine/events",
                 "analyses/disturbances", "analyses/run_geometry", "analyses/blinding", "analyses/shading",
                 "analyses/exposure", "analyses/brightness", "analyses/run_analyses", "analyses/records",
                 "config/parameters", "cli", "api", "gui/model_analyses_widget", "gui/event_timeline_widget"],
    "SRS-F-27": ["analyses/reentry", "analyses/records", "config/materials", "config/parameters", "cli", "api",
                 "gui/reentry_section", "gui/lifetime_widget"],
    "SRS-F-28": ["idm/archive", "idm/values", "idm/graph", "idm/frames", "idm/shapes", "idm/model", "idm_import",
                 "idm_devices", "idm/power", "idm/properties", "idm_properties", "model3d/origin",
                 "schema/scenario", "engine/findings", "engine/scenario_checks", "cli", "gui/model_editor_dialog",
                 "gui/idm_import_dialog", "gui/spacecraft_editor"],
    "SRS-F-29": ["schema/thermal", "schema/scenario", "schema/references", "thermal/geometry", "thermal/library",
                 "thermal/conductors", "thermal/generate", "thermal/albedo", "thermal/environment", "thermal/network",
                 "thermal/solver", "thermal/cases", "thermal/checks", "thermal/results", "thermal/analysis",
                 "thermal/records", "thermal/plots", "engine/findings", "engine/events", "engine/scenario_checks",
                 "engine/service", "cli", "api", "gui/thermal_editor", "gui/record_table", "gui/thermal_widget",
                 "gui/spacecraft_editor",
                 "gui/event_timeline_widget", "gui/svg_plot", "gui/mission_view_widget", "engine/scene3d"],
    "SRS-F-30": ["schema/operations", "schema/scenario", "schema/references", "operations/timebase",
                 "operations/geometry", "operations/targets", "operations/opportunities", "operations/new_target", "operations/attitude",
                 "operations/resources", "operations/plan", "operations/scheduler", "operations/analysis",
                 "operations/execution", "operations/verify", "operations/exports", "operations/whatif",
                 "operations/robustness", "engine/ccsds_adm", "engine/data_handling", "engine/service",
                 "engine/series_names", "engine/monte_carlo_results", "engine/events", "cli", "api",
                 "gui/plan_widget", "gui/gantt", "gui/event_timeline_widget", "gui/scenario_editor",
                 "gui/monte_carlo_results_widget", "gui/monte_carlo_insight"],
    "SRS-F-31": ["schema/budgets", "schema/scenario", "schema/migrations", "schema/fields", "analyses/power_budget",
                 "analyses/mass_budget", "analyses/records", "engine/findings", "engine/scenario_checks", "idm/power",
                 "idm_import", "cli", "api", "gui/spacecraft_editor", "gui/design_checks_widget", "gui/budgets_area",
                 "gui/scenario_editor"],
    "SRS-F-32": ["schema/budgets", "schema/fields", "engine/pointing_budget", "engine/device_catalog", "idm_devices",
                 "analyses/power_budget", "cli", "api", "gui/budgets_area"],
    "SRS-F-33": ["ground_link/commands", "ground_link/description", "ground_link/events",
                 "ground_link/extension", "ground_link/files", "ground_link/model", "ground_link/report",
                 "ground_link/session", "ground_link/xtce", "ground_link/writers", "ground_link/writers/ait",
                 "ground_link/writers/interface", "ground_link/writers/yamcs", "commands/ground_link",
                 "schema/ground_link", "gui/ground_link_section", "gui/ground_link_view", "gui/ground_link_editor",
                 "gui/ground_link_process", "gui/main_window_ground_link"],
    "SRS-F-34": ["cfs/control", "cfs/describe", "cfs/errors", "cfs/files", "cfs/flight_software", "cfs/interrupt", "cfs/messages",
                 "cfs/mode_switch", "cfs/record", "cfs/report", "cfs/session", "cfs/stored", "cfs/xtce", "commands/cfs",
                 "schema/cfs",
                 "gui/cfs_section", "gui/cfs_view", "gui/cfs_editor", "gui/cfs_command_dialog",
                 "gui/main_window_cfs", "gui/run_process"],
    "SRS-P-01": ["engine/service"],
    "SRS-P-02": ["engine/service", "engine/planet_rotation", "engine/earth_orientation"],
    "SRS-P-03": ["engine/service"],
    "SRS-P-04": ["engine/service", "engine/geodetic_atmosphere", "engine/spaceweather"],
    "SRS-P-05": ["engine/time_system"],
    "SRS-P-06": ["engine/earth_orientation"],
    "SRS-P-07": ["engine/geodesy", "engine/service"],
    "SRS-P-08": ["engine/lifetime"],
    "SRS-P-09": ["engine/service"],
    "SRS-I-01": ["schema/scenario", "schema/command", "schema/migrations"],
    "SRS-I-02": ["cli"],
    "SRS-I-03": ["engine/results"],
    "SRS-I-04": ["engine/ccsds_odm"],
    "SRS-I-05": ["engine/spaceweather"],
    "SRS-I-06": ["engine/kernels", "engine/earth_orientation"],
    "SRS-I-07": ["engine/service", "dependencies"],
    "SRS-O-01": ["gui/run_worker", "cli", "engine/service"],
    "SRS-O-02": ["gui/main_window", "gui/load_scenario_widget", "gui/template_wizard"],
    "SRS-R-01": ["engine/service"],
    "SRS-R-02": ["engine/results"],
    "SRS-D-01": ["engine/service"],
    "SRS-D-02": ["engine/service", "dependencies"],
    "SRS-D-03": ["schema/scenario", "engine/spaceweather", "engine/ccsds_odm", "engine/geodesy", "engine/time_system",
                 "engine/frames"],
    "SRS-D-04": ["schema/scenario", "schema/validation"],
    "SRS-S-01": ["engine/spaceweather", "engine/earth_orientation", "engine/kernels", "engine/reference_data",
                 "_offline", "gui/startup_fetch_dialog", "gui/data_panel_widget"],
    "SRS-S-02": ["engine/spaceweather", "engine/earth_orientation", "engine/results"],
    "SRS-S-03": ["engine/mission_engine", "schema/command", "gui/main_window", "cli"],
    "SRS-S-04": ["schema/command", "engine/mission_engine"],
    "SRS-S-05": ["network", "_offline", "engine/kernels", "gui/webengine_setup", "gui/settings_page", "gui/data_panel_widget",
                 "gui/startup_fetch_dialog", "cli"],
    "SRS-PO-01": ["dependencies"],
    "SRS-Q-01": [],
    "SRS-Q-02": [],
    "SRS-Q-03": [],
    "SRS-RE-01": ["engine/service", "engine/long_run", "gui/run_worker"],
    "SRS-RE-02": ["gui/autosave"],
    "SRS-M-01": [],
    "SRS-M-02": ["engine/planet_rotation", "engine/geodetic_atmosphere"],
    "SRS-DEL-01": [],
    "SRS-DF-01": ["engine/ccsds_odm"],
    "SRS-DF-02": ["engine/results"],
    "SRS-DF-03": ["schema/scenario", "engine/results"],
    "SRS-H-01": ["gui/widgets", "gui/param_form", "gui/feedback", "schema/validation"],
    "SRS-H-02": ["gui/template_wizard", "gui/load_scenario_widget", "engine/spacecraft_templates"],
    "SRS-H-03": ["engine/scenario_explainer", "gui/scenario_explainer_widget"],
    "SRS-A-01": ["engine/earth_orientation", "engine/spaceweather"],
    "SRS-A-02": ["engine/kernels"],
}

#: Requirements met by the process or the delivery, not by a component.
NOT_A_COMPONENT = {
    "SRS-Q-01": "CI and `compliance/tools/metrics.py`",
    "SRS-Q-02": "CI (`ruff`)",
    "SRS-Q-03": "CI (`compliance/tools/metrics.py`)",
    "SRS-M-01": "CI workflow `.github/workflows/spacemissionstudio.yml`",
    "SRS-DEL-01": "`pyproject.toml`, `packaging/`",
}


def _summary(tree: ast.Module) -> str:
    doc = ast.get_docstring(tree) or ""
    first = doc.strip().split("\n\n")[0].replace("\n", " ")
    match = re.match(r"(.+?[.:])(\s|$)", first)
    return (match.group(1) if match else first)[:200].rstrip(":").replace("|", "/")


def _source_path(module: str):
    """The file of a component: ``module.py``, or a sub-package's
    ``__init__.py`` (``gui/theme``, whose names its modules import)."""
    path = PACKAGE / f"{module}.py"
    return path if path.exists() else PACKAGE / module / "__init__.py"


def _is_component(module: str) -> bool:
    return (PACKAGE / f"{module}.py").exists() or (len(module.split("/")) >= 2
                                                   and (PACKAGE / module / "__init__.py").exists())


def _imports(tree: ast.Module, module: str) -> tuple:
    """(package modules, third-party top-level packages) a module imports."""
    internal, external = set(), set()
    package = module if _source_path(module).name == "__init__.py" else (
        module.rsplit("/", 1)[0] if "/" in module else "")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("spacemissionstudio."):
                    internal.add(alias.name.split(".", 1)[1].replace(".", "/"))
                else:
                    external.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split("/")[:len(package.split("/")) - (node.level - 1)] if package else []
                stem = "/".join([*base, *(node.module.split(".") if node.module else [])])
                for alias in node.names:
                    candidate = f"{stem}/{alias.name}".strip("/")
                    internal.add(candidate if (PACKAGE / f"{candidate}.py").exists() else stem)
            elif node.module and node.module.startswith("spacemissionstudio"):
                stem = node.module.split(".", 1)[1].replace(".", "/") if "." in node.module else ""
                for alias in node.names:
                    candidate = f"{stem}/{alias.name}".strip("/")
                    internal.add(candidate if (PACKAGE / f"{candidate}.py").exists() else stem)
            elif node.module:
                external.add(node.module.split(".")[0])
    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    internal = {m for m in internal if m and m != module and _is_component(m)}
    return sorted(internal), sorted(external - stdlib - {"spacemissionstudio"})


def _subordinates(tree: ast.Module) -> list:
    return [n.name for n in tree.body
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and not n.name.startswith("_")]


def build(check: bool = False) -> int:
    # Modules, plus sub-packages (gui/theme) as components of their own:
    # other modules import their names from the package.
    modules = sorted([str(p.relative_to(PACKAGE).with_suffix("")).replace("\\", "/") for p in PACKAGE.rglob("*.py")
                      if p.name != "__init__.py" and "__pycache__" not in p.parts]
                     + [p.parent.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("__init__.py")
                        if len(p.parent.relative_to(PACKAGE).parts) >= 2 and "__pycache__" not in p.parts])
    # A retired requirement keeps its row ("| SRS-I-08 | Retired (...)") and maps to nothing.
    srs = set(re.findall(r"^\| (SRS-[A-Z]+-\d+) \| (?!Retired)", (ROOT / "docs" / "SRS.md").read_text(encoding="utf-8"),
                         re.MULTILINE))
    problems = [f"SRS requirement not mapped: {r}" for r in sorted(srs - SRS_TO_COMPONENTS.keys())]
    problems += [f"map names an unknown requirement: {r}" for r in sorted(SRS_TO_COMPONENTS.keys() - srs)]
    problems += [f"{r}: unknown module {m}" for r, ms in SRS_TO_COMPONENTS.items() for m in ms if m not in modules]
    problems += [f"{r}: maps to no component and has no process reason" for r, ms in SRS_TO_COMPONENTS.items()
                 if not ms and r not in NOT_A_COMPONENT]
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        return 1
    backward = collections.defaultdict(list)
    for requirement, components in SRS_TO_COMPONENTS.items():
        for component in components:
            backward[component].append(requirement)

    lines = ["# SDD component descriptions (generated)", "",
             "Generated by `compliance/tools/build_sdd_components.py` from the source of the `spacemissionstudio` "
             "package (read with `ast`, nothing imported), at each release (decision REC-4). The SDD (`SDD.md`) gives the architecture; this file "
             "gives each component (F.2.1<5.3>, <5.4>) and the traceability (F.2.1<6>).", "",
             "Identifiers are module paths: `engine/service` is `spacemissionstudio/engine/service.py`. "
             "Every component is a Python module developed for this tool (development type: new); the reused "
             "software (Basilisk and the third-party packages) is listed under each module's external "
             "dependencies and in `SRF.md`.", "",
             "## Components", "",
             "| Identifier | Purpose | SRS | Subordinates (public classes, functions) | Uses (package) | Uses "
             "(third party) | Lines |", "|---|---|---|---|---|---|---|"]
    for module in modules:
        path = _source_path(module)
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        internal, external = _imports(tree, module)
        subordinates = _subordinates(tree)
        shown = ", ".join(f"`{s}`" for s in subordinates[:12]) + (f" (+{len(subordinates) - 12})"
                                                                   if len(subordinates) > 12 else "")
        lines.append(f"| `{module}` | {_summary(tree)} | {', '.join(backward.get(module, [])) or '-'} | "
                     f"{shown or '-'} | {', '.join(internal) or '-'} | {', '.join(external) or '-'} | "
                     f"{len(source.splitlines())} |")
    lines += ["", "## Forward traceability (requirement -> components)", "",
              "| Requirement | Components |", "|---|---|"]
    for requirement in sorted(SRS_TO_COMPONENTS, key=lambda r: (r.split("-")[1], int(r.split("-")[2]))):
        components = SRS_TO_COMPONENTS[requirement]
        shown = ", ".join(f"`{c}`" for c in components) or f"no component: {NOT_A_COMPONENT[requirement]}"
        lines.append(f"| {requirement} | {shown} |")
    untraced = [m for m in modules if m not in backward]
    lines += ["", "## Backward traceability (component -> requirements)", "",
              "The SRS column of the component table above gives each component's requirements. "
              f"{len(untraced)} of {len(modules)} components trace to no SRS requirement directly; they are "
              "support code (GUI widgets, helpers) used by the components that do: "
              + ", ".join(f"`{m}`" for m in untraced) + "."]
    out = ROOT / "docs" / "SDD_components.md"
    text = "\n".join(lines) + "\n"
    if check:
        current = out.is_file() and out.read_text(encoding="utf-8") == text
        print(f"{out.name}: {'current' if current else 'out of date'}")
        return 0 if current else 1
    out.write_text(text, encoding="utf-8")
    print(f"{out.name}: {len(modules)} components, {len(SRS_TO_COMPONENTS)} requirements traced")
    return 0


if __name__ == "__main__":
    sys.exit(build(check="--check" in sys.argv[1:]))
