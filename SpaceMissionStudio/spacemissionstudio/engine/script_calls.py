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
on).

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
each journal entry that the calls show (the writer marks them). Then the app's
runner makes the series from the same values (decision TR-115: "checked
build, app runs it"). The parts of the build that the calls do not show
yet are left to the app; the check counts them.

The code that writes the calls needs Basilisk only for the arguments of
the wheel and thruster factories (``engine.fsw``); :func:`app_build` and
:func:`check_build` build with it.
"""

from __future__ import annotations

import json
import keyword
import math
import re
from dataclasses import dataclass, field

from . import build_journal

# The integrator class names of ``svIntegrators`` the calls can create.
_BASILISK_INTEGRATORS = ("svIntegratorEuler", "svIntegratorRK2", "svIntegratorRKF45", "svIntegratorRKF78")


# -- the layout of the simulation -------------------------------------------


@dataclass(frozen=True)
class Model:
    """A module in a task: its ``ModelTag``, its class and its priority."""

    tag: str
    class_name: str
    priority: int
    module: str = ""  # the Python module of the class, e.g. "Basilisk.simulation.eclipse"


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
                models = tuple(Model(str(getattr(model, "ModelTag", "")), type(model).__name__, int(priority),
                                     type(model).__module__)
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


def _is_matrix_of(flat, matrix) -> bool:
    """``matrix`` is the 3 x 3 rows of the 9 numbers ``flat``, as
    Basilisk's ``simHelpers.np2EigenMatrix3d`` makes them."""
    return (isinstance(flat, list) and len(flat) == 9 and not any(isinstance(x, list) for x in flat)
            and isinstance(matrix, list) and len(matrix) == 3
            and _same([list(flat[0:3]), list(flat[3:6]), list(flat[6:9])], matrix))


# Unit conversions the app makes from a field to the value it sets: the
# code (``{code}`` is the field) and the same conversion in Python. A
# conversion is used only where it gives the journal's value exactly.
_CONVERSIONS = (
    ("{x} * 1000.0", lambda value: value * 1000.0),
    ("math.radians({x})", math.radians),
    ("{x} * 86400.0", lambda value: value * 86400.0),
    ("{x} / 1000.0", lambda value: value / 1000.0),
)


def _converts(found, expected, convert) -> bool:
    """``convert`` of ``found`` (a number, or each number of a list) is
    exactly ``expected``."""
    try:
        if isinstance(found, list):
            if not isinstance(expected, list) or len(found) != len(expected) or not found:
                return False
            return all(not isinstance(x, bool) and isinstance(x, (int, float)) and convert(x) == y
                       for x, y in zip(found, expected, strict=True))
        if isinstance(found, bool) or not isinstance(found, (int, float)) or isinstance(expected, bool):
            return False
        return isinstance(expected, (int, float)) and convert(found) == expected
    except (TypeError, ValueError, OverflowError):
        return False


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
                if _is_matrix_of(found, entry.value):
                    return Value(f"simHelpers.np2EigenMatrix3d({code})", live_comment, live=True)
                for template, convert in _CONVERSIONS:
                    if _converts(found, entry.value, convert):
                        converted = (f"[{template.format(x='x')} for x in {code}]" if isinstance(found, list)
                                     else template.format(x=code))
                        return Value(converted, live_comment, live=True)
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
                       "script_calls", "parameter", "SCENARIO", "PARAMETERS", "modules", "built", "params",
                       "device", "scenario", "messaging"})


def _line(code: str, comment: str = "", indent: str = "    ") -> str:
    return f"{indent}{code}" + (f"  # {comment}" if comment else "")


def calls(entries, processes: tuple[Process, ...], data: dict, parameters: dict) -> list[str]:
    """The lines of the script's ``build_basilisk()`` function: the
    Basilisk calls of the build (TR-2), from the journal ``entries``, the
    ``processes`` (:func:`layout`) and the values ``data`` (``SCENARIO``)
    and ``parameters`` (``PARAMETERS``). Runs without Basilisk."""
    return _Writer(entries, processes, data, parameters).lines()


class _Writer:
    """Writes ``build_basilisk()``: the processes and tasks, the gravity
    bodies, then each module that the calls show, in the order the app
    adds them to their tasks."""

    def __init__(self, entries, processes, data: dict, parameters: dict):
        self.entries = list(entries)
        self.processes = processes
        self.data = data
        self.parameters = parameters
        self.imports: set[str] = {"from Basilisk.utilities import SimulationBaseClass, macros"}
        self.body: list[str] = []
        self.taken: set[str] = set()
        self.modules: dict[str, str] = {}  # tag -> Python name
        self.integrators: dict[str, str] = {}
        self.needs_scenario = False
        self.by_module: dict[str, dict[str, object]] = {}
        self.all_by_module: dict[str, list] = {}
        self.spacecraft_by_index: dict[int, str] = {}
        self.spacecraft_tags: dict[str, str] = {}
        self.factories: dict[tuple[str, str], str] = {}  # (spacecraft tag, factory class) -> its name
        self.kept: list[str] = []  # factories and stand-alone messages that must live as long as the build
        self.payload_inputs: list[tuple[str, str]] = []  # (tag, input) whose payload the check compares
        self.group_of: dict[str, tuple] = {}  # tag of a module an SMS builder makes -> (its leader, task)
        self.tried: set[str] = set()  # leaders whose builder the calls tried
        self.classes = {model.tag: model.class_name for process in processes for task in process.tasks
                        for model in task.models}
        self.shown: set[int] = set()  # id() of each entry the calls show
        self.unread: set[int] = set()  # ... of those that the check cannot read back
        for entry in self.entries:
            self.by_module.setdefault(entry.module, {})[entry.attribute] = entry  # the last one holds
            self.all_by_module.setdefault(entry.module, []).append(entry)

    # -- helpers --

    def central_name(self) -> str | None:
        """The name of the central gravity body."""
        for tag, entries in self.by_module.items():
            if tag.startswith(_GRAVITY_PREFIX) and getattr(entries.get("isCentralBody"), "value", False) is True:
                return tag.removeprefix(_GRAVITY_PREFIX)
        return None

    def central_body(self) -> str:
        """The Python name of the central gravity body."""
        return self.modules.get(_GRAVITY_PREFIX + (self.central_name() or ""), "None")

    def body_index(self, name: str) -> int:
        """The index of the body ``name`` in SPICE's planet states (the order
        of the factory's bodies)."""
        bodies = [tag.removeprefix(_GRAVITY_PREFIX) for tag in self.by_module if tag.startswith(_GRAVITY_PREFIX)]
        return bodies.index(name)

    def show(self, entry, read: bool = True) -> None:
        """Mark ``entry`` as shown by the calls; ``read``: the check reads
        it back. An earlier entry of the same attribute is shown too, not
        read (the last one holds)."""
        self.shown.add(id(entry))
        if not read:
            self.unread.add(id(entry))
            return
        for other in self.all_by_module.get(entry.module, ()):
            if other is entry:
                break
            if other.attribute == entry.attribute:
                self.shown.add(id(other))
                self.unread.add(id(other))

    def show_all(self, tag: str, unread: tuple[str, ...] = (), skip: tuple[str, ...] = ()) -> None:
        """Mark each entry of the module ``tag`` as shown, except the
        attributes in ``skip``; those in ``unread`` are not read back."""
        for entry in self.all_by_module.get(tag, ()):
            if entry.attribute not in skip:
                self.show(entry, read=entry.attribute not in unread)

    def value(self, entry) -> Value:
        """The code of ``entry``'s value, with the imports it needs."""
        value = value_of(entry, self.data, self.parameters)
        if "simHelpers." in value.code:
            self.imports.add("from Basilisk.utilities import simHelpers")
        if "math." in value.code:
            self.imports.add("import math")
        if "macros." in value.code:
            self.imports.add("from Basilisk.utilities import macros")
        return value

    def emit(self, code: str, comment: str = "") -> None:
        self.body.append(_line(code, comment))

    def assign(self, name: str, entry) -> None:
        """``name.<attribute> = <value>`` for a plain journal entry."""
        value = self.value(entry)
        self.emit(f"{name}.{entry.attribute} = {value.code}", value.comment)

    # -- the parts --

    def lines(self) -> list[str]:
        self.emit("sim = SimulationBaseClass.SimBaseClass()")
        self._processes()
        self._gravity()
        _builder_groups(self)
        for process in self.processes:
            for task in process.tasks:
                for model in task.models:
                    if model.tag in self.modules:
                        continue
                    leader = self.group_of.get(model.tag)
                    if leader is not None and leader[0].tag not in self.tried:
                        self.tried.add(leader[0].tag)
                        _SMS_BUILDERS[leader[0].class_name][0](self, *leader)
                        _flush_adds(self)
                        if model.tag in self.modules:
                            continue
                    if model.class_name in _SMS_BUILDERS:
                        continue
                    writer = _MODULE_WRITERS.get(model.class_name, _generic)
                    writer(self, model, task)
                    _flush_adds(self)
        _hinged_arrays(self)
        _messages(self)
        return self._head() + self.body + self._tail()

    def _processes(self) -> None:
        task_entries = {entry.module: entry for entry in self.entries
                        if entry.module_class == "" and entry.attribute == "TaskData.TaskPeriod"}
        for process in self.processes:
            process_name = identifier(process.name, self.taken)
            priority = "" if process.priority == -1 else f", {process.priority}"
            self.emit(f"{process_name} = sim.CreateNewProcess({_text(process.name)}{priority})")
            for task in process.tasks:
                entry = task_entries.get(task.name)
                if entry is not None and entry.value == task.period_ns:
                    value = self.value(entry)
                    self.show(entry)
                else:
                    value = Value(str(task.period_ns), "[ns] the task's period, not in the build journal")
                task_priority = "" if task.priority == -1 else f", {task.priority}"
                self.emit(f"{process_name}.addTask(sim.CreateNewTask({_text(task.name)}, {value.code})"
                          f"{task_priority})", value.comment)

    def _gravity(self) -> None:
        """The gravity bodies of ``gravBodyFactory`` (TR-R3-07): a small body
        as a custom body, the others by name; the central body; its
        spherical-harmonics field or polyhedron."""
        bodies = [tag for tag in self.by_module if tag.startswith(_GRAVITY_PREFIX)]
        if not bodies:
            return
        self.imports.add("from Basilisk.utilities import simIncludeGravBody")
        names = [tag.removeprefix(_GRAVITY_PREFIX) for tag in bodies]
        self.body += ["", _line("# The gravity bodies (Basilisk's gravBodyFactory).")]
        self.emit("grav_factory = simIncludeGravBody.gravBodyFactory()")
        small = [name for name in names if self.by_module[_GRAVITY_PREFIX + name]["mu"].source
                 == build_journal.ENGINE_DEFAULT]
        if small:
            name = small[0]
            self.imports.add("from spacemissionstudio.engine import small_bodies")
            self.emit(f"small_body = small_bodies.body({_text(name)})", "engine.small_bodies: GM, radius, frame")
            self.emit("grav_bodies = {small_body.name: grav_factory.createCustomGravObject(")
            self.emit("    small_body.name, mu=small_body.gm_m3_s2, radEquator=small_body.mean_radius_m,")
            self.emit("    planetFrame=small_body.frame)}")
            rest = [other for other in names if other != name]
            if rest:
                self.emit(f"grav_bodies.update(grav_factory.createBodies({_list(rest)}))")
        else:
            self.emit(f"grav_bodies = grav_factory.createBodies({_list(names)})",
                      "gravity.central_body, gravity.third_body_perturbers")
        for name in names:
            tag = _GRAVITY_PREFIX + name
            entries = self.by_module[tag]
            variable = identifier(f"{name}_body", self.taken)
            self.modules[tag] = variable
            self.show_all(tag, unread=("gravityModel.cBar", "gravityModel.sBar", "usePolyhedralGravityModel"),
                          skip=("planetBodyInMsg",))
            self.emit(f"{variable} = grav_bodies[{_text(name)}]")
            central = entries.get("isCentralBody")
            if central is not None and central.source == build_journal.FIELD:
                self.emit(f"{variable}.isCentralBody = True", central.detail)
            polyhedron = entries.get("usePolyhedralGravityModel")
            if polyhedron is not None:
                self.emit(f"{variable}.usePolyhedralGravityModel(str(small_bodies.shape_path(small_body)))",
                          "gravity.polyhedral_gravity: the shape model of engine.small_bodies")
            degree = entries.get("gravityModel.maxDeg")
            if degree is not None:
                self.imports.add("from spacemissionstudio.engine import gravity_field")
                value = self.value(degree)
                self.emit(f"gravity_field.attach({variable}, {_text(name)}, {value.code})",
                          "engine.gravity_field: the spherical-harmonics model and its coefficients")

    def _head(self) -> list[str]:
        head = [
            "def build_basilisk():",
            '    """The Basilisk simulation of the values above, in the calls that the app\'s',
            "    build makes (TR-2). A value comes from SCENARIO or PARAMETERS where the",
            "    build journal names its source; a literal has a comment with its source.",
            "    The parts that these calls do not show yet are left to the app:",
            '    script_calls.check_build lists them."""',
        ]
        self.imports.add("from spacemissionstudio.engine import script_calls")
        basilisk = _import_lines(line for line in self.imports if line.startswith("from Basilisk"))
        own = _import_lines(line for line in self.imports if not line.startswith("from Basilisk"))
        lines = head + ["    " + line for line in basilisk] + [""] + ["    " + line for line in own] + [""]
        if self.needs_scenario:
            lines += [_line("scenario = scenario_from_values()", "the values as the app reads them"), ""]
        return lines

    def _tail(self) -> list[str]:
        return ["",
                _line("return script_calls.Built(sim, modules={" + ", ".join(
                    f"{_text(tag)}: {name}" for tag, name in self.modules.items()) + "},"),
                _line("                          integrators={" + ", ".join(
                    f"{_text(tag)}: {name}" for tag, name in self.integrators.items()) + "},"),
                _line("                          keep=[" + ", ".join(self.kept) + "])")]


