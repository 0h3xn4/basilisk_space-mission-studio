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
"""The Basilisk calls of an exported script and their check against the
app's build (release R3, ``docs/developer/transparency-design.md`` "R3:
Exact script export, values back"; slices TR-R3-06 on, decisions TR-115
to TR-120).

The script that :func:`engine.script_export.export` writes shows the
Basilisk calls of the build (TR-2) in its function ``build_basilisk()``.
:func:`calls` writes that function from the build journal
(``engine.build_journal``) and the processes and tasks of the built
simulation (:func:`layout`). A value comes from ``SCENARIO`` or
``PARAMETERS`` where the journal names its source and the value is that
source's value (or its value in nanoseconds); else it is a literal with
a comment that names the source (decision TR-117).

When the script runs, it builds with these calls, then
:func:`check_build` builds the same values with the app and compares:
the processes, the tasks, the order of the modules in each task, and
each journal entry that the calls show (:data:`SHOWN`). Then the app's
runner makes the series from the same values (decision TR-115: "checked
build, app runs it"). The parts of the build that the calls do not show
yet are left to the app; the check counts them.

The code that writes the calls runs without Basilisk; :func:`app_build`
and :func:`check_build` need it.
"""

from __future__ import annotations

import json
import keyword
import math
import re
from dataclasses import dataclass, field

from . import build_journal

# The journal entries that the calls show, as (module class, attribute);
# a task is the class "". The check compares each of them (TR-R3-06 on).
SHOWN = frozenset({
    ("", "TaskData.TaskPeriod"),
    ("Spacecraft", "integrator"),
    ("Spacecraft", "integrator.relTol"),
    ("Spacecraft", "integrator.absTol"),
})

# The integrator class names of ``svIntegrators`` the calls can create.
_BASILISK_INTEGRATORS = ("svIntegratorEuler", "svIntegratorRK2", "svIntegratorRKF45", "svIntegratorRKF78")


# -- the layout of the simulation -------------------------------------------


@dataclass(frozen=True)
class Model:
    """A module in a task: its ``ModelTag``, its class and its priority."""

    tag: str
    class_name: str
    priority: int


@dataclass(frozen=True)
class Task:
    """A task: its name, period, priority in its process, and its modules
    in the order they were added."""

    name: str
    period_ns: int
    priority: int
    models: tuple[Model, ...] = ()


@dataclass(frozen=True)
class Process:
    """A process: its name, priority and tasks."""

    name: str
    priority: int
    tasks: tuple[Task, ...] = ()


def layout(sim) -> tuple[Process, ...]:
    """The processes of ``sim`` (a Basilisk ``SimBaseClass``), with their
    tasks and the modules of each task."""
    tasks = {task.Name: task for task in sim.TaskList}
    found = []
    for process in sim.procList:
        data = process.processData
        process_tasks = []
        for pair in data.processTasks:
            name = str(pair.TaskPtr.TaskName)
            task = tasks.get(name)
            models = ()
            if task is not None:
                models = tuple(Model(str(getattr(model, "ModelTag", "")), type(model).__name__, int(priority))
                               for model, priority in zip(task.TaskModels, task.TaskModelPriorities, strict=False))
            process_tasks.append(Task(name, int(pair.TaskPtr.TaskPeriod), int(pair.taskPriority), models))
        found.append(Process(str(process.Name), int(data.processPriority), tuple(process_tasks)))
    return tuple(found)


# -- the values in the calls -------------------------------------------------


def _paths(detail: str) -> list[str]:
    """The field paths of a journal entry's ``detail``: the text before
    ``" ("``, split at ``", "``."""
    head = (detail or "").split(" (", 1)[0]
    return [part.strip() for part in head.split(", ") if part.strip()]


def _at(data, keys: tuple):
    """The value at ``keys`` in ``data``; :data:`_MISSING` when there is none."""
    found = data
    for key in keys:
        if isinstance(key, int):
            if not isinstance(found, list) or key >= len(found):
                return _MISSING
        elif not isinstance(found, dict) or key not in found:
            return _MISSING
        found = found[key]
    return found


_MISSING = object()


def _subscript(name: str, keys: tuple) -> str:
    return name + "".join(f"[{key}]" if isinstance(key, int) else f"[{_text(key)}]" for key in keys)


def _text(value: str) -> str:
    """``value`` as a Python string literal (JSON's escapes are Python's too)."""
    return json.dumps(value)


def _same(a, b) -> bool:
    """``a`` equals ``b`` as a value (``True`` is not ``1``)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[key], b[key]) for key in a)
    return a == b


def _sec2nano(seconds) -> int | None:
    """Basilisk's ``macros.sec2nano``: ``int(seconds * 1e9 + 0.5)``."""
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return None
    return int(seconds * 1e9 + 0.5)


