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

"""The scenario's overrides, applied to the built simulation
(transparency R6-03 to R6-07, decisions OV-1 to OV-9).

The build makes every module first, as the scenario says; then
:func:`apply` replaces what ``scenario.overrides`` names, before
``InitializeSimulation()``:

* **a value** (``kind`` "value"): the module's attribute gets the number
  or the list of numbers. The attribute must exist and hold a number, or
  a list of numbers of the same length; the value is read back after it
  is set. The build journal records it with the source "override" and
  the reason.
* **a message** (``kind`` "message"): a CSV time series
  (:func:`read_series`) drives the output message in place of its module.
  A :class:`MessagePlayback` module takes the producer's place in its
  task: it runs the producer, then writes the file's row into the
  producer's own output message (decision OV-5). So every reader and
  recorder gets the file's value at the producer's place in the order,
  and the producer's other outputs are as built.
  A message that no module reads through a subscription is refused,
  because a value read inside a module (a C effector) cannot be replaced
  from outside (decision OV-7).

**The CSV file** (decision OV-6)::

    # payload: AttGuidMsgPayload
    time_s,sigma_BR[0],sigma_BR[1],sigma_BR[2],omega_BR_B[0] (rad/s)
    0,0.1,0,0,0
    600,0.2,0,0,0

The first comment line names the payload type, which must be the
message's. Then a header: ``time_s`` (seconds from the start of the run)
and one column per payload field or element, in Basilisk's units; a unit
in parentheses is checked against Basilisk's header of the payload where
the app has it. Each row holds until the next (zero-order hold: no
interpolation, so a flag or an MRP switch is not blended). The first
time is 0 or less, the times rise, the last time is at or after the end
of the run. A field without a column keeps the payload's default (0).

* **a module** (``kind`` "module"): an installed plugin's function
  (``plugins.PluginAPI.add_module_override``) takes the module's place in
  its task (:class:`ModuleAdapter`): it reads the module's input messages,
  and its result is written into the module's output messages. The
  module itself does not run (decisions OV-10 to OV-15).
"""

from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import build_journal, step_modules

#: The payload line: the first line of the file.
PAYLOAD_LINE = re.compile(r"^#\s*payload\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*$")
#: The time column.
TIME_COLUMN = "time_s"
#: The largest file read: 200 MiB.
MAX_FILE_BYTES = 200 * 1024 * 1024
# A column: a field, its indexes, then an optional unit ("omega_BR_B[0] (rad/s)").
_COLUMN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)((?:\[\d+\])*)\s*(?:\(([^()]*)\))?$")
# A part of an attribute path: a name and its indexes ("gravBodies[0]").
_PART = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)((?:\[\d+\])*)$")


class OverrideError(ValueError):
    """An override that the build cannot apply, with the reason; the
    message names the override (``overrides[i] (target)``)."""


@dataclass(frozen=True)
class Series:
    """A message time series read from a CSV file.

    ``times_s``: the row times [s] from the start of the run, rising.
    ``columns``: ``(field, indexes)`` per column, in the file's order.
    ``rows``: per row, the column values in Basilisk's units."""

    payload_type: str
    times_s: tuple[float, ...]
    columns: tuple[tuple[str, tuple[int, ...]], ...]
    rows: tuple[tuple[float, ...], ...]
    path: str

    def row_at(self, time_s: float) -> int:
        """The index of the row that holds at ``time_s`` (the last row at
        or before it; the first row before the first time)."""
        low, high = 0, len(self.times_s) - 1
        while low < high:
            middle = (low + high + 1) // 2
            if self.times_s[middle] <= time_s + 1e-9:  # [s] a step time equal to a row time takes that row
                low = middle
            else:
                high = middle - 1
        return low


def _payload_class(payload_type: str):
    from Basilisk.architecture import messaging

    payload = getattr(messaging, payload_type, None)
    message = getattr(messaging, payload_type.removesuffix("Payload"), None) if payload_type.endswith(
        "Payload") else None
    if payload is None or message is None:
        raise OverrideError(f"Basilisk has no message type {payload_type!r}")
    return payload, message