_GRAVITY_PREFIX = "gravBody."


def _list(names: list[str]) -> str:
    return "[" + ", ".join(_text(name) for name in names) + "]"


def _spacecraft(writer: _Writer, model: Model, task: Task) -> None:
    """A spacecraft (TR-R3-06, TR-R3-07): the hub's mass properties and
    initial state, the integrator, the gravity bodies."""
    name = identifier(model.tag, writer.taken)
    writer.modules[model.tag] = name
    writer.spacecraft_tags[model.tag] = name
    writer.imports.add("from Basilisk.simulation import spacecraft")
    entries = writer.by_module.get(model.tag, {})
    writer.body += ["", _line(f"# The spacecraft {model.tag!r}.")]
    writer.emit(f"{name} = spacecraft.Spacecraft()")
    writer.emit(f"{name}.ModelTag = {_text(model.tag)}")
    index = _spacecraft_index(entries)
    if index is not None:
        writer.spacecraft_by_index[index] = name
    for attribute in _HUB:
        entry = entries.get(attribute)
        if entry is None:
            continue
        value = writer.value(entry)
        if not value.live and attribute == "hub.mHub" and index is not None:
            writer.imports.add("from spacemissionstudio.engine import solar_arrays")
            writer.needs_scenario = True
            value = Value(f"solar_arrays.hub_mass_kg(scenario.spacecraft[{index}])", f"[kg] {entry.detail}", True)
        writer.emit(f"{name}.{attribute} = {value.code}", value.comment)
        writer.show(entry)
    if "hub.r_CN_NInit" in entries and index is not None:
        writer.show(entries["hub.r_CN_NInit"])
        writer.show(entries["hub.v_CN_NInit"])
        writer.needs_scenario = True
        central = next((tag for tag, body in writer.by_module.items() if tag.startswith(_GRAVITY_PREFIX)
                        and getattr(body.get("isCentralBody"), "value", False) is True), None)
        mu = f"{writer.modules[central]}.mu" if central in writer.modules else "None"
        writer.emit(f"r_N, v_N = script_calls.initial_state(scenario, {index}, {mu})",
                    entries["hub.r_CN_NInit"].detail)
        writer.emit(f"{name}.hub.r_CN_NInit = r_N", "[m]")
        writer.emit(f"{name}.hub.v_CN_NInit = v_N", "[m/s]")
    lines, imported = _integrator_calls(name, list(entries.values()), writer.data, writer.parameters)
    if lines:
        writer.integrators[model.tag] = f"{name}_integrator"
    writer.body += lines
    writer.imports |= imported
    for attribute in ("integrator", "integrator.relTol", "integrator.absTol"):
        if lines and attribute in entries:
            writer.show(entries[attribute])
    if "gravField.gravBodies" in entries:
        writer.show(entries["gravField.gravBodies"])
        writer.emit(f"grav_factory.addBodiesTo({name})", entries["gravField.gravBodies"].detail)
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")


# The hub attributes, in the order the app sets them.
_HUB = ("hub.mHub", "hub.IHubPntBc_B", "hub.r_BcB_B", "hub.sigma_BNInit", "hub.omega_BN_BInit")


def _spacecraft_index(entries: dict) -> int | None:
    """The spacecraft's index in ``SCENARIO["spacecraft"]``, from its
    journal's field paths."""
    for entry in entries.values():
        match = re.match(r"spacecraft\[(\d+)\]", entry.detail or "")
        if match:
            return int(match.group(1))
    return None


def _spice(writer: _Writer, model: Model, task: Task) -> None:
    """The SPICE interface (TR-R3-07): made by the factory with the cached
    kernels, an epoch string from the scenario epoch, a small body's
    ephemeris, the central body as the origin."""
    name = identifier("spice", writer.taken)
    writer.modules[model.tag] = name
    entries = writer.by_module.get(model.tag, {})
    writer.imports.add("from spacemissionstudio.engine import kernels, time_system")
    writer.body += ["", _line("# The SPICE interface: the planet states and the epoch.")]
    writer.emit(f"{name} = kernels.build_spice_interface(", "gravBodyFactory.createSpiceInterface with the "
                "cached kernels")
    writer.emit('    grav_factory, time_system.utc_iso_to_spice_string(SCENARIO["epoch_utc"]), epoch_in_msg=True)')
    for attribute in ("UTCCalInit", "SPICEDataPath", "SPICELoaded"):
        if attribute in entries:
            writer.show(entries[attribute])
    for attribute in ("planetNames", "epochInMsg"):
        if attribute in entries:
            writer.show(entries[attribute], read=False)
    for entry in writer.all_by_module.get(model.tag, []):
        if entry.attribute == "loadSpiceKernel" and "DEFAULT_KERNELS" in entry.detail:
            writer.show(entry, read=False)
        if entry.attribute == "loadSpiceKernel" and "engine.small_bodies" in entry.detail:
            writer.show(entry, read=False)
            writer.emit("small_body_spk = Path(small_bodies.installed(small_body.name).path)", entry.detail)
            writer.emit(f"{name}.loadSpiceKernel(small_body_spk.name, str(small_body_spk.parent) + os.sep)")
            writer.imports.add("from pathlib import Path")
            writer.imports.add("import os")
    bodies = [tag.removeprefix(_GRAVITY_PREFIX) for tag in writer.by_module if tag.startswith(_GRAVITY_PREFIX)]
    if "earth" in bodies:
        # As engine.service: ITRF93 from the installed IERS files that cover the run, else the IAU frame.
        writer.needs_scenario = True
        writer.imports |= {"from pathlib import Path", "import os",
                           "from spacemissionstudio.engine import earth_orientation"}
        writer.emit("eop_kernels = script_calls.earth_orientation_kernels(scenario)",
                    "engine.earth_orientation: the installed IERS Earth PCKs that cover the run")
        writer.emit("for eop in eop_kernels:")
        writer.emit(f"    {name}.loadSpiceKernel(Path(eop.path).name, str(Path(eop.path).parent) + os.sep)")
        writer.emit("if eop_kernels:")
        writer.emit(f"    {name}.planetFrames = [earth_orientation.EARTH_FIXED_FRAME if body == \"earth\" else \"\" "
                    f"for body in {_list(bodies)}]")
        for entry in writer.all_by_module.get(model.tag, []):
            if entry.attribute == "loadSpiceKernel" and "engine.earth_orientation" in entry.detail:
                writer.show(entry, read=False)
        if "planetFrames" in entries:
            writer.show(entries["planetFrames"])
    elif "planetFrames" in entries:
        writer.show(entries["planetFrames"])  # the factory's IAU frames: compared
    zero = entries.get("zeroBase")
    if zero is not None:
        writer.assign(name, zero)
        writer.show(zero)
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")




def _import_lines(imports) -> list[str]:
    """``from X import a`` lines joined per module, sorted; ``import X``
    lines first."""
    imports = list(imports)
    plain = sorted(line for line in imports if line.startswith("import "))
    names: dict[str, set[str]] = {}
    for line in imports:
        if line.startswith("import "):
            continue
        module, _, imported = line.removeprefix("from ").partition(" import ")
        names.setdefault(module, set()).update(part.strip() for part in imported.split(","))
    return plain + [f"from {module} import {', '.join(sorted(names[module]))}" for module in sorted(names)]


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


# -- TR-R3-08: environment and forces ----------------------------------------

_LINK = re.compile(r"^(?P<tag>.+)\.(?P<member>[A-Za-z_]\w*(?:\[\d+\])?(?:\(\))?)$")

# Sources that are not modules: the epoch message of the factory.
_SOURCES = {"gravBodyFactory": "grav_factory"}


def _source(writer: _Writer, value) -> str | None:
    """The code of the message that the journal names as ``value``
    (``"tag.member[i]"``), or ``None`` when its module is not in the calls."""
    if not isinstance(value, str):
        return None
    match = _LINK.match(value)
    if match is None:
        return None
    tag = match.group("tag")
    owner = writer.modules.get(tag) or _SOURCES.get(tag)
    if owner is None:
        return None
    return f"{owner}.{match.group('member')}"


def _environment_state(writer: _Writer, spacecraft_tag: str) -> str:
    """The state message the once-per-step environment reads for the
    spacecraft: its mid-step copy when the build made one (engine.mid_step)."""
    mid = writer.modules.get(f"midStepState_{spacecraft_tag}")
    return f"{mid}.scStateOutMsg" if mid else f"{writer.modules[spacecraft_tag]}.scStateOutMsg"