@dataclass(frozen=True)
class Value:
    """The code of a value in the calls and its comment."""

    code: str
    comment: str = ""
    live: bool = False  # True: read from SCENARIO or PARAMETERS


def value_of(entry, data: dict, parameters: dict) -> Value:
    """The code for the value of the journal ``entry`` (decision TR-117):

    - a field whose value is the entry's value: ``SCENARIO[...]``;
    - a field in seconds whose value in nanoseconds is the entry's value
      (unit ``ns``): ``macros.sec2nano(SCENARIO[...])``;
    - a parameter whose value in effect is the entry's value:
      ``parameter("name")``;
    - else the entry's value as a literal.

    The comment gives the unit and the journal's detail."""
    from .script_export import literal

    unit = f"[{entry.unit}]" if entry.unit else ""
    comment = f"{unit} {entry.detail}".strip()
    note = entry.detail.split(" (", 1)[1].rstrip(")") if " (" in (entry.detail or "") else ""
    live_comment = f"{unit} {note}".strip()
    if entry.source == build_journal.FIELD:
        paths = _paths(entry.detail)
        if len(paths) == 1:
            from ..schema.fields import parse_path

            keys = parse_path(paths[0])
            found = _at(data, keys)
            if found is not _MISSING:
                code = _subscript("SCENARIO", keys)
                if _same(found, entry.value):
                    return Value(code, live_comment, live=True)
                if entry.unit == "ns" and _sec2nano(found) == entry.value:
                    return Value(f"macros.sec2nano({code})", live_comment, live=True)
    elif entry.source == build_journal.PARAMETER:
        name = _paths(entry.detail)[0] if _paths(entry.detail) else ""
        if name and _parameter_value(name, parameters) is not _MISSING \
                and _same(_parameter_value(name, parameters), entry.value):
            return Value(f"parameter({_text(name)})", live_comment, live=True)
    return Value(literal(entry.value), f"{entry.source}: {comment}" if comment else entry.source)


def _parameter_value(name: str, parameters: dict):
    from ..config import registry

    try:
        return registry.effective(name, parameters)
    except KeyError:
        return _MISSING


# -- the code of the calls ---------------------------------------------------


def identifier(tag: str, taken: set[str]) -> str:
    """A Python name for the module ``tag``, not yet in ``taken`` (added)."""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", tag)
    name = re.sub(r"\W+", "_", name).strip("_").lower() or "module"
    if name[0].isdigit() or keyword.iskeyword(name):
        name = f"m_{name}"
    base, number = name, 2
    while name in taken or name in _RESERVED:
        name = f"{base}_{number}"
        number += 1
    taken.add(name)
    return name


# Names the calls use themselves.
_RESERVED = frozenset({"sim", "macros", "spacecraft", "svIntegrators", "SimulationBaseClass", "integrators",
                       "script_calls", "parameter", "SCENARIO", "PARAMETERS", "modules", "built"})


def _line(code: str, comment: str = "", indent: str = "    ") -> str:
    return f"{indent}{code}" + (f"  # {comment}" if comment else "")


