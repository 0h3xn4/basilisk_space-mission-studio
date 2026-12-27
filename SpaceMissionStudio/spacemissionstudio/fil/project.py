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
"""A firmware project of a scenario, built and tested (slice FIL-21,
decisions FC-1 to FC-8): what the command line's ``fil build`` and
``fil test`` do, and what the Firmware tab will call.

* :func:`build_spec` -- the device build of one wheel from the project's
  ``source`` section: the files its patterns select, its entry
  functions, flags and the device's name and rate.
* :func:`build_project` -- that build, in the project's own builds
  folder, optionally refused when the sources differ from a build record
  (``--expect-sources``, design section 12.1).
* :func:`run_project` -- the project's bench cases (or the interface's
  standard cases when it has none) on one wheel, judged.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from ..engine.power_modes import constant_load_w, follows_budget
from ..schema import firmware as firmware_schema
from .build import BuildError, BuildResult, build, left_out
from .codegen import GENERATED_FOLDER, EntryPoints
from .compilers import data_dir
from .flags import FlagOptions
from .recipe import Recipe


class ProjectError(ValueError):
    """A project that cannot be built or run as asked; the text says why."""


@dataclass(frozen=True)
class Target:
    """The project, its spacecraft and the wheel it runs on, or the group
    of actuators it drives as one device (the torque rods, slice FIL-30;
    the thrusters, slice FIL-31: ``wheel`` is None)."""

    project: object  # schema.firmware.FirmwareProject
    spacecraft: object  # schema.scenario.SpacecraftConfig
    wheel: object  # its ActuatorConfig of kind "reaction_wheel"; None for a group
    wheel_index: int  # among the spacecraft's reaction wheels, from 0
    units: object = None  # the group's actuators: fil.mtb_bench.Rods, fil.thr_bench.Thrusters

    @property
    def device(self) -> str:
        return self.wheel.name if self.wheel is not None else self.project.group().device

    @property
    def rate_ns(self) -> int:
        return round(1e9 / self.project.rate())


def find_project(scenario, project_id: str | None):
    """The scenario's project ``project_id``, or its only one."""
    projects = scenario.firmware.projects if scenario.firmware is not None else []
    if not projects:
        raise ProjectError("the scenario has no firmware project (section \"firmware\")")
    if project_id is None:
        if len(projects) > 1:
            raise ProjectError(f"the scenario has {len(projects)} firmware projects: name one with --project "
                               f"({', '.join(p.id for p in projects)})")
        return projects[0]
    for project in projects:
        if project.id == project_id:
            return project
    raise ProjectError(f"no firmware project {project_id!r} (the scenario has {', '.join(p.id for p in projects)})")


def target(scenario, project, device: str | None = None) -> Target:
    """Where ``project`` runs: ``device``, else the first wheel it runs on."""
    if project.is_attitude():
        raise ProjectError(f"project {project.id!r} is the attitude flight software: it runs in a SIL run, not "
                           "on the wheel bench (fil.attitude builds it)")
    spacecraft = next(sc for sc in scenario.spacecraft if sc.name == project.spacecraft)
    if project.group() is not None:
        return _group_target(project, spacecraft, device)
    wheels = [a for a in spacecraft.actuators if a.kind == "reaction_wheel"]
    names = project.devices_on(spacecraft)
    name = device if device is not None else names[0]
    if name not in names:
        raise ProjectError(f"project {project.id!r} does not run on {name!r} (it runs on {', '.join(names)})")
    index = next(k for k, wheel in enumerate(wheels) if wheel.name == name)
    return Target(project, spacecraft, wheels[index], index)


def _group_bench(kind: str) -> tuple[Callable, Callable]:
    """(the group's actuators from the scenario's, the case runner) of
    the device group ``kind``."""
    if kind == firmware_schema.MAGNETORQUER:
        from .mtb_bench import rods_of
        from .mtb_cases import run_mtb_case

        return rods_of, run_mtb_case
    if kind == firmware_schema.THRUSTER_VALVE:
        from .thr_bench import thrusters_of
        from .thr_cases import run_thr_case

        return thrusters_of, run_thr_case
    from .sensor_bench import sensors_of
    from .sensor_cases import run_sensor_case

    if kind == firmware_schema.POWER:
        from .plants.power_bus import power_of

        return power_of, run_sensor_case
    if kind == firmware_schema.HEATER:
        from .plants.thermal_bench import heaters_of

        return heaters_of, run_sensor_case
    if kind == firmware_schema.DATA_HANDLING:
        from .plants.data_store import partitions_of

        return partitions_of, run_sensor_case
    group = firmware_schema.DEVICE_GROUPS[kind]
    return (lambda sensors: sensors_of(group.actuator, group.maximum, sensors)), run_sensor_case