def _create(writer: _Writer, model: Model, comment: str = "") -> str:
    """``name = module.Class()`` and its ModelTag; returns the name."""
    name = identifier(model.tag, writer.taken)
    writer.modules[model.tag] = name
    package, _, module = model.module.rpartition(".")
    writer.imports.add(f"from {package} import {module}")
    writer.body.append("")
    if comment:
        writer.emit(f"# {comment}")
    writer.emit(f"{name} = {module}.{model.class_name}()")
    writer.emit(f"{name}.ModelTag = {_text(model.tag)}")
    return name


def _plain(writer: _Writer, name: str, tag: str, skip: tuple[str, ...] = ()) -> None:
    """Assign each plain journal entry of ``tag`` that the build set (not a
    Basilisk default, a message or a method); show the Basilisk defaults."""
    for attribute, entry in writer.by_module.get(tag, {}).items():
        if attribute in skip or attribute.startswith("_"):
            continue
        if entry.source == build_journal.BASILISK_DEFAULT:
            if _readable(entry):
                writer.show(entry)
            elif _plain_value(entry.value):  # a default set by a method: shown, read where a getter gives it
                writer.show(entry, read=attribute in _GETTERS or (entry.module_class, attribute) in _GETTERS)
            continue
        if _is_link(entry) or "[" in attribute or not _readable(entry):
            continue
        if any(part.endswith(("Msg", "Msgs")) for part in attribute.split(".")):
            continue  # a message, or a value in a message's payload (TR-R3-11)
        writer.assign(name, entry)
        writer.show(entry)


def _is_link(entry) -> bool:
    value = entry.value
    if isinstance(value, list):
        return bool(value) and all(isinstance(item, str) and _LINK.match(item) for item in value) \
            and entry.attribute.endswith("Msgs")
    return isinstance(value, str) and (entry.attribute.endswith("Msg") or "Msgs[" in entry.attribute) \
        and _LINK.match(value) is not None


def _readable(entry) -> bool:
    """A value the calls can set and the check can read: a number, a
    flag, a text or a list of them; not a method."""
    name = entry.attribute.rsplit(".", 1)[-1]
    if re.match(r"(add|set|load|use|create)[A-Z]", name) and name not in _USE_ATTRIBUTES:
        return False
    return _plain_value(entry.value)


# Attributes whose names read like methods.
_USE_ATTRIBUTES = frozenset({"useBoresightRateDamping", "useWeights"})


def _plain_value(value) -> bool:
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    return isinstance(value, list) and all(_plain_value(item) for item in value)


def _effector_of(writer: _Writer, model: Model) -> str | None:
    """The spacecraft (its Python name) that a dynamic effector acts on:
    the one whose index its journal's field paths name, else the one whose
    tag starts its tag."""
    index = _spacecraft_index(writer.by_module.get(model.tag, {}))
    if index is not None and index in writer.spacecraft_by_index:
        return writer.spacecraft_by_index[index]
    for tag, name in writer.spacecraft_tags.items():
        if model.tag.startswith(tag):
            return name
    return None


def _effector(writer: _Writer, model: Model, task: Task) -> None:
    """A dynamic effector (drag, SRP, gravity gradient): its parameters,
    facets, and the spacecraft it acts on."""
    owner = _effector_of(writer, model)
    if owner is None:
        return
    name = _create(writer, model)
    entries = writer.by_module.get(model.tag, {})
    index = _spacecraft_index(entries)
    if model.class_name == "FacetDragDynamicEffector":
        writer.needs_scenario = True
        writer.emit(f"for facet in scenario.spacecraft[{index}].facets:", "spacecraft[i].facets")
        writer.emit(f"    {name}.addFacet(float(facet.area_m2), float(facet.drag_coeff), "
                    "script_calls.unit_vector(facet.normal_b), [float(v) for v in facet.location_b])")
        writer.show_all(model.tag, skip=_LINKS_OF_EFFECTORS, unread=tuple(writer.by_module.get(model.tag, {})))
    elif model.class_name == "FacetSRPDynamicEffector":
        writer.needs_scenario = True
        writer.imports.add("import numpy as np")
        writer.emit(f"{name}.setNumFacets(len(scenario.spacecraft[{index}].facets))", "spacecraft[i].facets")
        writer.emit(f"{name}.setNumArticulatedFacets(0)", "fixed facets")
        writer.emit(f"for facet in scenario.spacecraft[{index}].facets:")
        writer.emit(f"    {name}.addFacet(float(facet.area_m2), np.eye(3), script_calls.unit_vector(facet.normal_b), "
                    "[0.0, 0.0, 0.0],")
        writer.emit("                    [float(v) for v in facet.location_b], float(facet.diffuse_coeff), "
                    "float(facet.specular_coeff))")
        # Basilisk keeps the facets in a private struct: the check cannot read them back.
        writer.show_all(model.tag, skip=_LINKS_OF_EFFECTORS, unread=tuple(writer.by_module.get(model.tag, {})))
    elif model.class_name == "GravityGradientEffector":
        central = writer.central_body()
        writer.emit(f"{name}.addPlanetName({central}.planetName)", "the central body")
    else:
        _plain(writer, name, model.tag)
    writer.emit(f"{owner}.addDynamicEffector({name})")
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")


_LINKS_OF_EFFECTORS = ("atmoDensInMsg", "windVelInMsg", "sunInMsg", "sunEclipseInMsg", "sunEphmInMsg")


def _environment(writer: _Writer, model: Model, task: Task) -> None:
    """A shared environment module (eclipse, atmosphere, wind, space
    weather): its parameters; its messages and spacecraft come in the
    messages part."""
    name = _create(writer, model)
    tag = model.tag
    entries = writer.by_module.get(tag, {})
    if model.class_name == "ExponentialAtmosphere":
        writer.imports.add("from Basilisk.utilities import simSetPlanetEnvironment")
        writer.emit(f'simSetPlanetEnvironment.exponentialAtmosphere({name}, "earth")',
                    "Basilisk's Earth values of the exponential model")
        writer.show_all(tag, skip=tuple(a for a, e in entries.items() if _is_link(e) or "[" in a))
    elif model.class_name == "TabularAtmosphere":
        writer.imports.add("from spacemissionstudio.engine import atmosphere_tables")
        table = 'SCENARIO["space_weather"]["atmosphere_table"]'
        writer.emit(f"altitudes_m, densities, temperatures = atmosphere_tables.load({table}, kernels.cached_path(",
                    "space_weather.atmosphere_table")
        writer.emit(f"    atmosphere_tables.data_file({table})))")
        writer.imports.add("from spacemissionstudio.engine import kernels")
        writer.emit(f"{name}.altList = {model.module.rpartition('.')[2]}.DoubleVector(altitudes_m)")
        writer.emit(f"{name}.rhoList = {model.module.rpartition('.')[2]}.DoubleVector(densities)")
        writer.emit(f"{name}.tempList = {model.module.rpartition('.')[2]}.DoubleVector(temperatures)")
        for attribute in ("altList", "rhoList", "tempList"):
            if attribute in entries:
                writer.show(entries[attribute], read=False)
        _plain(writer, name, tag, skip=("altList", "rhoList", "tempList"))
    elif model.class_name == "SpaceWeatherData":
        load = entries.get("loadSpaceWeatherFile")
        if load is not None:
            writer.emit(f"{name}.loadSpaceWeatherFile({literal_text(load.value)})", load.detail)
            writer.show(load, read=False)
        _plain(writer, name, tag)
    elif model.class_name == "Eclipse":
        custom = entries.get("rEqCustom")
        if custom is not None:
            writer.assign(name, custom)
            writer.show(custom)
        _plain(writer, name, tag, skip=("rEqCustom",))
    else:
        _plain(writer, name, tag)
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")


def literal_text(value) -> str:
    return _text(str(value))


def _sms_helper(writer: _Writer, model: Model, task: Task) -> None:
    """SpaceMissionStudio's own modules that the environment needs, made
    with the app's helpers, which add them to their task (TR-120)."""
    tag = model.tag
    rate = 'SCENARIO["sim_settings"]["dynamics_task_rate_s"]'
    if model.class_name == "MidStepPlanetOrientation":
        orientations = [m for m in task.models if m.class_name == "MidStepPlanetOrientation"]
        names = [m.tag.removeprefix("midStepOrientation_") for m in orientations]
        bodies = [tag.removeprefix(_GRAVITY_PREFIX) for tag in writer.by_module if tag.startswith(_GRAVITY_PREFIX)]
        if "spice" not in writer.modules.values() or not set(names) <= set(bodies):
            return
        writer.imports.add("from spacemissionstudio.engine import planet_rotation")
        writer.body += ["", _line("# The planet orientation at mid-step for the gravity model "
                                  "(engine.planet_rotation).")]
        writer.emit(f"orientations = planet_rotation.attach(sim, {_text(task.name)}, spice, grav_bodies, "
                    f"{_list(bodies)}, {rate},")
        writer.emit('                                     exact=SCENARIO["sim_settings"]["integrator"] == "dp87")')
        for position, other in enumerate(orientations):
            variable = identifier(other.tag, writer.taken)
            writer.modules[other.tag] = variable
            writer.emit(f"{variable} = orientations[{position}]")
            writer.show_all(other.tag, unread=("planetInMsg",))
        for name in names:
            planet = writer.by_module.get(_GRAVITY_PREFIX + name, {}).get("planetBodyInMsg")
            if planet is not None:
                writer.show(planet, read=False)
    elif model.class_name == "MidStepState":
        spacecraft_tag = tag.removeprefix("midStepState_")
        if spacecraft_tag not in writer.modules:
            return
        writer.imports.add("from spacemissionstudio.engine import mid_step")
        variable = identifier(tag, writer.taken)
        writer.modules[tag] = variable
        writer.body.append("")
        writer.emit(f"{variable} = mid_step.attach(sim, {_text(task.name)}, {_text(spacecraft_tag)}, "
                    f"{writer.modules[spacecraft_tag]}.scStateOutMsg, {rate}, {writer.central_body()}.mu)",
                    "engine.mid_step: the state at mid-step for the environment")
        writer.show_all(tag, unread=("scStateInMsg",))
    elif model.class_name == "GeodeticProxy":
        spacecraft_tag = tag.removeprefix("geodeticProxy_")
        atmosphere = next((t for t, m in writer.classes.items() if m in _ATMOSPHERES and t in writer.modules), None)
        if spacecraft_tag not in writer.modules or atmosphere is None:
            return
        writer.imports.add("from spacemissionstudio.engine import geodetic_atmosphere")
        central = writer.central_name()
        orientation = writer.modules.get(f"midStepOrientation_{central}")
        planet = (f"{orientation}.planetOutMsg" if orientation
                  else f"spice.planetStateOutMsgs[{writer.body_index(central)}]")
        variable = identifier(tag, writer.taken)
        writer.modules[tag] = variable
        writer.body.append("")
        writer.emit(f"{variable} = geodetic_atmosphere.attach(sim, {_text(task.name)}, {_text(spacecraft_tag)}, "
                    f"{_environment_state(writer, spacecraft_tag)},",
                    "engine.geodetic_atmosphere: the density at the WGS-84 altitude")
        writer.emit(f"    {planet}, {writer.modules[atmosphere]}.planetRadius)")
        writer.show_all(tag)


_ATMOSPHERES = ("MsisAtmosphere", "ExponentialAtmosphere", "TabularAtmosphere")