def calls(entries, processes: tuple[Process, ...], data: dict, parameters: dict) -> list[str]:
    """The lines of the script's ``build_basilisk()`` function: the
    Basilisk calls of the build (TR-2), from the journal ``entries``, the
    ``processes`` (:func:`layout`) and the values ``data`` (``SCENARIO``)
    and ``parameters`` (``PARAMETERS``). Runs without Basilisk."""
    imports = {"from Basilisk.utilities import SimulationBaseClass, macros"}
    body: list[str] = []
    taken: set[str] = set()
    modules: dict[str, str] = {}
    integrators: dict[str, str] = {}
    task_entries = {entry.module: entry for entry in entries
                    if entry.module_class == "" and entry.attribute == "TaskData.TaskPeriod"}

    body.append(_line("sim = SimulationBaseClass.SimBaseClass()"))
    for process in processes:
        process_name = identifier(process.name, taken)
        priority = "" if process.priority == -1 else f", {process.priority}"
        body.append(_line(f"{process_name} = sim.CreateNewProcess({_text(process.name)}{priority})"))
        for task in process.tasks:
            entry = task_entries.get(task.name)
            if entry is not None and entry.value == task.period_ns:
                value = value_of(entry, data, parameters)
            else:
                value = Value(str(task.period_ns), "[ns] the task's period, not in the build journal")
            task_priority = "" if task.priority == -1 else f", {task.priority}"
            body.append(_line(f"{process_name}.addTask(sim.CreateNewTask({_text(task.name)}, {value.code})"
                              f"{task_priority})", value.comment))

    by_module: dict[str, list] = {}
    for entry in entries:
        by_module.setdefault(entry.module, []).append(entry)
    for process in processes:
        for task in process.tasks:
            for model in task.models:
                if model.class_name != "Spacecraft" or model.tag in modules:
                    continue
                name = identifier(model.tag, taken)
                modules[model.tag] = name
                imports.add("from Basilisk.simulation import spacecraft")
                body += ["", _line(f"# The spacecraft {model.tag!r}."),
                         _line(f"{name} = spacecraft.Spacecraft()"),
                         _line(f"{name}.ModelTag = {_text(model.tag)}")]
                lines, imported = _integrator_calls(name, by_module.get(model.tag, []), data, parameters)
                if lines:
                    integrators[model.tag] = f"{name}_integrator"
                body += lines
                imports |= imported
                body.append(_line(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})"))

    body += ["",
             _line("return script_calls.Built(sim, modules={" + ", ".join(
                 f"{_text(tag)}: {name}" for tag, name in modules.items()) + "},"),
             _line("                          integrators={" + ", ".join(
                 f"{_text(tag)}: {name}" for tag, name in integrators.items()) + "})")]
    head = [
        "def build_basilisk():",
        '    """The Basilisk simulation of the values above, in the calls that the app\'s',
        "    build makes (TR-2). A value comes from SCENARIO or PARAMETERS where the",
        "    build journal names its source; a literal has a comment with its source.",
        "    The parts that these calls do not show yet are left to the app:",
        '    script_calls.check_build lists them."""',
    ]
    imports.add("from spacemissionstudio.engine import script_calls")
    basilisk = _import_lines(name for name in imports if name.startswith("from Basilisk"))
    own = _import_lines(name for name in imports if not name.startswith("from Basilisk"))
    return head + ["    " + line for line in basilisk] + [""] + ["    " + line for line in own] + [""] + body


def _import_lines(imports) -> list[str]:
    """``from X import a`` lines joined per module, sorted."""
    names: dict[str, set[str]] = {}
    for line in imports:
        module, _, imported = line.removeprefix("from ").partition(" import ")
        names.setdefault(module, set()).update(part.strip() for part in imported.split(","))
    return [f"from {module} import {', '.join(sorted(names[module]))}" for module in sorted(names)]


def _integrator_calls(name: str, entries, data: dict, parameters: dict) -> tuple[list[str], set[str]]:
    """The calls that make the integrator of the spacecraft ``name`` and
    set its tolerances, from its journal ``entries``."""
    by_attribute = {}
    for entry in entries:
        by_attribute[entry.attribute] = entry  # the last one holds
    entry = by_attribute.get("integrator")
    if entry is None:
        return [], set()
    from .integrators import JOURNAL_NAME

    variable = f"{name}_integrator"
    lines = []
    if entry.value == JOURNAL_NAME:
        imports = {"from spacemissionstudio.engine import integrators"}
        lines.append(_line(f"{variable} = integrators.prince_dormand_87({name})", entry.detail))
    elif entry.value in _BASILISK_INTEGRATORS:
        imports = {"from Basilisk.simulation import svIntegrators"}
        lines.append(_line(f"{variable} = svIntegrators.{entry.value}({name})", entry.detail))
    else:
        raise ValueError(f"the build journal names an integrator the script cannot create: {entry.value!r}")
    for attribute, method in (("integrator.relTol", "setRelativeTolerance"),
                              ("integrator.absTol", "setAbsoluteTolerance")):
        tolerance = by_attribute.get(attribute)
        if tolerance is not None:
            value = value_of(tolerance, data, parameters)
            lines.append(_line(f"{variable}.{method}({value.code})", value.comment))
    lines.append(_line(f"{name}.setIntegrator({variable})"))
    return lines, imports


class CallsUnavailable(RuntimeError):
    """The script has no Basilisk calls: the build failed when it was
    written (decision TR-118)."""


def unavailable(reason: str) -> list[str]:
    """The lines of a ``build_basilisk()`` that raises
    :class:`CallsUnavailable` with ``reason``."""
    return [
        "def build_basilisk():",
        '    """The Basilisk calls are not in this script: the app could not build the',
        '    values when the script was written."""',
        "    from spacemissionstudio.engine import script_calls",
        "",
        f"    raise script_calls.CallsUnavailable({_text(reason)})",
    ]


# -- the check ---------------------------------------------------------------


@dataclass
class Built:
    """What the script's ``build_basilisk()`` built: the simulation, its
    modules by tag, and the integrators by the tag of their spacecraft
    (Basilisk gives an integrator back only as its base class)."""

    sim: object
    modules: dict = field(default_factory=dict)
    integrators: dict = field(default_factory=dict)