def _group_source(group, spacecraft):
    """``group.source(spacecraft)``; for the power bench with the bus load the
    run starts with (``engine.power_modes``), which its power section holds
    unless the run follows the power budget."""
    source = group.source(spacecraft)
    if group.collection == "power" and follows_budget(spacecraft):
        return replace(source, bus_idle_power_w=constant_load_w(spacecraft))
    return source


def _group_target(project, spacecraft, device: str | None) -> Target:
    group = project.group()
    if device not in (None, group.device):
        raise ProjectError(f"project {project.id!r} drives all the {group.unit}s as one device, "
                           f"{group.device!r}, not {device!r}")
    units_of, _ = _group_bench(project.interface.kind)
    try:
        units = units_of(_group_source(group, spacecraft))
    except ValueError as exc:
        raise ProjectError(f"project {project.id!r}: {exc}") from None
    return Target(project, spacecraft, None, 0, units)


def selected_sources(folder: Path, source) -> list[str]:
    """The ``.c`` files that ``source.include`` selects and
    ``source.exclude`` does not, relative to ``folder`` with "/"; hidden
    files and ``build*`` folders are left out as the snapshot leaves
    them."""
    root = folder.resolve()
    if not root.is_dir():
        raise ProjectError(f"the source folder {folder} is not a folder")
    chosen = []
    for path in sorted(root.rglob("*.c")):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if left_out(Path(relative)) or not path.is_file():
            continue
        if any(relative.full_match(p) for p in source.include) and not any(relative.full_match(p)
                                                                           for p in source.exclude):
            chosen.append(relative.as_posix())
    if not chosen:
        raise ProjectError(f"no C file in {folder} matches {', '.join(source.include)}"
                           + (f" but not {', '.join(source.exclude)}" if source.exclude else ""))
    return chosen


def flag_options(source) -> FlagOptions:
    """The build's flags from the project's ``source`` section. The math
    library is linked on Linux and macOS (decision FC-2)."""
    defines = tuple(f"{name}={value}" if value != "" else name for name, value in source.defines.items())
    return FlagOptions(standard=source.c_standard, warnings=source.warnings,
                       warnings_as_errors=source.warnings_as_errors, defines=defines,
                       include_dirs=tuple(source.include_dirs), extra=tuple(source.extra_flags),
                       libraries=() if sys.platform == "win32" else ("m",))


def entry_points(project, interface) -> EntryPoints:
    """The project's entry functions; "" is the interface's own name."""
    default, entry = EntryPoints.default(interface), project.source.entry
    return EntryPoints(entry.init or default.init, entry.reset or default.reset, entry.step or default.step,
                       entry.parse)


def build_spec(where: Target, scenario_path: str | Path | None, interface):
    """The device build of ``where`` (see :mod:`.device_build`)."""
    from .device_build import device_spec

    project = where.project
    folder = firmware_schema.source_folder(project, scenario_path)
    recipe = Recipe.of(project.source)
    sources = selected_sources(folder, project.source) if recipe is None else ()
    return device_spec(folder, interface, sources, entry=entry_points(project, interface), rate_ns=where.rate_ns,
                       device=where.device, options=flag_options(project.source), recipe=recipe)


def builds_root(project, scenario_path: str | Path | None) -> Path:
    """``<app data>/fil/projects/<id>-<8 hex digits of the scenario's
    path>/builds`` (design section 11.2; decision FC-3: two scenarios with a
    project of the same id keep their builds apart)."""
    tag = project.id
    if scenario_path is not None:
        digest = hashlib.sha256(str(Path(scenario_path).resolve()).encode("utf-8")).hexdigest()[:8]
        tag = f"{project.id}-{digest}"
    return data_dir() / "projects" / tag / "builds"


def user_sources(record: dict) -> dict[str, str]:
    """A build record's source hashes without the app's own files."""
    return {path: digest for path, digest in record.get("sources", {}).items()
            if not path.startswith(f"{GENERATED_FOLDER}/")}


def expected_sources(path: str | Path) -> dict[str, str]:
    """The user's source hashes of the build record at ``path``
    (``--expect-sources``)."""
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProjectError(f"{path}: cannot read the build record: {exc}") from None
    if not isinstance(record, dict) or not isinstance(record.get("sources"), dict):
        raise ProjectError(f"{path}: not a build record (no \"sources\")")
    return user_sources(record)


def build_project(where: Target, scenario_path: str | Path | None, interface, compiler, *,
                  expect: dict[str, str] | None = None, root: Path | None = None,
                  progress: Callable[[str, float], None] | None = None,
                  cancelled: Callable[[], bool] | None = None, word_bits: int = 0,
                  run_commands: bool = False) -> BuildResult:
    """Build the firmware of ``where``. With ``expect``, the build stops
    before it compiles when the snapshot's sources differ from it
    (:class:`.build.BuildError`). ``word_bits`` 32: a 32-bit program
    (slice FIL-40). ``run_commands``: the user agreed to the project's own
    build commands for this build (slice SW-20)."""
    spec = build_spec(where, scenario_path, interface)
    if word_bits:
        if spec.recipe is not None:
            raise ProjectError(f"project {where.project.id!r} has its own build commands, so the app cannot build it "
                               "for 32 bits")
        spec = replace(spec, options=replace(spec.options, word_bits=word_bits))
    return build(spec, compiler, root or builds_root(where.project, scenario_path), progress=progress,
                 cancelled=cancelled, expected_sources=expect, run_commands=run_commands)