def earth_orientation_kernels(scenario) -> list:
    """The installed IERS Earth orientation kernels that cover the run of
    ``scenario``, combined file first, as the app's build loads them
    (``engine.earth_orientation``)."""
    from datetime import UTC, timedelta

    from ..schema.epochs import parse_epoch_utc
    from . import earth_orientation

    start = parse_epoch_utc(scenario.epoch_utc)
    if start.tzinfo is not None:
        start = start.astimezone(UTC).replace(tzinfo=None)
    end = start + timedelta(days=scenario.sim_settings.duration_days)
    return list(earth_orientation.covering(earth_orientation.installed(), start, end))


def unit_vector(values) -> list[float]:
    """``values`` as a unit vector, as the app's build gives a facet its
    normal (``engine.service._unit_vector``)."""
    from .service import _unit_vector

    return _unit_vector(values)


def _add_kind(writer: _Writer, entry):
    """``(kind, match)`` of a journal entry for the messages part: "add"
    (a call that adds an input), "config", "subscribe", or ``None``."""
    if entry.module.startswith(_GRAVITY_PREFIX):
        return None, None
    if _MESSAGE_METHODS.get((entry.module_class, entry.attribute)) is not None:
        return "add", None
    if isinstance(entry.value, str) and entry.attribute.endswith("Msg") and (
            _STAND_ALONE.match(entry.value) or _FACTORY_MESSAGE.match(entry.value)):
        return "config", None
    if not _is_link(entry) and entry.attribute != "addPlanetToModel":
        return None, None
    match = re.match(r"^(\w+)\[(?:i|\d+)\]$", entry.attribute)
    if match or isinstance(entry.value, list) or entry.attribute == "addPlanetToModel":
        return "add", match
    return "subscribe", None


def _add_lines(writer: _Writer, entry, target: str, match) -> list[str] | None:
    """The lines of an add call; ``[]`` when there is nothing to write;
    ``None`` while a module it needs is not made yet."""
    method = _MESSAGE_METHODS.get((entry.module_class, entry.attribute))
    if method is not None:
        values = entry.value if isinstance(entry.value, list) else [entry.value]
        sources = [_source(writer, item) for item in values]
        if any(source is None for source in sources):
            return None
        return [_line(f"{target}.{method}({source})", entry.detail if k == 0 else "")
                for k, source in enumerate(sources)]
    if entry.attribute == "addPlanetToModel":
        return []  # the planetInMsgs entry of the same module gives the messages
    if match:
        method = _ADD_METHODS.get(match.group(1))
        if method is None:
            return []
        source = _source(writer, entry.value)
        if source is None:
            return None
        if match.group(1) in ("scStateInMsgs", "positionInMsgs") and entry.value.endswith(".scStateOutMsg"):
            spacecraft_tag = entry.value.rsplit(".", 1)[0]
            if spacecraft_tag in writer.spacecraft_tags and entry.module_class in _ENVIRONMENT_READERS:
                mid = f"midStepState_{spacecraft_tag}"
                if mid in writer.classes and mid not in writer.modules:
                    return None  # the mid-step copy comes later
                source = _environment_state(writer, spacecraft_tag)
        return [_line(f"{target}.{method}({source})", entry.detail)]
    sources = [_source(writer, item) for item in entry.value]
    if any(source is None for source in sources):
        return None
    if entry.attribute == "planetInMsgs":
        return [_line(f"{target}.addPlanetToModel({source})") for source in sources]
    if len(sources) > 3 and all(source.endswith(f"[{k}]") and source[:-len(f"[{k}]")] == sources[0][:-3]
                                for k, source in enumerate(sources)):
        return [_line(f"for k in range({len(sources)}):", entry.detail),
                _line(f"    {target}.{entry.attribute}[k].subscribeTo({sources[0][:-3]}[k])")]
    return [_line(f"{target}.{entry.attribute}[{k}].subscribeTo({source})") for k, source in enumerate(sources)]


def _flush_adds(writer: _Writer, final: bool = False) -> None:
    """Write each add call whose modules are made, in the order of the
    build for each module that it fills (the index of an output, such as
    ``eclipseOutMsgs[k]``, is the order of the adds), so that an SMS
    builder later in the calls finds the outputs. ``final``: the rest,
    where they can be written, at the end of the calls."""
    blocked: set[str] = set()
    lines = []
    for entry in writer.entries:
        if id(entry) in writer.shown or entry.module in blocked:
            continue
        kind, match = _add_kind(writer, entry)
        if kind != "add":
            continue
        target = writer.modules.get(entry.module)
        if target is None:
            blocked.add(entry.module)
            continue
        found = _add_lines(writer, entry, target, match)
        if found is None:
            if not final:
                blocked.add(entry.module)
            continue
        lines += found
        writer.show(entry, read=False)
    if lines:
        writer.body.append(_line("# the inputs added to the modules above, in the order of the build"))
        writer.body += lines


def _messages(writer: _Writer) -> None:
    """The messages between the modules of the calls, from the journal:
    the adds not written yet, then each subscription and each
    configuration message."""
    _flush_adds(writer, final=True)
    subscriptions, configs = [], []
    for entry in writer.entries:
        target = writer.modules.get(entry.module)
        if target is None or id(entry) in writer.shown:
            continue
        kind, _ = _add_kind(writer, entry)
        if kind == "config":
            configs.append((entry, target))
        elif kind == "subscribe":
            subscriptions.append((entry, target))
    lines = []
    for entry, target in subscriptions:
        source = _source(writer, entry.value)
        if source is None:
            continue
        lines.append(_line(f"{target}.{entry.attribute}.subscribeTo({source})", entry.detail))
        writer.show(entry, read=False)
    lines += _configuration_messages(writer, configs)
    if lines:
        writer.body += ["", _line("# The messages between the modules (each one is in the build journal).")]
        writer.body += lines


# -- TR-R3-11: the stand-alone messages of the flight software ----------------

# A stand-alone message that the build writes once (``messaging.<Type>().write(payload)``).
_STAND_ALONE = re.compile(r"^stand-alone (?P<type>\w+Msg)\b")

# The configuration message of a wheel or thruster factory.
_FACTORY_MESSAGE = re.compile(r"^(?P<factory>\w+Factory)\.getConfigMessage\(\)$")


def _owner_tag(writer: _Writer, tag: str) -> str | None:
    """The tag of the spacecraft whose modules' tags start with its own
    (the longest one: ``sat-1`` and ``sat-10`` both start ``sat-1``)."""
    found = [owner for owner in writer.spacecraft_tags if tag.startswith(owner)]
    return max(found, key=len) if found else None


def _configuration_messages(writer: _Writer, configs: list) -> list[str]:
    """The stand-alone messages (the flight software's vehicle and torque
    rod configurations) and the factories' configuration messages that the
    journal names, each made once per spacecraft and subscribed by each
    module that reads it; their payload values are compared."""
    made: dict[tuple, str] = {}
    lines, subscriptions = [], []
    for entry, target in configs:
        owner = _owner_tag(writer, entry.module)
        key = (owner, entry.value)
        if key not in made:
            factory = _FACTORY_MESSAGE.match(entry.value)
            if factory:
                name = writer.factories.get((owner or "", factory.group("factory")))
                if name is None:
                    continue
                message = identifier(name.removesuffix("_factory") + "_config", writer.taken)
                lines.append(_line(f"{message} = {name}.getConfigMessage()", f"the {factory.group('factory')}'s devices"))
            else:
                kind = _STAND_ALONE.match(entry.value).group("type")
                fields = _payload_fields(writer, owner, entry.value, entry.attribute)
                if fields is None:
                    continue
                writer.imports.add("from Basilisk.architecture import messaging")
                message = identifier(f"{owner or entry.module}_{kind.removesuffix('Msg')}", writer.taken)
                payload = identifier(f"{message}_payload", writer.taken)
                lines.append(_line(f"{payload} = messaging.{kind}Payload()", entry.value))
                for field_name, field_entry in fields:
                    value = writer.value(field_entry)
                    lines.append(_line(f"{payload}.{field_name} = {value.code}", value.comment))
                lines.append(_line(f"{message} = messaging.{kind}().write({payload})"))
            made[key] = message
            writer.kept.append(message)
        subscriptions.append(_line(f"{target}.{entry.attribute}.subscribeTo({made[key]})", entry.detail))
        writer.show(entry)  # the check compares the payload that the module reads
        for other in writer.all_by_module.get(entry.module, ()):
            if other.attribute.startswith(entry.attribute + "."):
                writer.show(other)  # its payload value, read back through the input
    return lines + subscriptions


def _payload_fields(writer: _Writer, owner: str | None, link: str, attribute: str) -> list[tuple] | None:
    """The payload values of the stand-alone message ``link`` of the
    spacecraft ``owner``, from the journal of each module that reads it
    (the first one of each field holds); ``None`` when a value cannot be
    written."""
    fields: dict[str, object] = {}
    for entry in writer.entries:
        if _owner_tag(writer, entry.module) != owner or "." not in entry.attribute:
            continue
        head, _, field_name = entry.attribute.partition(".")
        link_entry = writer.by_module.get(entry.module, {}).get(head)
        if link_entry is None or link_entry.value != link or "." in field_name:
            continue
        if not _plain_value(entry.value):
            return None
        fields.setdefault(field_name, entry)
    return list(fields.items())


# The methods that add a spacecraft to a shared module, by the input they fill.
_ADD_METHODS = {"scStateInMsgs": "addSpacecraftToModel", "positionInMsgs": "addSpacecraftToModel"}

# The modules that read a spacecraft's environment state (at mid-step with dp87 and rkf78).
_ENVIRONMENT_READERS = ("Eclipse", "ZeroWindModel")

_EFFECTORS = ("DragDynamicEffector", "FacetDragDynamicEffector", "RadiationPressure", "FacetSRPDynamicEffector",
              "GravityGradientEffector")
_ENVIRONMENT = ("Eclipse", "ZeroWindModel", "MsisAtmosphere", "ExponentialAtmosphere", "TabularAtmosphere",
                "SpaceWeatherData")
_SMS_HELPERS = ("MidStepPlanetOrientation", "MidStepState", "GeodeticProxy")


# -- TR-R3-09 on: the other compiled Basilisk modules ------------------------

# Classes that a factory or a struct list builds (their own slices), not
# the generic writer.
_NOT_GENERIC = frozenset({"ReactionWheelStateEffector", "ThrusterDynamicEffector", "CSSConstellation", "FuelTank",
                          "Albedo"})

# Methods that take a value (not a message) in the module part: (class, attribute) -> how each item is passed.
_VALUE_METHODS = {("PartitionedStorageUnit", "addPartition"): "each", ("Magnetometer", "setFaultState"): "fault"}

# Methods that take a message, in the messages part: (class, attribute) -> method.
_MESSAGE_METHODS = {
    ("SimpleBattery", "addPowerNodeToModel"): "addPowerNodeToModel",
    ("PartitionedStorageUnit", "addDataNodeToModel"): "addDataNodeToModel",
    ("SpaceToGroundTransmitter", "groundLocationAccessInMsgs"): "addAccessMsgToTransmitter",
    ("SpaceToGroundTransmitter", "storageUnitInMsgs"): "addStorageUnitToTransmitter",
    ("EphemerisConverter", "addSpiceInputMsg"): "addSpiceInputMsg",
}

# Compiled modules that act on a spacecraft as a dynamic effector.
_GENERIC_EFFECTORS = frozenset({"ExtForceTorque", "MtbEffector"})