@dataclass
class CheckReport:
    """The result of :func:`check_build`: how many journal entries were
    compared, the differences (one line each), and the entries that the
    calls do not show yet, with their modules."""

    checked: int = 0
    differences: list[str] = field(default_factory=list)
    not_shown: int = 0
    modules_not_shown: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.differences

    @property
    def summary(self) -> str:
        if self.differences:
            head = (f"The Basilisk calls of the script differ from the app's build in "
                    f"{len(self.differences)} place(s).")
        else:
            head = f"The Basilisk calls of the script match the app's build: {self.checked} values checked."
        if self.not_shown:
            head += (f" The app builds {self.not_shown} more values of {len(self.modules_not_shown)} module(s) "
                     "that the calls do not show yet.")
        return head


def app_build(scenario, base_dir=None):
    """The app's build of ``scenario`` with its journal, not run: a
    ``SimulationService`` after ``build(initialize=False)`` (needs
    Basilisk)."""
    from .service import SimulationService

    service = SimulationService(scenario, model_base_dir=None if base_dir is None else str(base_dir), journal=True)
    service.build(initialize=False)
    return service


def check_build(built: Built, scenario, base_dir=None, service=None) -> CheckReport:
    """Compare what the script built (``built``) with the app's build of
    ``scenario`` (``service``, else :func:`app_build`): the processes and
    tasks, the order and priority of the script's modules in each task,
    and each journal entry in :data:`SHOWN`."""
    service = service if service is not None else app_build(scenario, base_dir)
    report = CheckReport()
    app_layout, script_layout = layout(service.scSim), layout(built.sim)
    _compare_layout(app_layout, script_layout, set(built.modules), report)
    script_tasks = {task.Name: task for task in built.sim.TaskList}
    not_shown: dict[str, None] = {}
    for entry in service.journal.entries:
        if (entry.module_class, entry.attribute) not in SHOWN:
            report.not_shown += 1
            not_shown[entry.module] = None
            continue
        report.checked += 1
        try:
            found = _read(entry, built, script_tasks)
        except LookupError as error:
            report.differences.append(f"{entry.module} {entry.attribute}: {error}")
            continue
        if not _same(build_journal._plain(found), entry.value):
            report.differences.append(f"{entry.module} {entry.attribute}: the script sets {found!r}, "
                                      f"the app {entry.value!r} ({entry.detail})")
    report.modules_not_shown = list(not_shown)
    return report


def _compare_layout(app: tuple[Process, ...], script: tuple[Process, ...], tags: set[str],
                    report: CheckReport) -> None:
    app_processes = [(process.name, process.priority) for process in app]
    script_processes = [(process.name, process.priority) for process in script]
    if app_processes != script_processes:
        report.differences.append(f"processes: the script makes {script_processes}, the app {app_processes}")
    app_tasks = {task.name: task for process in app for task in process.tasks}
    script_tasks = {task.name: task for process in script for task in process.tasks}
    for name in sorted(app_tasks.keys() | script_tasks.keys()):
        a, s = app_tasks.get(name), script_tasks.get(name)
        if a is None or s is None:
            report.differences.append(f"task {name}: only in the {'script' if a is None else 'app'}")
            continue
        if (a.period_ns, a.priority) != (s.period_ns, s.priority):
            report.differences.append(f"task {name}: the script has period {s.period_ns} ns and priority "
                                      f"{s.priority}, the app {a.period_ns} ns and {a.priority}")
        app_models = [(model.tag, model.priority) for model in a.models if model.tag in tags]
        script_models = [(model.tag, model.priority) for model in s.models]
        if app_models != script_models:
            report.differences.append(f"task {name}: the script adds {script_models}, the app {app_models}")


def _read(entry, built: Built, tasks: dict):
    """The value of ``entry``'s attribute in the script's build."""
    if entry.module_class == "":
        task = tasks.get(entry.module)
        if task is None:
            raise LookupError("the script makes no such task")
        return _path(task, entry.attribute)
    if entry.attribute.startswith("integrator"):
        integrator = built.integrators.get(entry.module)
        if integrator is None:
            raise LookupError("the script makes no integrator for this spacecraft")
        if entry.attribute == "integrator":
            name = type(integrator).__name__
            if name.startswith("svIntegratorAdaptiveRungeKutta"):
                from .integrators import JOURNAL_NAME

                return JOURNAL_NAME
            return name
        if entry.attribute == "integrator.relTol":
            return integrator.getRelativeTolerance()
        return integrator.getAbsoluteTolerance()
    module = built.modules.get(entry.module)
    if module is None:
        raise LookupError("the script makes no such module")
    return _path(module, entry.attribute)


def _path(obj, attribute: str):
    found = obj
    for part in attribute.split("."):
        found = getattr(found, part)
    return found