def _header_units(payload_type: str) -> dict[str, str]:
    """``field -> unit`` from Basilisk's C header of the payload, where the
    app vendors it; empty otherwise."""
    from ..fsw_export import cdecl

    try:
        return {field.name: field.unit for field in cdecl.vendored_struct(payload_type) if field.unit}
    except (LookupError, OSError, ValueError):
        return {}


# Spellings of one unit in Basilisk's headers and in a file, to one form.
_UNIT_SPELLINGS = {"sec": "s", "r/s": "rad/s", "rad/sec": "rad/s", "r/s2": "rad/s^2", "rad/s2": "rad/s^2",
                   "rad/sec^2": "rad/s^2", "r/s^2": "rad/s^2", "m/sec": "m/s", "m/s2": "m/s^2", "m/sec^2": "m/s^2",
                   "nm": "n*m", "n-m": "n*m", "kgm2": "kg*m^2", "kgm^2": "kg*m^2", "kg-m2": "kg*m^2",
                   "a-m2": "a*m^2", "am2": "a*m^2", "am^2": "a*m^2", "tesla": "t", "-": "", "none": ""}


def _same_unit(given: str, declared: str) -> bool:
    def plain(unit: str) -> str:
        unit = unit.strip().lower().replace(" ", "")
        return _UNIT_SPELLINGS.get(unit, unit)

    return plain(given) == plain(declared)