def _generic(writer: _Writer, model: Model, task: Task) -> None:
    """A compiled Basilisk module: create it, set each plain value that
    the journal holds, the value methods, and add it to its task; its
    messages come in the messages part."""
    if (not model.module.startswith("Basilisk.") or model.class_name in _NOT_GENERIC
            or model.module.startswith("Basilisk.architecture")):  # a recorder: TR-R3-14
        return
    if model.class_name in _GENERIC_EFFECTORS and _effector_of(writer, model) is None:
        return
    name = _create(writer, model)
    _plain(writer, name, model.tag)
    for attribute, entry in writer.by_module.get(model.tag, {}).items():
        kind = _VALUE_METHODS.get((model.class_name, attribute))
        if kind == "each" and isinstance(entry.value, list):
            for item in entry.value:
                writer.emit(f"{name}.{attribute}({_text(str(item))})", entry.detail)
            writer.show(entry, read=False)
        elif kind == "fault" and isinstance(entry.value, list) and len(entry.value) == 2:
            axis, state = entry.value  # engine.fsw._set_magnetometer_fault: the state by its name
            writer.emit(f"{name}.setFaultState({axis!r}, {model.module.rpartition('.')[2]}.MAG_FAULT_"
                        f"{str(state).upper()})", entry.detail)
            writer.show(entry)
    if model.class_name in _GENERIC_EFFECTORS:
        writer.emit(f"{_effector_of(writer, model)}.addDynamicEffector({name})")
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")


# -- TR-R3-10: the wheel and thruster factories ------------------------------

# The factories by the class of the effector they fill: (factory module, factory, the journal's
# list, the factory's name in the calls, the create() arguments before the keywords, type key, default type).
_FACTORIES = {
    "ReactionWheelStateEffector": ("simIncludeRW", "rwFactory", "ReactionWheelData", "rw_factory",
                                   ("gsHat_B",), "rw_type", "custom"),
    "ThrusterDynamicEffector": ("simIncludeThruster", "thrusterFactory", "thrusterData", "thruster_factory",
                                ("r_B", "tHat_B"), "thruster_type", "Blank_Thruster"),
}


def _factory_kwargs(class_name: str, params: dict) -> list[tuple[str, str]]:
    """The keyword arguments that ``engine.fsw`` passes to the factory's
    ``create()`` for ``params``, each with the code that reads it from
    ``params`` the same way (a float where the app makes one)."""
    from . import fsw

    if class_name == "ReactionWheelStateEffector":
        kwargs, floats, lists = fsw._coerce_rw_kwargs(params), fsw._RW_FLOAT_KWARGS, ("rWB_B",)
    else:
        kwargs, floats, lists = fsw._coerce_thruster_kwargs(params), fsw._THRUSTER_FLOAT_KWARGS, ()
    found = []
    for key in kwargs:
        if key in floats:
            found.append((key, f"float(params[{_text(key)}])"))
        elif key in lists:
            found.append((key, f"[float(v) for v in params[{_text(key)}]]"))
        else:
            found.append((key, f"params[{_text(key)}]"))
    return found


def _factory(writer: _Writer, model: Model, task: Task) -> None:
    """The wheels or thrusters of a spacecraft: Basilisk's factory creates
    each device from the scenario's parameters, as ``engine.fsw`` calls it,
    then fills the effector; each device's values are compared."""
    owner = _effector_of(writer, model)
    if owner is None:
        return
    package, factory_class, data, suffix, positional, type_key, default_type = _FACTORIES[model.class_name]
    entries = writer.all_by_module.get(model.tag, [])
    paths = []
    for entry in entries:
        match = re.match(rf"^{data}\[(\d+)\]\.label$", entry.attribute)
        found = re.search(r"spacecraft\[(\d+)\]\.actuators\[(\d+)\]", entry.detail or "")
        if match and found:
            paths.append((int(found.group(1)), int(found.group(2))))
    devices = []
    for index, actuator in paths:
        params = _at(writer.data, ("spacecraft", index, "actuators", actuator, "params"))
        if not isinstance(params, dict):
            return
        devices.append((index, actuator, params))
    if not devices:
        return
    writer.imports.add(f"from Basilisk.utilities import {package}")
    factory = identifier(f"{owner}_{suffix}", writer.taken)
    writer.body.append("")
    writer.emit(f"{factory} = {package}.{factory_class}()")
    for index, actuator, params in devices:
        writer.emit(f"params = {_subscript('SCENARIO', ('spacecraft', index, 'actuators', actuator, 'params'))}",
                    f"spacecraft[{index}].actuators[{actuator}]")
        kind = f"params[{_text(type_key)}]" if type_key in params else _text(default_type)
        arguments = [kind] + [f"[float(v) for v in params[{_text(key)}]]" for key in positional]
        arguments += [f"{key}={code}" for key, code in _factory_kwargs(model.class_name, params)]
        if model.class_name == "ReactionWheelStateEffector":
            after = [key for key in _wheel_set_after_create() if key in params]
            target = "device = " if after else ""
            writer.emit(f"{target}{factory}.create({', '.join(arguments)})")
            for key in after:
                writer.emit(f"device.{key} = float(params[{_text(key)}])", "set after create (decision WJ-1)")
        else:
            writer.emit(f"{factory}.create({', '.join(arguments)})")
    writer.needs_scenario = True
    name = _create(writer, model)
    writer.emit(f"{factory}.addToSpacecraft({name}.ModelTag, {name}, {owner})")
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")
    writer.kept.append(factory)
    writer.factories[(_owner_tag(writer, model.tag) or "", factory_class)] = factory
    for entry in entries:
        if entry.attribute.startswith(data + "["):
            # The device's type is not an attribute: the factory's defaults show it.
            writer.show(entry, read=not entry.attribute.endswith(f".{type_key}"))


# -- TR-R3-12: the sun sensors' constellation, its estimator and albedo -----


def _sensor_path(detail: str) -> tuple | None:
    """The keys of ``spacecraft[i].sensors[k]`` in the first field path of ``detail``."""
    found = re.search(r"spacecraft\[(\d+)\]\.sensors\[(\d+)\]", detail or "")
    return ("spacecraft", int(found.group(1)), "sensors", int(found.group(2))) if found else None


def _css_constellation(writer: _Writer, model: Model, task: Task) -> None:
    """The flight software's copies of the coarse sun sensors and their
    constellation (``engine.fsw.build_css_sun_estimation``): the copies
    are in no task; the constellation updates them."""
    entry = writer.by_module.get(model.tag, {}).get("sensorList")
    if entry is None or not isinstance(entry.value, list):
        return
    devices = []
    for tag in entry.value:
        device = Model(tag, "CoarseSunSensor", 0, "Basilisk.simulation.coarseSunSensor")
        name = _create(writer, device)
        _plain(writer, name, tag)
        devices.append(name)
    name = _create(writer, model, "the copies of the sun sensors are in no task: the constellation updates them")
    writer.emit(f"{name}.sensorList = coarseSunSensor.CSSVector([{', '.join(devices)}])", entry.detail)
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")
    writer.show(entry, read=False)


def _css_wls_est(writer: _Writer, model: Model, task: Task) -> None:
    """``cssWlsEst`` with the stand-alone configuration of the sun
    sensors that it reads (one unit per sensor, as the app writes it)."""
    entries = writer.by_module.get(model.tag, {})
    directions, biases = entries.get("cssConfigInMsg.nHat_B"), entries.get("cssConfigInMsg.CBias")
    if directions is None or biases is None:
        return
    paths = [_sensor_path(part) for part in _paths(directions.detail)]
    if len(paths) != len(directions.value) or None in paths or not isinstance(biases.value, list):
        return
    name = _create(writer, model)
    _plain(writer, name, model.tag)
    writer.imports.add("from Basilisk.architecture import messaging")
    message = identifier(f"{model.tag}_css_config", writer.taken)
    writer.emit(f"{message} = messaging.CSSConfigMsg().write(messaging.CSSConfigMsgPayload(",
                "a stand-alone CSSConfigMsg: " + directions.detail)
    writer.emit(f"    nCSS={len(paths)},")
    writer.emit("    cssVals=[")
    for keys, bias in zip(paths, biases.value, strict=True):
        writer.emit(f"        messaging.CSSUnitConfigMsgPayload(CBias={bias!r}, nHat_B=[float(v) for v in "
                    f"{_subscript('SCENARIO', keys + ('params', 'nHat_B'))}]),")
    writer.emit("    ]))")
    writer.emit(f"{name}.cssConfigInMsg.subscribeTo({message})", biases.detail)
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")
    writer.kept.append(message)
    writer.payload_inputs.append((model.tag, "cssConfigInMsg"))
    writer.show(directions, read=False)  # the check compares the payload that the module reads
    writer.show(biases, read=False)


def _albedo(writer: _Writer, model: Model, task: Task) -> None:
    """Basilisk's albedo module (``engine.fsw.build_albedo``): the central
    body's albedo map and one instrument per coarse sun sensor."""
    entries = writer.all_by_module.get(model.tag, [])
    planet = next((entry for entry in entries if entry.attribute == "addPlanetandAlbedoDataModel"), None)
    instruments = [entry for entry in entries if entry.attribute == "addInstrumentConfig"]
    if planet is None or not isinstance(planet.value, list) or len(planet.value) != 2:
        return
    source = _source(writer, planet.value[0])
    paths = [_sensor_path(entry.detail) for entry in instruments]
    if source is None or None in paths or _at(writer.data, ("gravity", "central_body")) is _MISSING:
        return
    name = _create(writer, model)
    writer.imports.add("from spacemissionstudio.engine import kernels")
    writer.imports.add("from spacemissionstudio.schema import ALBEDO_MAPS")
    writer.imports.add("from Basilisk.utilities.supportDataTools.dataFetcher import DataFile")
    writer.imports.add("import numpy as np")
    writer.emit('albedo_map = kernels.cached_path(getattr(DataFile.AlbedoData, ALBEDO_MAPS[SCENARIO["gravity"]'
                '["central_body"]]))', planet.detail)
    writer.emit(f"{name}.addPlanetandAlbedoDataModel({source}, str(albedo_map.parent), albedo_map.name)")
    for entry, keys in zip(instruments, paths, strict=True):
        writer.emit(f"params = {_subscript('SCENARIO', keys + ('params',))}", entry.detail)
        writer.emit("config = albedo.instConfig_t()")
        writer.emit('config.fov = np.radians(float(params.get("fov_deg", 90.0)) / 2.0)', "[rad] the half angle")
        writer.emit('config.nHat_B = [float(v) for v in params["nHat_B"]]')
        writer.emit("config.r_IB_B = [0.0, 0.0, 0.0]", "[m] at the spacecraft's centre, as the sensor")
        writer.emit(f"{name}.addInstrumentConfig(config)")
        writer.show(entry, read=False)  # Basilisk gives neither the map nor the instruments back
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")
    writer.show(planet, read=False)