def device_targets(scenario, project) -> list[Target]:
    """Each wheel ``project`` runs on, in the spacecraft's order."""
    spacecraft = next(sc for sc in scenario.spacecraft if sc.name == project.spacecraft)
    return [target(scenario, project, name) for name in project.devices_on(spacecraft)]


def cases_of(where: Target, interface, case_ids: Sequence[str] = ()) -> list:
    """The project's cases, or the interface's standard bench cases when it
    has none (decision FC-4); ``case_ids`` keeps only those."""
    from .cases import wheel_limits
    from .library import standard_cases

    limits = wheel_limits(where.wheel) if where.wheel is not None else None
    cases = list(where.project.cases) or standard_cases(interface, limits)
    known = [c.id for c in cases]
    unknown = [k for k in case_ids if k not in known]
    if unknown:
        raise ProjectError(f"no case {', '.join(unknown)} (the cases: {', '.join(known)})")
    return [c for c in cases if c.id in case_ids] if case_ids else cases


def needs_closed_loop(where: Target, interface, case_ids: Sequence[str] = ()) -> bool:
    """Whether a case to run flies the scenario (it needs a build for each wheel)."""
    return any(c.kind == "closed_loop" for c in cases_of(where, interface, case_ids))


def run_project(where: Target, program: Path, interface, *, case_ids: Sequence[str] = (), seed: int = 0,
                run_root: Path | None = None, on_case: Callable | None = None,
                cancelled: Callable[[], bool] | None = None, scenario=None, programs: dict | None = None,
                model_base_dir: str | None = None) -> list:
    """Run the project's cases on ``where`` (each case its own program run)
    and judge them (see :func:`cases_of`). A closed-loop case flies
    ``scenario`` with ``programs`` ({wheel: program}, one for each wheel the
    project runs on) on the wheels (slice FIL-19). ``cancelled`` is asked
    before each case: the cases run so far are returned."""
    project = where.project
    cases = cases_of(where, interface, case_ids)
    run_root = run_root or data_dir() / "runs" / f"{project.id}-{secrets.token_hex(4)}"
    results = []
    for case in cases:
        if cancelled is not None and cancelled():
            break
        result = _run_one(case, where, program, interface, seed, run_root / case.id, scenario, programs,
                          model_base_dir)
        results.append(result)
        if on_case is not None:
            on_case(result)
    return results


def _run_one(case, where: Target, program: Path, interface, seed: int, run_dir: Path, scenario, programs,
             model_base_dir):
    from .cases import CaseResult, run_closed_loop_case
    from .closed_loop import Firmware
    from .monte_carlo import run_bench_case

    if where.units is not None:
        _, run_case = _group_bench(where.project.interface.kind)
        units = where.units
        if model_base_dir is not None and hasattr(units, "base_dir"):  # the heaters' thermal model (slice FIL-34)
            units = replace(units, base_dir=model_base_dir)
        return run_case(case, program, interface, units, where.device, where.rate_ns,
                        where.project.plant_parameters(), seed=seed, run_dir=run_dir)
    drive = where.project.drive_parameters()
    if case.kind != "closed_loop":
        return run_bench_case(case, program, interface, where.wheel, where.device, where.rate_ns, drive,
                              wheel_index=where.wheel_index, seed=seed, run_dir=run_dir)
    if scenario is None or not programs:
        return CaseResult(case, None, error="a closed-loop case needs the scenario and a build for each wheel")
    firmware = [Firmware(name, Path(path)) for name, path in programs.items()]
    return run_closed_loop_case(case, scenario, where.spacecraft.name, firmware, interface, where.rate_ns, drive,
                                seed=seed, run_dir=run_dir, model_base_dir=model_base_dir,
                                plant=plant_source(scenario, where.project))


def plant_source(scenario, project) -> tuple[str, tuple[str, ...]]:
    """(the scenario path of ``project``'s plant, the keys it sets): where
    the drive's parameters come from, for the build journal (FT23-5)."""
    projects = scenario.firmware.projects if scenario.firmware is not None else []
    index = next((i for i, p in enumerate(projects) if p.id == project.id), None)
    if index is None:
        return "", ()
    return f"firmware.projects[{index}].plant", tuple(sorted(project.plant))


__all__ = ["BuildError", "ProjectError", "Target", "build_project", "build_spec", "builds_root", "cases_of",
           "device_targets", "entry_points", "expected_sources", "find_project", "flag_options", "needs_closed_loop",
           "plant_source", "run_project", "selected_sources", "target", "user_sources"]