def _indexes(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\[(\d+)\]", text))


def _shape(value) -> tuple[int, ...]:
    """The shape of a payload field's default value: () for a number."""
    if isinstance(value, (list, tuple)):
        return (len(value),) + (_shape(value[0]) if value else ())
    return ()


def read_series(path: str | Path, payload_type: str | None = None) -> Series:
    """Read the CSV time series at ``path`` (see the module's docstring).
    With ``payload_type``, the file's payload type must be that one.
    Raises :class:`OverrideError` with the line number of a bad line."""
    path = Path(path)
    lines = _csv_lines(path)
    first = PAYLOAD_LINE.match(lines[0][0].strip()) if lines and len(lines[0]) == 1 else None
    if first is None:
        raise OverrideError(f"{path.name} line 1: give the payload type first, as \"# payload: "
                            f"{payload_type or 'AttGuidMsgPayload'}\"")
    found_type = first.group(1)
    if payload_type is not None and found_type != payload_type:
        raise OverrideError(f"{path.name} holds {found_type}, but the message is {payload_type}")
    payload_class, _ = _payload_class(found_type)
    defaults = payload_class()
    if len(lines) < 3:
        raise OverrideError(f"{path.name}: give a header line and at least one row after the payload line")
    header = [cell.strip() for cell in lines[1]]
    if not header or header[0] != TIME_COLUMN:
        raise OverrideError(f"{path.name} line 2: the first column is {TIME_COLUMN!r}, got {header[:1]}")
    columns = _header_columns(path, header[1:], found_type, defaults)
    times, rows = _series_rows(path, lines[2:], len(header))
    for column, (name, _) in enumerate(columns):
        if isinstance(_leaf(getattr(defaults, name)), int):
            for number, row in enumerate(rows, start=3):
                if row[column] != int(row[column]):
                    raise OverrideError(f"{path.name}: {name} is a whole number, got {row[column]:g} (row "
                                        f"{number - 2})")
    return Series(found_type, tuple(times), tuple(columns), tuple(rows), str(path))


def _csv_lines(path: Path) -> list[list[str]]:
    """The cells of each line of the file at ``path``, at most
    :data:`MAX_FILE_BYTES` long."""
    try:
        size = path.stat().st_size
    except OSError as error:
        raise OverrideError(f"cannot read {path}: {error.strerror or error}") from None
    if size > MAX_FILE_BYTES:
        raise OverrideError(f"{path.name} is {size / 2**20:.0f} MiB; the limit is {MAX_FILE_BYTES // 2**20} MiB")
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def _header_columns(path: Path, cells: list[str], found_type: str, defaults) -> list[tuple[str, tuple[int, ...]]]:
    """The field and indexes of each header cell after ``time_s``: a field
    of the payload, an index in its shape, the unit Basilisk gives, once."""
    fields = [name for name in dir(defaults) if not name.startswith("_") and name not in ("this", "thisown")
              and not callable(getattr(defaults, name, None))]
    units = _header_units(found_type)
    columns: list[tuple[str, tuple[int, ...]]] = []
    for cell in cells:
        match = _COLUMN.match(cell)
        if match is None:
            raise OverrideError(f"{path.name} line 2: {cell!r} is not a field, as \"sigma_BR[0]\" or "
                                "\"omega_BR_B[1] (rad/s)\"")
        name, indexes, unit = match.group(1), _indexes(match.group(2)), match.group(3)
        if name not in fields:
            raise OverrideError(f"{path.name} line 2: {found_type} has no field {name!r}; its fields: "
                                f"{', '.join(sorted(fields))}")
        value = getattr(defaults, name)
        shape = _shape(value)
        if not isinstance(value, (int, float, list, tuple)) or isinstance(value, bool):
            raise OverrideError(f"{path.name} line 2: {found_type}.{name} is not a number or an array of numbers")
        if len(indexes) != len(shape) or any(i >= n for i, n in zip(indexes, shape)):
            wanted = "".join(f"[0..{n - 1}]" for n in shape) or "no index"
            raise OverrideError(f"{path.name} line 2: {cell!r}: {name} takes {wanted}")
        if unit is not None and name in units and not _same_unit(unit, units[name]):
            raise OverrideError(f"{path.name} line 2: {cell!r}: Basilisk gives {name} in {units[name]!r}, not "
                                f"{unit!r}; write the values in Basilisk's unit")
        if (name, indexes) in columns:
            raise OverrideError(f"{path.name} line 2: {cell!r} is there twice")
        columns.append((name, indexes))
    return columns


def _series_rows(path: Path, lines: list[list[str]], width: int) -> tuple[list[float], list[tuple[float, ...]]]:
    """The times [s] and the values of the rows after the header (from line
    3): ``width`` finite numbers each, the times rising; blank lines left
    out."""
    times: list[float] = []
    rows: list[tuple[float, ...]] = []
    for number, line in enumerate(lines, start=3):
        if not line or all(not cell.strip() for cell in line):
            continue
        if len(line) != width:
            raise OverrideError(f"{path.name} line {number}: {len(line)} values, the header has {width}")
        try:
            values = [float(cell) for cell in line]
        except ValueError:
            raise OverrideError(f"{path.name} line {number}: every value must be a number") from None
        if not all(math.isfinite(value) for value in values):
            raise OverrideError(f"{path.name} line {number}: every value must be finite")
        if times and values[0] <= times[-1]:
            raise OverrideError(f"{path.name} line {number}: the time {values[0]:g} s does not rise after "
                                f"{times[-1]:g} s")
        times.append(values[0])
        rows.append(tuple(values[1:]))
    if not rows:
        raise OverrideError(f"{path.name}: no row after the header")
    return times, rows


def _leaf(value):
    while isinstance(value, (list, tuple)) and value:
        value = value[0]
    return value


def payload_at(series: Series, index: int):
    """The payload of the row ``index`` of ``series``."""
    payload_class, _ = _payload_class(series.payload_type)
    payload = payload_class()
    values: dict = {}
    for (name, indexes), value in zip(series.columns, series.rows[index]):
        if not indexes:
            values[name] = int(value) if isinstance(getattr(payload, name), int) else value
            continue
        target: list = values.setdefault(name, _plain_copy(getattr(payload, name)))
        for i in indexes[:-1]:
            target = target[i]
        target[indexes[-1]] = int(value) if isinstance(_leaf(getattr(payload, name)), int) else value
    for name, value in values.items():
        setattr(payload, name, value)
    return payload


def _plain_copy(value):
    return [_plain_copy(item) for item in value] if isinstance(value, (list, tuple)) else value


def template_text(payload_type: str) -> str:
    """A CSV file for ``payload_type`` with every numeric field's column
    and one row of the defaults at time 0: a start for an override file."""
    payload_class, _ = _payload_class(payload_type)
    payload = payload_class()
    units = _header_units(payload_type)
    header, row = [TIME_COLUMN], ["0"]
    for name in sorted(dir(payload)):
        value: Any = getattr(payload, name, None)
        if name.startswith("_") or name in ("this", "thisown") or callable(value) or isinstance(value, bool):
            continue
        if not isinstance(_leaf(value), (int, float)) or isinstance(_leaf(value), bool):
            continue
        unit = f" ({units[name]})" if units.get(name) else ""
        for indexes in _all_indexes(_shape(value)):
            header.append(name + "".join(f"[{i}]" for i in indexes) + unit)
            item = value
            for i in indexes:
                item = item[i]
            row.append(repr(item))
    return f"# payload: {payload_type}\n" + ",".join(header) + "\n" + ",".join(row) + "\n"


def _all_indexes(shape: tuple[int, ...]) -> list[tuple[int, ...]]:
    if not shape:
        return [()]
    return [(i,) + rest for i in range(shape[0]) for rest in _all_indexes(shape[1:])]


def write_message(message, payload, time_ns: int, module_id: int) -> None:
    """Write ``payload`` into the output message ``message``: a C++
    message (``XMsg``) or a C message (``XMsg_C``, through Basilisk's
    ``XMsg_C_write``)."""
    kind = type(message).__name__
    if kind.endswith("_C"):
        from Basilisk.architecture import messaging

        getattr(messaging, f"{kind}_write")(payload, message, module_id, time_ns)
    else:
        message.write(payload, time_ns, module_id)


def _playback_class():
    from Basilisk.architecture import sysModel

    class MessagePlayback(sysModel.SysModel):
        """Takes the place of the module ``inner`` in its task (same tag,
        same priority, decision OV-5): it runs ``inner`` as before, then
        writes the row of ``series`` that holds at that time into
        ``inner``'s output message ``member``. So every reader and
        recorder of the message gets the file's value, in the same order
        as before; the other outputs of ``inner`` are as built."""

        def __init__(self, inner, member: str, series: Series):
            super().__init__()
            self.ModelTag = str(getattr(inner, "ModelTag", ""))
            self.inner = inner
            self.member = member
            self.series = series
            owner, name, item = resolve(inner, member)
            self.message = owner[item] if name is None else getattr(owner, name)
            self._payloads: dict[int, object] = {}
            self.row = -1  # the row written last

        def _payload(self, index: int):
            if index not in self._payloads:
                self._payloads[index] = payload_at(self.series, index)
            return self._payloads[index]

        def _write(self, time_ns: int) -> None:
            self.row = self.series.row_at(time_ns * 1e-9)  # [s]
            write_message(self.message, self._payload(self.row), time_ns, int(self.inner.moduleID))

        def SelfInit(self):  # noqa: N802 - Basilisk's name
            self.inner.SelfInit()

        def Reset(self, CurrentSimNanos):  # noqa: N802, N803 - Basilisk's names
            self.inner.Reset(CurrentSimNanos)
            self._write(CurrentSimNanos)

        def UpdateState(self, CurrentSimNanos):  # noqa: N802, N803 - Basilisk's names
            self.inner.UpdateState(CurrentSimNanos)
            self._write(CurrentSimNanos)

    return MessagePlayback


def MessagePlayback(inner, member: str, series: Series):  # noqa: N802 - a class, made when Basilisk is imported
    """A :class:`MessagePlayback` module (a Basilisk ``SysModel``) that
    wraps the module ``inner`` and writes ``series`` into its output
    ``member``; :func:`take_place` puts it in ``inner``'s place."""
    return _playback_class()(inner, member, series)


def take_place(task, inner, module) -> None:
    """Put ``module`` in the place of ``inner`` in ``task``'s list of
    models, with ``inner``'s priority: Basilisk then calls ``module``
    where it called ``inner``. The task's Python list keeps ``inner``, so
    the pipeline still finds ``inner``'s class and messages by its tag."""
    from Basilisk.architecture import sys_model_task

    models = task.TaskData.TaskModels
    for position in range(len(models)):
        pair = models[position]
        if int(pair.ModelPtr.moduleID) == int(inner.moduleID):
            replacement = sys_model_task.ModelPriorityPair()
            replacement.ModelPtr = module
            replacement.CurrentModelPriority = pair.CurrentModelPriority
            models[position] = replacement
            task.overrideModules = [*getattr(task, "overrideModules", []), module]  # kept alive with the task
            return
    raise OverrideError(f"{getattr(inner, 'ModelTag', '')} is not in the task {getattr(task, 'Name', '')}")


# A module override's failure while the simulation steps, kept for the
# service: Basilisk turns the exception into a bare RuntimeError.
_FAILURES: list[str] = []


def take_failure() -> str | None:
    """The last module override failure since the last call, or None."""
    return _FAILURES.pop() if _FAILURES else None


def payload_fields(payload) -> dict:
    """The numeric fields of ``payload`` as a dict of numbers and lists."""
    fields = {}
    for name in dir(payload):
        if name.startswith("_") or name in ("this", "thisown"):
            continue
        value = getattr(payload, name, None)
        if callable(value) or isinstance(value, bool):
            continue
        leaf = _leaf(value)
        if isinstance(leaf, (int, float)) and not isinstance(leaf, bool):
            fields[name] = _plain_copy(value) if isinstance(value, (list, tuple)) else value
    return fields


def read_message(reader):
    """The payload that the input ``reader`` reads (a C++ reader or a C
    message), or None when it is not linked."""
    from Basilisk.architecture import messaging

    kind = type(reader).__name__
    if kind.endswith("_C"):
        if not getattr(messaging, f"{kind}_isLinked")(reader):
            return None
        return getattr(messaging, f"{kind}_read")(reader)
    if not reader.isLinked():
        return None
    return reader()


def _payload_type_of(message) -> str:
    """``XMsgPayload`` of a message object (``XMsg``, ``XMsg_C``, ``XMsgReader``)."""
    kind = type(message).__name__
    for end in ("Reader", "_C"):
        kind = kind.removesuffix(end)
    return f"{kind}Payload"


def fields_payload(payload_type: str, fields: dict, what: str):
    """A payload of ``payload_type`` from ``fields`` (see
    :func:`payload_fields`). Raises ``ValueError`` naming the field."""
    payload_class, _ = _payload_class(payload_type)
    payload = payload_class()
    known = payload_fields(payload)
    if not isinstance(fields, dict):
        raise ValueError(f"{what}: give a dict of {payload_type}'s fields, got {type(fields).__name__}")
    for name, value in fields.items():
        if name not in known:
            raise ValueError(f"{what}: {payload_type} has no field {name!r}; its fields: {', '.join(sorted(known))}")
        flat = _flatten(value)
        if _shape(value) != _shape(known[name]) or not all(_is_number(item) and math.isfinite(item) for item in flat):
            raise ValueError(f"{what}: {payload_type}.{name} takes {known[name]!r}'s shape of finite numbers, got "
                             f"{value!r}")
        setattr(payload, name, value)
    return payload


def _adapter_class():
    from Basilisk.architecture import sysModel

    class ModuleAdapter(sysModel.SysModel):
        """Takes the place of the module ``inner`` in its task (decision
        OV-11): at each step it reads ``inner``'s input messages, calls the
        plugin's function and writes ``inner``'s output messages. ``inner``
        does not run (only its ``SelfInit``, which sets up its C
        messages)."""

        def __init__(self, inner, declared):
            super().__init__()
            self.ModelTag = str(getattr(inner, "ModelTag", ""))
            self.inner = inner
            self.declared = declared
            self.state: dict = {}
            self.readers = {name: _member(inner, name) for name in declared.inputs}
            self.writers = {name: _member(inner, name) for name in declared.outputs}
            self.calls = 0

        def SelfInit(self):  # noqa: N802 - Basilisk's name
            self.inner.SelfInit()

        def Reset(self, CurrentSimNanos):  # noqa: N802, N803 - Basilisk's names
            self.state = {}
            self.UpdateState(CurrentSimNanos)

        def UpdateState(self, CurrentSimNanos):  # noqa: N802, N803 - Basilisk's names
            time_s = CurrentSimNanos * 1e-9  # [s]
            where = f"the plugin's module override {self.declared.key} (in place of {self.ModelTag}) at {time_s:g} s"
            try:
                inputs = {}
                for name, reader in self.readers.items():
                    payload = read_message(reader)
                    inputs[name] = None if payload is None else payload_fields(payload)
                result = self.declared.function(time_s, inputs, self.state)
                if len(self.writers) == 1 and isinstance(result, dict) and set(result) - set(self.writers):
                    result = {next(iter(self.writers)): result}  # one output: its fields alone
                if not isinstance(result, dict) or set(result) - set(self.writers):
                    raise ValueError(f"returned {sorted(result) if isinstance(result, dict) else type(result)}; "
                                     f"give a dict of the outputs {', '.join(self.writers)}")
                for name, message in self.writers.items():
                    payload = fields_payload(_payload_type_of(message), result.get(name, {}), name)
                    write_message(message, payload, CurrentSimNanos, int(self.inner.moduleID))
                self.calls += 1
            except Exception as error:
                text = f"{where} failed: {type(error).__name__}: {error}"
                _FAILURES.append(text)
                raise RuntimeError(text) from error

    return ModuleAdapter


def ModuleAdapter(inner, declared):  # noqa: N802 - a class, made when Basilisk is imported
    """A :class:`ModuleAdapter` module for the plugin declaration
    ``declared`` (``plugins.ModuleOverride``) in place of ``inner``."""
    return _adapter_class()(inner, declared)


def _member(obj, member: str):
    owner, name, item = resolve(obj, member)
    return owner[item] if name is None else getattr(owner, name)


def modules_by_tag(sim) -> dict[str, tuple[object, object]]:
    """``tag -> (module, task)`` of the modules that ``AddModelToTask``
    keeps in ``sim.TaskList`` (the first of a repeated tag)."""
    found: dict[str, tuple[object, object]] = {}
    for task in getattr(sim, "TaskList", ()):
        for model in getattr(task, "TaskModels", ()):
            found.setdefault(str(getattr(model, "ModelTag", "")), (model, task))
    return found


def resolve(obj, member: str):
    """``(owner, name, index)`` of the attribute path ``member`` of
    ``obj`` ("a.b[0].c"): ``owner.name`` (``[index]`` when the last part
    has one) is the attribute. Raises ``AttributeError`` or
    ``IndexError``."""
    parts = member.split(".")
    for number, part in enumerate(parts):
        match = _PART.match(part)
        if match is None:
            raise AttributeError(f"{part!r} is not an attribute name")
        name, indexes = match.group(1), _indexes(match.group(2))
        if not hasattr(obj, name):
            raise AttributeError(name)
        last = number == len(parts) - 1
        if last and not indexes:
            return obj, name, None
        value = getattr(obj, name)
        for depth, i in enumerate(indexes):
            if last and depth == len(indexes) - 1:
                if i >= len(value):
                    raise IndexError(f"{name}[{i}]: it has {len(value)} items")
                return value, None, i
            value = value[i]
        obj = value
    raise AttributeError(member)


def _where(index: int, override) -> str:
    return f"overrides[{index}] ({override.target})"


def _public_names(obj) -> list[str]:
    return sorted(name for name in dir(obj) if not name.startswith("_") and name not in ("this", "thisown"))


def _close_names(name: str, names: list[str]) -> str:
    import difflib

    close = difflib.get_close_matches(name, names, n=3)
    return f"; close: {', '.join(close)}" if close else ""


def _module_of(modules: dict, index: int, override):
    if override.module not in modules:
        tags = sorted(modules)
        raise OverrideError(f"{_where(index, override)}: the build makes no module {override.module!r}"
                            f"{_close_names(override.module, tags)} -- Run › Pipeline lists the modules")
    return modules[override.module]


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def apply_value(modules: dict, index: int, override) -> dict:
    """Set one value override; returns its record."""
    module, _ = _module_of(modules, index, override)
    holder, member = step_modules.owner_of(module, override.member)
    twin = holder if isinstance(holder, step_modules.Twin) else None
    if twin is not None and hasattr(twin._python, re.split(r"[.\[]", member)[0]):
        holder = twin.python_settings()
    try:
        owner, name, item = resolve(holder, member)
    except (AttributeError, IndexError) as error:
        first = override.member.split(".")[0].split("[")[0]
        raise OverrideError(f"{_where(index, override)}: {type(module).__name__} has no attribute "
                            f"{override.member!r} ({error}){_close_names(first, _public_names(module))}") from None
    before = owner[item] if name is None else getattr(owner, name)
    before_plain = _plain_copy(before) if isinstance(before, (list, tuple)) else before
    given = override.value
    if isinstance(before_plain, list):
        flat = _flatten(before_plain)
        values = given if isinstance(given, list) else [given]
        if not all(_is_number(v) for v in flat) or len(values) != len(flat):
            raise OverrideError(f"{_where(index, override)}: the attribute holds {len(flat)} numbers "
                                f"({before_plain!r}); give a list of {len(flat)}")
        new = _shaped(values, before_plain)
    elif _is_number(before_plain):
        if isinstance(given, list):
            raise OverrideError(f"{_where(index, override)}: the attribute holds one number ({before_plain!r}); "
                                "give one number, not a list")
        if isinstance(before_plain, int) and given != int(given):
            raise OverrideError(f"{_where(index, override)}: the attribute is a whole number ({before_plain!r}); "
                                f"got {given!r}")
        new = int(given) if isinstance(before_plain, int) else float(given)
    else:
        raise OverrideError(f"{_where(index, override)}: the attribute is a {type(before).__name__}, not a number "
                            "or a list of numbers -- only numbers can be overridden")
    if name is None:
        owner[item] = new
        after = owner[item]
    else:
        setattr(owner, name, new)
        after = getattr(owner, name)
    if twin is not None and holder is not twin:
        twin.take_settings()
    after = _plain_copy(after) if isinstance(after, (list, tuple)) else after
    if _flatten(after if isinstance(after, list) else [after]) != _flatten(new if isinstance(new, list) else [new]):
        raise OverrideError(f"{_where(index, override)}: the attribute reads back {after!r} after it was set to "
                            f"{new!r} -- Basilisk does not take the value this way")
    build_journal.record(module, override.member, after, build_journal.OVERRIDE,
                         f"overrides[{index}]: {override.reason}")
    return {"kind": "value", "target": override.target, "before": before_plain, "after": after,
            "reason": override.reason}


def _flatten(value) -> list:
    if isinstance(value, (list, tuple)):
        return [item for part in value for item in _flatten(part)]
    return [value]


def _shaped(values: list, like: list):
    flat = iter(float(v) if isinstance(_leaf(like), float) else v for v in values)

    def build(model):
        return [build(item) for item in model] if isinstance(model, list) else next(flat)

    return build(like)


def apply_message(sim, modules: dict, found: dict, index: int, override, base_dir: Path, end_s: float) -> dict:
    """Drive one output message from its CSV file; returns its record and
    keeps the playback module in it (``record["module"]``)."""
    module, task = _module_of(modules, index, override)
    key = override.module
    entry = found["modules"].get(key, {})
    message = override.member
    if message not in entry.get("outputs", ()):
        outputs = list(entry.get("outputs", ()))
        raise OverrideError(f"{_where(index, override)}: {key} has no output message {message!r}; its outputs: "
                            f"{', '.join(outputs) or 'none'}")
    payload_type = entry.get("payloads", {}).get(message, "")
    readers = [connection["target"] for connection in found["connections"]
               if connection["source"] == [key, message]]
    if not readers:
        raise OverrideError(f"{_where(index, override)}: no module reads {message} through a subscription -- "
                            f"{key} uses the value inside itself, so a file cannot replace it")
    path = Path(override.file)
    if not path.is_absolute():
        path = base_dir / path
    try:
        series = read_series(path, payload_type)
    except OverrideError as error:
        raise OverrideError(f"{_where(index, override)}: {error}") from None
    if series.times_s[0] > 0.0:
        raise OverrideError(f"{_where(index, override)}: {path.name} starts at {series.times_s[0]:g} s; give a "
                            "row at time 0")
    if series.times_s[-1] < end_s - 1e-9:  # [s]
        raise OverrideError(f"{_where(index, override)}: {path.name} ends at {series.times_s[-1]:g} s, the run at "
                            f"{end_s:g} s; give a row at or after the end")
    playback = MessagePlayback(module, message, series)
    take_place(task, module, playback)
    build_journal.record(module, message, f"{path.name} ({len(series.rows)} rows)", build_journal.OVERRIDE,
                         f"overrides[{index}]: {override.reason}")
    return {"kind": "message", "target": override.target, "file": str(path), "sha256": _sha256(path),
            "payload": payload_type, "rows": len(series.rows), "readers": [f"{k}.{m}" for k, m in readers],
            "reason": override.reason, "module": playback}


def apply_module(modules: dict, found: dict, index: int, override) -> dict:
    """Put a plugin's function in the place of one module; returns its
    record, with the adapter (``record["module"]``)."""
    from .. import plugins

    module, task = _module_of(modules, index, override)
    try:
        declared = plugins.module_override(override.plugin)
    except plugins.PluginError as error:
        raise OverrideError(f"{_where(index, override)}: {error}") from None
    entry = found["modules"].get(override.module, {})
    for what, names, have in (("input", declared.inputs, entry.get("inputs", ())),
                              ("output", declared.outputs, entry.get("outputs", ()))):
        missing = [name for name in names if name not in have]
        if missing:
            raise OverrideError(f"{_where(index, override)}: {declared.key} names the {what} message(s) "
                                f"{', '.join(missing)}, which {override.module} does not have; its {what}s: "
                                f"{', '.join(have) or 'none'}")
    read_elsewhere = sorted({connection["source"][1] for connection in found["connections"]
                             if connection["source"][0] == override.module
                             and connection["source"][1] not in declared.outputs})
    if read_elsewhere:
        raise OverrideError(f"{_where(index, override)}: other modules read {', '.join(read_elsewhere)} of "
                            f"{override.module}, which {declared.key} does not write -- the plugin must write "
                            "every output that is read")
    for name in declared.outputs:
        payload = entry.get("payloads", {}).get(name, "")
        try:
            _payload_class(payload)
        except OverrideError as error:
            raise OverrideError(f"{_where(index, override)}: {name}: {error}") from None
    adapter = ModuleAdapter(module, declared)
    take_place(task, module, adapter)
    from .. import plugins as plugin_registry

    plugin = next((p for p in plugin_registry.loaded() if p.name == declared.plugin), None)
    build_journal.record(module, "(module)", declared.key, build_journal.OVERRIDE,
                         f"overrides[{index}]: {override.reason}")
    return {"kind": "module", "target": override.target, "plugin": declared.key,
            "distribution": getattr(plugin, "distribution", ""), "version": getattr(plugin, "version", ""),
            "inputs": list(declared.inputs), "outputs": list(declared.outputs), "reason": override.reason,
            "module": adapter}


def apply(sim, overrides: list, base_dir: str | Path, end_s: float, snapshot=None) -> list[dict]:
    """Apply ``overrides`` (``scenario.overrides``) to the built ``sim``;
    returns one record per override, in order. ``base_dir``: the folder
    of a relative file; ``end_s``: the end of the run [s]. Values come
    first, then messages. Raises :class:`OverrideError`."""
    if not overrides:
        return []
    modules = modules_by_tag(sim)
    records: list[dict | None] = [None] * len(overrides)
    for index, override in enumerate(overrides):
        if override.kind == "value":
            records[index] = apply_value(modules, index, override)
    if any(override.kind != "value" for override in overrides):
        from . import pipeline

        found = snapshot if snapshot is not None else pipeline.snapshot(sim)
        for index, override in enumerate(overrides):
            if override.kind == "message":
                records[index] = apply_message(sim, modules, found, index, override, Path(base_dir), end_s)
            elif override.kind == "module":
                records[index] = apply_module(modules, found, index, override)
    return [record for record in records if record is not None]


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def provenance(records: list[dict]) -> list[dict]:
    """The records as plain data for the run's provenance (no module)."""
    return [{key: value for key, value in record.items() if key != "module"} for record in records]