def _fuel_tank(writer: _Writer, model: Model, task: Task) -> None:
    """The propellant tank of the thrusters (``engine.fsw.build_fuel_tank``):
    a uniform burn model, the tank's place, and the thrusters that draw
    from it; the thrusters' propellant mass is compared."""
    owner = _effector_of(writer, model)
    entries = writer.by_module.get(model.tag, {})
    thrusters = entries.get("addThrusterSet")
    position = entries.get("setR_TB_B")
    block = re.match(r"^(spacecraft\[(\d+)\]\.fuel_tank)\.", getattr(position, "detail", "") or "")
    thruster_name = writer.modules.get(getattr(thrusters, "value", None))
    if owner is None or block is None or thruster_name is None or entries.get("setTankModel") is None:
        return
    keys = ("spacecraft", int(block.group(2)), "fuel_tank")
    if not isinstance(_at(writer.data, keys), dict):
        return
    tank = _subscript("SCENARIO", keys)
    model_name = identifier(f"{model.tag}_model", writer.taken)
    writer.imports.add("from Basilisk.simulation import fuelTank")
    writer.body.append("")
    writer.emit(f"{model_name} = fuelTank.{entries['setTankModel'].value}()", entries["setTankModel"].detail)
    writer.emit(f'{model_name}.propMassInit = float({tank}["propellant_mass_kg"])', "[kg]")
    writer.emit(f'{model_name}.maxFuelMass = float({tank}["max_propellant_mass_kg"])', "[kg]")
    writer.emit(f"{model_name}.r_TcT_TInit = [[0.0], [0.0], [0.0]]", "[m] the propellant at the tank's origin")
    name = _create(writer, model)
    writer.emit(f"{name}.setTankModel({model_name})")
    writer.emit(f'{name}.setR_TB_B([[float(v)] for v in {tank}["tank_position_b_m"]])', "[m]")
    writer.emit(f"{name}.addThrusterSet({thruster_name})", thrusters.detail)
    writer.emit(f"{owner}.addStateEffector({name})")
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, {model.priority})")
    writer.kept.append(model_name)
    # Basilisk gives the tank's model back only through the thrusters' propellant mass (compared).
    writer.show_all(model.tag, unread=tuple(attribute for attribute in entries if attribute != "setR_TB_B"))
    for entry in writer.all_by_module.get(thrusters.value, ()):
        if entry.attribute == "fuelMass":
            writer.show(entry)


def _hinged_arrays(writer: _Writer) -> None:
    """The flexible solar arrays without a drive
    (``engine.solar_arrays.build_solar_arrays``): a hinged panel on each
    spacecraft, in no task, with the app's own plate formulas."""
    tags = [tag for tag, entries in writer.all_by_module.items()
            if entries and entries[0].module_class == "HingedRigidBodyStateEffector" and tag not in writer.modules]
    for tag in tags:
        entries = writer.by_module[tag]
        found = re.match(r"^spacecraft\[(\d+)\]\.solar_arrays\[(\d+)\]\.", getattr(entries.get("mass"), "detail", ""))
        if found is None or int(found.group(1)) not in writer.spacecraft_by_index:
            continue
        index, array = int(found.group(1)), int(found.group(2))
        owner = writer.spacecraft_by_index[index]
        model = Model(tag, "HingedRigidBodyStateEffector", 0, "Basilisk.simulation.hingedRigidBodyStateEffector")
        name = _create(writer, model, "a flexible solar array: a hinged panel, in no task")
        writer.needs_scenario = True
        writer.imports.add("from spacemissionstudio.engine import solar_arrays")
        writer.imports.add("import math")
        writer.emit(f"array = scenario.spacecraft[{index}].solar_arrays[{array}]", f"spacecraft[{index}]"
                    f".solar_arrays[{array}]")
        writer.emit(f"{name}.mass = array.mass_kg", "[kg]")
        writer.emit(f"{name}.IPntS_S = solar_arrays.plate_inertia_kg_m2(array).tolist()", "[kg*m^2] a flat plate")
        writer.emit(f"{name}.d = array.span_m / 2.0", "[m] the centre of the panel")
        writer.emit(f"{name}.k, {name}.c = solar_arrays.hinge_stiffness_damping(array)",
                    "from the first bending mode and its damping")
        writer.emit(f"{name}.r_HB_B = [[float(v)] for v in array.hinge_position_b]", "[m]")
        writer.emit(f"{name}.dcm_HB = solar_arrays.dcm_hb(array).tolist()")
        writer.emit(f"{name}.thetaInit = math.radians(array.initial_deflection_deg)", "[rad]")
        writer.emit(f"{name}.thetaDotInit = math.radians(array.initial_rate_deg_s)", "[rad/s]")
        writer.emit(f"{owner}.addStateEffector({name})")
        writer.show_all(tag, skip=tuple(attribute for attribute, entry in entries.items() if _is_link(entry)))


# -- TR-R3-13: SpaceMissionStudio's own modules -------------------------------


def _builder_groups(writer: _Writer) -> None:
    """Each module that an SMS builder makes with its leader (the SMS
    module whose builder the calls call), so the builder is called where
    the first of them is in its task, as in the app's build."""
    for process in writer.processes:
        for task in process.tasks:
            for model in task.models:
                builder = _SMS_BUILDERS.get(model.class_name)
                if builder is None:
                    continue
                writer.group_of.setdefault(model.tag, (model, task))
                for sub in builder[1](writer, model):
                    writer.group_of.setdefault(sub, (model, task))


def _builder_call(writer: _Writer, model: Model, call: str, arguments: list[str], comment: str = "") -> str:
    """``name = call(arguments)``, the builder's module registered under
    its tag and each module it makes (its class's ``made``: tag -> the
    leader's attribute); all their journal entries shown (read where they
    are plain values, the builder makes the messages)."""
    name = identifier(model.tag, writer.taken)
    writer.modules[model.tag] = name
    writer.needs_scenario = True
    package, _, module = model.module.rpartition(".")
    builder_module, _, _ = call.partition(".")
    writer.imports.add(f"from spacemissionstudio.engine import {builder_module}")
    writer.body.append("")
    if comment:
        writer.emit(f"# {comment}")
    writer.emit(f"{name} = {call}(")
    for argument in arguments:
        writer.emit(f"    {argument},")
    writer.emit(")")
    entries = writer.by_module.get(model.tag, {})
    thinner = entries.get("logThinner.intervalS")
    if thinner is not None and thinner.detail.startswith("sim_settings.record_interval_s"):
        writer.assign(name, thinner)  # engine.service: every controller's log, after the builders
    made = _SMS_BUILDERS[model.class_name][1](writer, model)
    for sub, member in made.items():
        writer.modules[sub] = f"{name}.{member}"
        writer.show_all(sub, unread=tuple(a for a, e in writer.by_module.get(sub, {}).items()
                                          if not _readable(e) or _is_link(e)))
    writer.show_all(model.tag, unread=tuple(attribute for attribute, entry in entries.items()
                                            if not _plain_value(entry.value) or _is_link(entry)
                                            or attribute.endswith(("Msg", "MsgA", "MsgB"))
                                            or (isinstance(entry.value, str) and (
                                                entry.value in made or entry.value.split(".")[0] in writer.modules))))
    return name


def _sms_index(writer: _Writer, model: Model) -> int | None:
    """The index of the spacecraft of an SMS module, from its journal."""
    index = _spacecraft_index(writer.by_module.get(model.tag, {}))
    return index if index in writer.spacecraft_by_index else None


def _link(writer: _Writer, model: Model, attribute: str) -> str:
    """The code of the message the journal names at ``attribute``, or
    ``None`` (the text) when the module has no such entry."""
    entry = writer.by_module.get(model.tag, {}).get(attribute)
    if entry is None:
        return "None"
    source = _source(writer, entry.value)
    if source is None:
        raise CallsUnavailable(f"{model.tag} {attribute}: {entry.value} is not in the calls")
    return source


def _station_keeping(writer: _Writer, model: Model, task: Task) -> None:
    """``orbit_maintenance.build_station_keeping``: the controller and its thruster."""
    index = _sms_index(writer, model)
    if index is None:
        return
    try:
        eclipse = _link(writer, model, "eclipseInMsg")
    except CallsUnavailable:
        return
    central = writer.central_body()
    craft = f"scenario.spacecraft[{index}]"
    _builder_call(writer, model, "orbit_maintenance.build_station_keeping", [
        "sim", _text(task.name), f"{craft}.name", writer.spacecraft_by_index[index], f"{central}.mu",
        f"{central}.radEquator", f"{craft}.dry_mass_kg", f"{craft}.station_keeping",
        f"eclipse_out_msg={eclipse}", "scenario=scenario", f"sc_index={index}"],
        f"spacecraft[{index}].station_keeping: SpaceMissionStudio's controller and its thruster")


def _constant_thrust(writer: _Writer, model: Model, task: Task) -> None:
    """``orbit_maintenance.build_constant_thrust``: the controller and its thruster."""
    index = _sms_index(writer, model)
    if index is None:
        return
    craft = f"scenario.spacecraft[{index}]"
    _builder_call(writer, model, "orbit_maintenance.build_constant_thrust", [
        "sim", _text(task.name), f"{craft}.name", writer.spacecraft_by_index[index], f"{craft}.dry_mass_kg",
        f"{craft}.constant_thrust", f"sc_index={index}"],
        f"spacecraft[{index}].constant_thrust: SpaceMissionStudio's controller and its thruster")


def _geo_station_keeping(writer: _Writer, model: Model, task: Task) -> None:
    """``geo_station_keeping.build_geo_station_keeping``: the controller and its thruster."""
    index = _sms_index(writer, model)
    if index is None:
        return
    try:
        planet = _link(writer, model, "planetStateInMsg")
    except CallsUnavailable:
        return
    central = writer.central_body()
    craft = f"scenario.spacecraft[{index}]"
    _builder_call(writer, model, "geo_station_keeping.build_geo_station_keeping", [
        "sim", _text(task.name), f"{craft}.name", writer.spacecraft_by_index[index], f"{central}.mu",
        f"{central}.radEquator", f"{craft}.dry_mass_kg", f"{craft}.geo_station_keeping", planet,
        "scenario=scenario", f"sc_index={index}"],
        f"spacecraft[{index}].geo_station_keeping: SpaceMissionStudio's controller and its thruster")


def _chief_index(writer: _Writer, model: Model, attribute: str = "scStateInMsgA") -> int | None:
    """The index of the chief of a formation controller: the spacecraft
    whose state its ``scStateInMsgA`` reads (``scStateInMsgB``: the
    follower)."""
    entry = writer.by_module.get(model.tag, {}).get(attribute)
    tag = str(getattr(entry, "value", "")).removesuffix(".scStateOutMsg")
    for index, spacecraft in enumerate(writer.data.get("spacecraft", [])):
        if spacecraft.get("name") == tag and index in writer.spacecraft_by_index:
            return index
    return None


def _station_keeping_of(writer: _Writer, index: int) -> str | None:
    """The calls' name of the station keeping of spacecraft ``index``;
    ``"None"`` when it has none; ``None`` when the calls do not make it."""
    if _at(writer.data, ("spacecraft", index, "station_keeping")) in (None, _MISSING):
        return "None"
    for tag, name in writer.modules.items():
        if writer.classes.get(tag) == "StationKeepingController" and _spacecraft_index(
                writer.by_module.get(tag, {})) == index:
            return name
    return None


def _formation(writer: _Writer, model: Model, task: Task) -> None:
    """``orbit_maintenance.build_phasing_keeping``, or
    ``formation_control.build_formation_control`` for Basilisk's laws, or
    ``roe_formation.build_roe_formation``, as ``engine.service`` calls
    them once every spacecraft exists."""
    index, chief = _chief_index(writer, model, "scStateInMsgB"), _chief_index(writer, model)
    if index is None or chief is None:
        return
    follower_keeping, chief_keeping = _station_keeping_of(writer, index), _station_keeping_of(writer, chief)
    if follower_keeping in (None, "None") or chief_keeping is None:
        return
    try:
        eclipse = _link(writer, model, "eclipseInMsgB")
    except CallsUnavailable:
        return
    central = writer.central_body()
    craft = f"scenario.spacecraft[{index}]"
    common = ["sim", _text(task.name), f"{craft}.name", f"{central}.mu",
              f"chief_sc_object={writer.spacecraft_by_index[chief]}",
              f"follower_sc_object={writer.spacecraft_by_index[index]}",
              f"follower_station_keeping_controller={follower_keeping}", f"follower_eclipse_out_msg={eclipse}"]
    j2 = "orbitalMotion.J2_EARTH" if _mean_elements_j2(writer) else "None"
    if j2 != "None":
        writer.imports.add("from Basilisk.utilities import orbitalMotion")
    if model.class_name == "RoeFormationController":
        _builder_call(writer, model, "roe_formation.build_roe_formation", common + [
            f"config={craft}.roe_formation", f"central_radius_m={central}.radEquator", f"j2={j2}",
            "scenario=scenario", f"sc_index={index}"],
            f"spacecraft[{index}].roe_formation: SpaceMissionStudio's controller (engine.service builds it once "
            "every spacecraft exists)")
        return
    chief_orbit = f"chief_semi_major_axis_km=scenario.spacecraft[{chief}].orbit.semi_major_axis_km"
    if model.class_name == "PhasingKeepingController":
        _builder_call(writer, model, "orbit_maintenance.build_phasing_keeping", common + [
            chief_orbit, f"config={craft}.phasing_keeping", f"chief_station_keeping_controller={chief_keeping}",
            "scenario=scenario", f"sc_index={index}", f"chief_index={chief}"],
            f"spacecraft[{index}].phasing_keeping: SpaceMissionStudio's controller (engine.service builds it "
            "once every spacecraft exists)")
        return
    _builder_call(writer, model, "formation_control.build_formation_control", common + [
        chief_orbit, f"config={craft}.phasing_keeping", f"central_radius_m={central}.radEquator", f"j2={j2}",
        f"sc_index={index}", f"chief_index={chief}"],
        f"spacecraft[{index}].phasing_keeping: Basilisk's formation law with SpaceMissionStudio's bridge")


def _geodetic_access(writer: _Writer, model: Model, task: Task) -> None:
    """``geodetic_access.build``: a station's access on the geodetic
    elevation, from the station's latitudes as ``engine.service`` computes
    them (``engine.geodesy``)."""
    entries = writer.by_module.get(model.tag, {})
    found = re.match(r"^ground_stations\[(\d+)\]\.", getattr(entries.get("latitudes"), "detail", "") or "")
    inputs = sorted((int(m.group(1)), entry) for attribute, entry in entries.items()
                    if (m := re.match(r"^accessInMsgs\[(\d+)\]$", attribute)))
    if found is None or not inputs:
        return
    location = str(inputs[0][1].value).split(".", 1)[0]
    if location not in writer.modules:
        return
    station = f"scenario.ground_stations[{int(found.group(1))}]"
    central = writer.central_body()
    writer.imports.add("from spacemissionstudio.engine import geodesy")
    writer.imports.add("import math")
    writer.body.append("")
    writer.emit(f"station = {station}", f"ground_stations[{found.group(1)}]")
    writer.emit(f"ellipsoid = geodesy.ellipsoid_for(scenario.gravity.central_body, {central}.radEquator)")
    writer.emit("r_LP_P = geodesy.geodetic_to_pcpf(math.radians(station.latitude_deg), "
                "math.radians(station.longitude_deg), station.altitude_m, ellipsoid)")
    _builder_call(writer, model, "geodetic_access.build", [
        "sim", _text(task.name), writer.modules[location], str(len(inputs)), "station.min_elevation_deg",
        "(geodesy.geocentric_latitude(r_LP_P), math.radians(station.latitude_deg))", _text(model.tag)],
        "access on the geodetic elevation (engine.geodetic_access): the station's geocentric and geodetic "
        "latitudes")


def _disturbance_recorder(writer: _Writer, model: Model, task: Task) -> None:
    """``disturbance_recorder.DisturbanceRecorder``: the four disturbance
    torques of a spacecraft (model analyses), as ``engine.service`` makes it."""
    entries = writer.by_module.get(model.tag, {})
    index = _sms_index(writer, model)
    effectors = getattr(entries.get("effectors"), "value", None)
    central_name = writer.central_name()
    if index is None or not isinstance(effectors, dict) or central_name is None:
        return
    effector_names = []
    for key in ("aero", "srp"):
        tag = effectors.get(key)
        if tag is not None and tag not in writer.modules:
            return
        effector_names.append(writer.modules[tag] if tag is not None else "None")
    planet = _source(writer, f"SpiceInterfaceData.planetStateOutMsgs[{writer.body_index(central_name)}]")
    field = "None"
    for tag, items in writer.all_by_module.items():
        for entry in items:
            found = re.match(r"^scStateInMsgs\[(\d+)\]$", entry.attribute)
            if found and "model_analyses.residual_dipole_a_m2" in (entry.detail or "") and \
                    entry.value == f"{writer.data['spacecraft'][index]['name']}.scStateOutMsg":
                field = _source(writer, f"{tag}.envOutMsgs[{found.group(1)}]") or "None"
    if planet is None:
        return
    craft = f"scenario.spacecraft[{index}]"
    name = _builder_call(writer, model, "disturbance_recorder.DisturbanceRecorder", [
        _text(model.tag), writer.spacecraft_by_index[index], f"{writer.central_body()}.mu", planet,
        *effector_names, field, f"{craft}.model_analyses.residual_dipole_a_m2",
        "scenario.sim_settings.record_interval_s"],
        f"spacecraft[{index}].model_analyses: SpaceMissionStudio's disturbance torque recorder")
    writer.emit(f"sim.AddModelToTask({_text(task.name)}, {name}, disturbance_recorder.PRIORITY)")


def _comms_pointing(writer: _Writer, model: Model, task: Task) -> None:
    """``fsw.build_comms_pointing``: the arbiter between Sun and station
    pointing, as ``engine.service`` calls it once access exists."""
    entries = writer.by_module.get(model.tag, {})
    index = _sms_index(writer, model)
    sink = getattr(entries.get("commsPowerSink"), "value", None)
    if index is None or (sink is not None and sink not in writer.modules):
        return
    try:
        sun, comms, access = (_link(writer, model, attribute)
                              for attribute in ("sunGuidInMsg", "commsGuidInMsg", "accessInMsg"))
    except CallsUnavailable:
        return
    craft = f"scenario.spacecraft[{index}]"
    _builder_call(writer, model, "fsw.build_comms_pointing", [
        "sim", _text(task.name), f"{craft}.name", f"{craft}.comms_pointing", f"sun_guid_msg={sun}",
        f"comms_guid_msg={comms}", f"access_out_msg={access}",
        f"comms_power_sink={writer.modules[sink] if sink is not None else 'None'}", f"sc_index={index}"],
        f"spacecraft[{index}].comms_pointing: SpaceMissionStudio's arbiter between Sun and station pointing")


def _link_gate(writer: _Writer, model: Model, task: Task) -> None:
    """``data_handling.build_link_gate``: the live downlink gate of a
    spacecraft, with each station's access and position."""
    entries = writer.by_module.get(model.tag, {})
    index = _sms_index(writer, model)
    stations = getattr(entries.get("stations"), "value", None)
    if index is None or not isinstance(stations, list):
        return
    names = [station.get("name") for station in writer.data.get("ground_stations", [])]
    if stations != names:
        return
    access, ground = [], []
    for k, station in enumerate(stations):
        try:
            access.append(f"{_text(station)}: {_link(writer, model, f'accessInMsgs[{k}]')}")
            ground.append(f"{_text(station)}: {_link(writer, model, f'groundStateInMsgs[{k}]')}")
        except CallsUnavailable:
            return
    craft = f"scenario.spacecraft[{index}]"
    _builder_call(writer, model, "data_handling.build_link_gate", [
        "sim", _text(task.name), f"{craft}.name", craft, writer.spacecraft_by_index[index],
        "list(scenario.ground_stations)", "{" + ", ".join(access) + "}", "{" + ", ".join(ground) + "}",
        "scenario.sim_settings.record_interval_s", "scenario",
        f"script_calls.station_latitudes(scenario, {writer.central_body()}.radEquator)", f"sc_index={index}"],
        f"spacecraft[{index}].rf_link: SpaceMissionStudio's live downlink gate")


def station_latitudes(scenario, equatorial_radius_m: float) -> dict[str, tuple[float, float]]:
    """The geocentric and geodetic latitude [rad] of each ground station of
    ``scenario``, as ``engine.service`` computes them (``engine.geodesy``)."""
    from . import geodesy

    ellipsoid = geodesy.ellipsoid_for(scenario.gravity.central_body, equatorial_radius_m)
    found = {}
    for station in scenario.ground_stations:
        r_LP_P = geodesy.geodetic_to_pcpf(math.radians(station.latitude_deg), math.radians(station.longitude_deg),
                                          station.altitude_m, ellipsoid)
        found[station.name] = (geodesy.geocentric_latitude(r_LP_P), math.radians(station.latitude_deg))
    return found


def _mean_elements_j2(writer: _Writer) -> bool:
    """``engine.service`` sets the J2 of the mean elements: the Earth with
    a spherical-harmonics field of degree 2 or more."""
    gravity = writer.data.get("gravity", {})
    return gravity.get("central_body") == "earth" and int(gravity.get("central_body_degree") or 0) >= 2


def _made_by_journal(*attributes: str):
    """The modules a builder makes that its module's journal names."""
    def made(writer: _Writer, model: Model) -> dict[str, str]:
        entries = writer.by_module.get(model.tag, {})
        found = {}
        for attribute in attributes:
            sub = getattr(entries.get(attribute), "value", None)
            if isinstance(sub, str) and sub in writer.classes:
                found[sub] = attribute
        return found
    return made


def _made_by_formation(writer: _Writer, model: Model) -> dict[str, str]:
    """The navigation modules and the law of a formation builder."""
    found = _made_by_journal("lawModule")(writer, model)
    for suffix, nav in (("FormationControl", "FormationNav"), ("RoeFormation", "RoeNav")):
        if model.tag.endswith(suffix):
            prefix = model.tag.removesuffix(suffix)
            for k, role in enumerate(("Chief", "Follower")):
                if f"{prefix}{nav}{role}" in writer.classes:
                    found[f"{prefix}{nav}{role}"] = f"_navs[{k}]"
    return found


# SpaceMissionStudio's modules whose builder the calls call: class -> (writer, the modules the builder
# makes too: tag -> the module's attribute that holds it).
_SMS_BUILDERS = {
    "StationKeepingController": (_station_keeping, _made_by_journal("extForceEffector")),
    "ConstantFrameThrustController": (_constant_thrust, _made_by_journal("extForceEffector")),
    "GeoStationKeepingController": (_geo_station_keeping, _made_by_journal("extForceEffector")),
    "PhasingKeepingController": (_formation, _made_by_journal()),
    "FormationControlBridge": (_formation, _made_by_formation),
    "RoeFormationController": (_formation, _made_by_formation),
    "GeodeticAccess": (_geodetic_access, _made_by_journal()),
    "DisturbanceRecorderModule": (_disturbance_recorder, _made_by_journal()),
    "_CommsPointingArbitrator": (_comms_pointing, _made_by_journal()),
    "_DownlinkGate": (_link_gate, _made_by_journal()),
}


def _wheel_set_after_create() -> tuple[str, ...]:
    from . import fsw

    return fsw._RW_SET_AFTER_CREATE


_MODULE_WRITERS = {
    "Spacecraft": _spacecraft,
    **{name: _factory for name in _FACTORIES},
    "CSSConstellation": _css_constellation,
    "cssWlsEst": _css_wls_est,
    "Albedo": _albedo,
    "FuelTank": _fuel_tank,
    "SpiceInterface": _spice,
    **{name: _effector for name in _EFFECTORS},
    **{name: _environment for name in _ENVIRONMENT},
    **{name: _sms_helper for name in _SMS_HELPERS},
}


# -- the check ---------------------------------------------------------------


@dataclass
class Built:
    """What the script's ``build_basilisk()`` built: the simulation, its
    modules by tag, and the integrators by the tag of their spacecraft
    (Basilisk gives an integrator back only as its base class)."""

    sim: object
    modules: dict = field(default_factory=dict)
    integrators: dict = field(default_factory=dict)
    keep: list = field(default_factory=list)  # the factories and stand-alone messages the modules read


@dataclass
class CheckReport:
    """The result of :func:`check_build`: how many journal entries were
    compared, the differences (one line each), and the entries that the
    calls do not show yet, with their modules."""

    checked: int = 0
    unread: int = 0
    connections: int = 0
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
            head = (f"The Basilisk calls of the script match the app's build: {self.checked} values and "
                    f"{self.connections} message connections checked.")
            if self.unread:
                head += f" {self.unread} calls cannot be read back and were not compared."
        if self.not_shown:
            head += (f" The app builds {self.not_shown} more values of {len(self.modules_not_shown)} module(s) "
                     "that the calls do not show yet.")
        elif self.modules_not_shown:
            head += f" The app builds {len(self.modules_not_shown)} more module(s) that the calls do not show yet."
        if self.modules_not_shown:
            head += " Not shown: " + ", ".join(self.modules_not_shown) + "."
        return head


def initial_state(scenario, index: int, mu) -> tuple[list, list]:
    """The initial position and velocity [m, m/s] of the ``index``-th
    spacecraft of ``scenario``, as the app's build gives them from its
    orbit (``engine.service``): classical or equinoctial elements with the
    central body's ``mu`` [m^3/s^2], a state vector, a TLE propagated to
    the epoch, a libration-point orbit."""
    from .service import _orbit_ic_to_rv

    r_N, v_N = _orbit_ic_to_rv(mu, scenario.spacecraft[index].orbit, scenario.epoch_utc)
    return r_N, v_N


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
    and each journal entry that the calls show: the calls are written
    again from the app's build, which marks them."""
    service = service if service is not None else app_build(scenario, base_dir)
    report = CheckReport()
    app_layout, script_layout = layout(service.scSim), layout(built.sim)
    _compare_layout(app_layout, script_layout, set(built.modules), report)
    script_tasks = {task.Name: task for task in built.sim.TaskList}
    app_modules = {str(getattr(model, "ModelTag", "")): model for task in service.scSim.TaskList
                   for model in task.TaskModels}
    not_shown: dict[str, None] = {}
    entries = service.journal.entries
    from .script_export import parameters_of

    writer = _Writer(entries, app_layout, scenario.to_dict(), parameters_of(scenario))
    writer.lines()
    for entry in entries:
        if id(entry) not in writer.shown:
            report.not_shown += 1
            not_shown[entry.module] = None
            continue
        if id(entry) in writer.unread:
            report.unread += 1
            continue
        report.checked += 1
        if _is_configuration(entry):
            _compare_payloads(entry.module, entry.attribute, entry.value, app_modules, built, report)
            continue
        try:
            found = _read(entry, built, script_tasks)
        except AttributeError:
            if entry.source == build_journal.BASILISK_DEFAULT:  # a default the module does not give back
                report.checked -= 1
                report.unread += 1
                continue
            report.differences.append(f"{entry.module} {entry.attribute}: the script's module has no such attribute")
            continue
        except LookupError as error:
            report.differences.append(f"{entry.module} {entry.attribute}: {error}")
            continue
        if not _same(_c_array(_flat(build_journal._plain(found), entry.value), entry.value), entry.value):
            report.differences.append(f"{entry.module} {entry.attribute}: the script sets {found!r}, "
                                      f"the app {entry.value!r} ({entry.detail})")
    for tag, attribute in writer.payload_inputs:
        report.checked += 1
        _compare_payloads(tag, attribute, "a stand-alone message", app_modules, built, report)
    for process in app_layout:  # modules in a task that the calls do not make (recorders: TR-R3-14)
        for task in process.tasks:
            for model in task.models:
                if model.tag not in built.modules and not model.module.startswith("Basilisk.architecture"):
                    not_shown[model.tag or model.class_name] = None
    report.modules_not_shown = list(not_shown)
    _compare_connections(service.scSim, built, report)
    return report


def _is_configuration(entry) -> bool:
    """A stand-alone or factory configuration message read by a module."""
    return isinstance(entry.value, str) and entry.attribute.endswith("Msg") and bool(
        _STAND_ALONE.match(entry.value) or _FACTORY_MESSAGE.match(entry.value))


def _compare_payloads(tag: str, attribute: str, label: str, app_modules: dict, built: Built,
                      report: CheckReport) -> None:
    """Compare the payload that the module ``tag`` reads at its input
    ``attribute`` in the script's build with the app's, field by field."""
    app, script = app_modules.get(tag), built.modules.get(tag)
    if app is None or script is None:
        report.differences.append(f"{tag} {attribute}: the script makes no such module")
        return
    found, expected = _payload(_path(script, attribute)), _payload(_path(app, attribute))
    for name, value in expected.items():
        if not _same(found.get(name), value):
            report.differences.append(f"{tag} {attribute}.{name}: the script's message holds "
                                      f"{found.get(name)!r}, the app's {value!r} ({label})")


def _payload(payload, depth: int = 0) -> dict:
    """The fields of a message payload as plain values; a structure in it
    as its own fields (SWIG gives an array of structures as its first one)."""
    fields = {}
    for name in dir(payload):
        if name.startswith("_") or name in ("this", "thisown"):
            continue
        value = getattr(payload, name)
        if callable(value):
            continue
        if hasattr(value, "this") and depth < 3:
            fields[name] = _payload(value, depth + 1)
        else:
            fields[name] = build_journal._plain(value)
    return fields


# Inputs that are fixed C arrays, not vectors that an add method fills: their connections are compared.
_FIXED_INPUT_ARRAYS = frozenset({"swDataInMsgs"})


def _compare_connections(app_sim, built: Built, report: CheckReport) -> None:
    """Compare the message connections between the script's modules with
    the app's (Basilisk's connection graph, ``engine.pipeline``)."""
    from . import pipeline

    try:
        app, script = pipeline.snapshot(app_sim), pipeline.snapshot(built.sim)
    except Exception:  # noqa: BLE001 -- a Basilisk without the graph: nothing to compare
        return
    tags = {_path(module, "ModelTag") for module in built.modules.values() if hasattr(module, "ModelTag")}

    def edges(found: dict) -> set[tuple]:
        modules = found.get("modules", {})
        result = set()
        for connection in found.get("connections", ()):
            (source, out), (target, into) = connection["source"], connection["target"]
            source_tag, target_tag = modules[source]["tag"], modules[target]["tag"]
            # Basilisk's graph does not always list a connection from or to a Python module, or into
            # an input that an add method fills (a vector that grows): those are not compared (TR-122).
            if any(modules[key].get("class_module", "").startswith("spacemissionstudio")
                   for key in (source, target)):
                continue
            base = into.split("[", 1)[0]
            if "[" in into and base.endswith("Msgs") and base not in _FIXED_INPUT_ARRAYS:
                continue
            if source_tag in tags and target_tag in tags:
                result.add((source_tag, out, target_tag, into))
        return result

    app_edges, script_edges = edges(app), edges(script)
    for source, out, target, into in sorted(app_edges - script_edges):
        report.differences.append(f"message {source}.{out} -> {target}.{into}: the app connects it, the script not")
    for source, out, target, into in sorted(script_edges - app_edges):
        report.differences.append(f"message {source}.{out} -> {target}.{into}: the script connects it, the app not")
    report.connections = len(script_edges & app_edges)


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
    if entry.module_class == "" and not entry.module.startswith(_GRAVITY_PREFIX):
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
    if entry.attribute == "gravField.gravBodies":
        tags = {_path(body, "planetName"): tag for tag, body in built.modules.items()
                if tag.startswith(_GRAVITY_PREFIX)}
        return [tags.get(body.planetName, body.planetName) for body in module.gravField.gravBodies]
    if entry.attribute == "gravityModel":
        return type(module.gravityModel).__name__
    getter = _GETTERS.get((entry.module_class, entry.attribute)) or _GETTERS.get(entry.attribute)
    if getter is not None:
        return getter(module, entry)
    return _path(module, entry.attribute)


def _fault_state(module, entry) -> list:
    """A magnetometer's fault on the journal's axis, by the state's name."""
    import importlib

    axis = entry.value[0]
    constants = importlib.import_module(type(module).__module__)
    names = {getattr(constants, name): name.removeprefix("MAG_FAULT_").lower() for name in dir(constants)
             if name.startswith("MAG_FAULT_")}
    return [axis, names.get(module.getFaultState(axis), module.getFaultState(axis))]


# Values that a method sets and a getter gives back.
_GETTERS = {
    "useSpiceOmegaFlag": lambda module, entry: bool(module.getUseSpiceOmegaFlag()),
    "setR_TB_B": lambda module, entry: module.getR_TB_B(),
    "setFaultState": _fault_state,
    ("_DownlinkGate", "stations"): lambda module, entry: [station.name for station in module.stations],
}


def _c_array(found, expected):
    """``found`` cut to the length of ``expected`` when it is a fixed-size
    C array that holds ``expected`` and zeros after it; else ``found``."""
    if (isinstance(found, list) and isinstance(expected, list) and len(found) > len(expected)
            and all(item == 0 for item in found[len(expected):])):
        return found[:len(expected)]
    return found


def _flat(found, expected):
    """``found`` as a flat list when it is a column (``[[x], [y], [z]]``)
    and the journal holds a flat list (the build sets vectors as
    columns); else ``found``."""
    if (isinstance(found, list) and isinstance(expected, list) and found
            and all(isinstance(item, list) and len(item) == 1 for item in found)
            and not any(isinstance(item, list) for item in expected)):
        return [item[0] for item in found]
    return found


def _path(obj, attribute: str):
    """The value at ``attribute`` (``a.b[2].c``) of ``obj``; an input
    message on the way gives its payload (``vehConfigInMsg.ISCPntB_B``)."""
    found = obj
    for part in attribute.split("."):
        match = re.match(r"^(\w+)\[(\d+)\]$", part)
        found = getattr(found, match.group(1))[int(match.group(2))] if match else getattr(found, part)
        if part.endswith("InMsg") and callable(found) and hasattr(found, "isLinked"):
            found = found()  # a C++ module's input
        elif part.endswith("InMsg") and hasattr(found, "isSubscribedTo") and hasattr(found, "read"):
            found = found.read()  # a C module's input
    return found
