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
"""The simulation's modules and their connections, as plain data
(``docs/developer/transparency-design.md`` section 5.3 item 2; slices
TR-R1a-06, TR-R2-01, TR-R2-02, TR-R2-10 and TR-R2-11, decisions TR-16,
TR-86, TR-87, TR-89 and TR-91).

:func:`snapshot` reads Basilisk's own ``GetMessageConnectionGraph`` (public
API since Basilisk 2.11; the framework is not changed) once and keeps, for
each module: its ModelTag, class, process, task, task period and rate,
priorities, execution index, and the names and payload types of its input
and output messages; and each connection between an output and an input.
The series lineage (``engine.lineage``) takes the task and priority of a
series' module from it; release R2's pipeline page reads the same data.
:func:`in_order` gives the modules in execution order. :func:`with_owners`
adds each module's spacecraft and device, and marks flight software;
:func:`by_spacecraft` groups the modules. :func:`read_attributes` and
:func:`read_payload` give a module's attributes and a message's payload as
plain data, and do not change the simulation; where Basilisk's C header
of the payload or of the module's configuration is vendored, each field
also has its C type, unit and description.

The cost is a few milliseconds for the templates (about 15 ms for 38
modules); the service makes it once per run, when the results are first
read, not at each step.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager

from ..fsw_export import catalog, cdecl
from . import controller_extension

_GRAPH_LOCK = threading.Lock()


@contextmanager
def _objects_kept_alive():
    """Keep each object that Basilisk's message walk meets alive until the
    graph is made (decision PG-1). The walk marks the objects it has seen
    by ``id()``, and each attribute read gives a new SWIG proxy that is
    freed after its visit. The next proxy can then reuse the address and
    is taken as seen, so a vector of messages (SPICE's
    ``planetStateOutMsgs``) was left out now and then, depending on the
    memory layout. A proxy that is kept alive has an id of its own."""
    try:
        from Basilisk.utilities import SimulationBaseClass as walker
    except ImportError:  # no Basilisk: a simulation double gives its own graph
        walker = None
    if not hasattr(walker, "_walkMessageLeaves"):
        yield
        return
    kept: list = []

    def kept_id(obj, _id=id):
        kept.append(obj)
        return _id(obj)

    with _GRAPH_LOCK:
        before = walker.__dict__.get("id")
        walker.id = kept_id
        try:
            yield
        finally:
            if before is None:
                del walker.id
            else:
                walker.id = before
            kept.clear()


def snapshot(sim) -> dict:
    """``{"modules": {key: module}, "connections": [...], "unresolved":
    [...]}`` of the built simulation ``sim`` (a ``SimBaseClass``).

    Each module: ``key`` (its tag; a second module with the same tag is
    kept under ``tag#2``), ``tag``, ``class`` and ``class_module`` (the
    Python class of the module object, ``""`` when it is not found),
    ``process``, ``process_priority``, ``task``, ``task_priority``,
    ``task_period_s``, ``rate_hz`` (0 for a period of 0), ``priority``,
    ``index`` (the execution index), ``inputs`` and ``outputs`` (message
    names) and ``payloads`` (message name to payload type). Each
    connection: ``source`` and ``target`` (``[key, message]``) and
    ``payload``. ``unresolved``: the ``[key, message]`` of each linked
    input whose source is not a module of the graph. Recorders are left
    out."""
    with _objects_kept_alive():
        graph = sim.GetMessageConnectionGraph(includeRecorders=False)
    classes = _classes_by_task(sim)
    seen: dict[tuple[str, str], int] = {}  # (task, tag) -> modules found so far
    modules: dict[str, dict] = {}
    owners: dict[str, tuple[str, str]] = {}  # endpoint id -> (key, message)
    for record in graph.get("modules", ()):
        tag, task = record["tag"], record.get("taskName", "")
        key, n = tag, 1
        while key in modules:
            n += 1
            key = f"{tag}#{n}"
        nth = seen.get((task, tag), 0)
        seen[(task, tag)] = nth + 1
        found = classes.get((task, tag), [])
        class_name, class_module = found[nth] if nth < len(found) else ("", "")
        period_s = float(record.get("taskPeriod", 0.0))  # [s]
        inputs, outputs = tuple(record.get("inputs", ())), tuple(record.get("outputs", ()))
        modules[key] = {"key": key, "tag": tag, "class": class_name, "class_module": class_module,
                        "process": record.get("processName", ""),
                        "process_priority": int(record.get("processPriority", 0)),
                        "task": task, "task_priority": int(record.get("taskPriority", 0)),
                        "task_period_s": period_s, "rate_hz": 1.0 / period_s if period_s > 0.0 else 0.0,  # [Hz]
                        "priority": int(record.get("modelPriority", 0)), "index": int(record.get("executionIndex", 0)),
                        "inputs": sorted({endpoint.get("name", "") for endpoint in inputs}),
                        "outputs": sorted({endpoint.get("name", "") for endpoint in outputs}),
                        "payloads": {endpoint.get("name", ""): endpoint.get("payloadType", "")
                                     for endpoint in inputs + outputs}}
        for endpoint in outputs + inputs:
            owners[endpoint.get("id", "")] = (key, endpoint.get("name", ""))
    connections = []
    for edge in graph.get("edges", ()):
        source, target = owners.get(edge.get("source", "")), owners.get(edge.get("target", ""))
        if source is not None and target is not None:
            connections.append({"source": list(source), "target": list(target),
                                "payload": edge.get("payloadType", "")})
    unresolved = [list(owners[endpoint["id"]]) for endpoint in graph.get("unresolvedInputs", ())
                  if endpoint.get("id", "") in owners]
    return {"modules": modules, "connections": connections, "unresolved": unresolved}


def _classes_by_task(sim) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """``(task, tag) -> [(class name, class module), ...]`` of the module
    objects that ``AddModelToTask`` keeps in ``sim.TaskList``, in the
    task's execution order (higher priority first; the order of addition
    for the same priority, as Basilisk runs them). Empty when the
    simulation keeps no task list."""
    found: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for task in getattr(sim, "TaskList", ()):
        models = list(getattr(task, "TaskModels", ()))
        priorities = list(getattr(task, "TaskModelPriorities", ()))
        if len(priorities) == len(models):
            models = [model for _, model in sorted(enumerate(models), key=lambda pair: -priorities[pair[0]])]
        for model in models:
            tag = getattr(model, "ModelTag", "")
            kind = type(model)
            found.setdefault((getattr(task, "Name", ""), tag), []).append((kind.__name__, kind.__module__))
    return found


def in_order(found: dict) -> list[dict]:
    """The modules of a snapshot in execution order."""
    return sorted(found.get("modules", {}).values(), key=lambda module: module.get("index", 0))


#: The modules that belong to no spacecraft: the environment, the
#: ephemerides and the ground stations. An exact tag, or a prefix that
#: ends with ``_`` (slice TR-R2-02, decision TR-87).
SHARED_TAGS = ("SpiceInterfaceData", "eclipse", "magneticFieldWMM", "magneticFieldCenteredDipole", "msisAtmosphere", "spaceWeatherData",
               "tabularAtmosphere", "jacchiaRobertsAtmosphere", "zeroWind", "midStepOrientation_", "groundStation_", "geodeticAccess_")

#: Tag prefixes that come before the spacecraft's name, and the device
#: that they name.
PREFIXED_DEVICES = {"geodeticProxy_": "geodeticProxy", "midStepState_": "midStepState"}  # midStepState: dp87, rkf78, rkf45

#: SpaceMissionStudio's own module classes that do the work of flight
#: software (guidance and control); every ``Basilisk.fswAlgorithms``
#: module is flight software too.
SMS_FLIGHT_SOFTWARE = frozenset({
    "StationKeepingController", "ConstantFrameThrustController", "PhasingKeepingController",
    "GeoStationKeepingController", "LibrationStationKeepingController", "RoeFormationController", "FormationControlBridge", "_CommsPointingArbitrator",
    "designedController"})


def owner_of(tag: str, spacecraft: list[str] | tuple[str, ...]) -> dict:
    """``{"spacecraft": name, "device": device, "shared": bool}`` of the
    module ``tag``, from the tag's form (decision TR-87):

    - the spacecraft's name alone is its hub (device ``hub``);
    - ``<name>_<device>`` and ``<name><Device>`` (an upper-case letter
      after the name) are its devices; the longest name that fits wins;
    - a prefix of ``PREFIXED_DEVICES`` and then the name is that device;
    - a tag of ``SHARED_TAGS`` is shared (no spacecraft; the device is
      the tag).

    Any other tag has no owner: ``spacecraft`` and ``device`` are empty
    and ``shared`` is false."""
    for prefix, device in PREFIXED_DEVICES.items():
        if tag.startswith(prefix) and tag[len(prefix):] in spacecraft:
            return {"spacecraft": tag[len(prefix):], "device": device, "shared": False}
    for name in sorted(spacecraft, key=len, reverse=True):
        if tag == name:
            return {"spacecraft": name, "device": "hub", "shared": False}
        rest = tag[len(name):]
        if tag.startswith(name) and rest[:1] == "_" and len(rest) > 1:
            return {"spacecraft": name, "device": rest[1:], "shared": False}
        if tag.startswith(name) and rest[:1].isupper():
            return {"spacecraft": name, "device": rest, "shared": False}
    if any(tag == shared or (shared.endswith("_") and tag.startswith(shared)) for shared in SHARED_TAGS):
        return {"spacecraft": "", "device": tag, "shared": True}
    return {"spacecraft": "", "device": "", "shared": False}


def is_flight_software(module: dict) -> bool:
    """True for a module of Basilisk's ``fswAlgorithms`` and for one of
    SpaceMissionStudio's own flight software classes."""
    return (module.get("class_module", "").startswith("Basilisk.fswAlgorithms")
            or module.get("class", "") in SMS_FLIGHT_SOFTWARE)


def with_owners(found: dict, spacecraft: list[str] | tuple[str, ...]) -> dict:
    """A copy of the snapshot ``found`` in which each module also has
    ``spacecraft``, ``device``, ``shared`` (:func:`owner_of`) and
    ``flight_software`` (:func:`is_flight_software`)."""
    modules = {key: {**module, **owner_of(module.get("tag", key), spacecraft),
                     "flight_software": is_flight_software(module)}
               for key, module in found.get("modules", {}).items()}
    return {**found, "modules": modules}


def by_spacecraft(found: dict) -> dict[str, list[dict]]:
    """The modules of a snapshot made by :func:`with_owners`, in groups by
    spacecraft and in execution order. Shared modules, and modules
    without an owner, are under ``""``."""
    groups: dict[str, list[dict]] = {}
    for module in in_order(found):
        groups.setdefault(module.get("spacecraft", ""), []).append(module)
    return groups


def has_output(found: dict, tag: str, message: str) -> bool:
    """True when the module ``tag`` of a snapshot writes ``message`` (a list
    message such as ``envOutMsgs`` matches each of its items)."""
    module = found.get("modules", {}).get(tag)
    if module is None:
        return False
    return any(name == message or name.startswith(message + "[") for name in module["outputs"])


# --- The attribute and payload reader (slice TR-R2-10) ---------------------
#
# read_attributes and read_payload give a module's attributes and a
# message's payload as plain data, for the module inspector of release R2
# and the message reader of release R5. Each entry is a dict:
#
#   name   the attribute or field name ("[0]" for an item of a list);
#   value  plain Python: bool, int, float, str, None, or nested lists of
#          these; None for an object (see fields); a str (the repr) for an
#          uncommon type;
#   type   the Python type name of the value as read ("float", "list",
#          "DoubleVector", "HubEffector", ...; "" when the get fails);
#   note   "" or a short reason: the repr of an uncommon type, a shortened
#          list, a depth limit, or an error;
#   fields the entries of a nested object, or of a list of objects ([] for
#          other values);
#   c_type the C type as the header declares it ("double[3]");
#   unit   the unit of the header comment, without the brackets ("m",
#          "rad/sec", "-");
#   doc    the rest of the header comment, a short description.
#
# Slice TR-R2-11 adds c_type, unit and doc from Basilisk's C headers, as
# fsw_export vendors them (fsw_export.cdecl.vendored_struct). The header
# of an object is found by its class: a payload class XMsgPayload has the
# struct XMsgPayload; a flight software module of the export catalog (the
# class X of Basilisk.fswAlgorithms.X) has its configuration struct. A
# nested object (mrpFeedback.rwConfigParams) is found the same way. When
# a header is found, the fields come in its order; a field that the header
# declares and the object does not have gives an entry with a note; the
# other attributes follow in their usual order. Messages and pointers of
# the header are left out, as always. Without a header, c_type, unit and
# doc are "".

_MAX_DEPTH = 2  # levels of nested objects below the object that is read
_MAX_ITEMS = 256  # items of one list level
_MAX_REPR = 200  # characters of a repr
_SKIPPED_NAMES = frozenset({"this", "thisown"})
# The ends of Basilisk's message class names: XMsg, XMsg_C, XMsgReader, XMsgWriter,
# XMsgRecorder, XMsgOutMsgsPtrVector, XMsgInMsgsVector. Payloads (XMsgPayload) are read.
_MESSAGE_CLASS_ENDS = ("Msg", "Msg_C", "MsgReader", "MsgWriter", "MsgRecorder",
                       "MsgVector", "MsgPtrVector", "MsgsVector", "MsgsPtrVector")
# Left out by class: the logger of each module (no parameter; SWIG leaks its level map on each read).
_LEFT_OUT_CLASSES = frozenset({"BSKLogger", "SwigPyObject", "module"})


def read_attributes(obj, *, depth: int = _MAX_DEPTH, max_items: int = _MAX_ITEMS) -> list[dict]:
    """The entries of the public attributes of ``obj`` (a module object,
    or any object), in the order of ``dir``. For a flight software module
    with a vendored header, the fields of its configuration struct come
    first, in the order of the header, with their C types and units.

    Left out: names that start with ``_``, ``this`` and ``thisown``,
    methods and other callables, message objects (the snapshot has them),
    SWIG pointers without a proxy class and the Basilisk logger. A nested
    object is read to ``depth`` levels. The read only gets attributes (for
    a SWIG object, the getter of a C++ member); it calls no method, so the
    simulation does not change. An attribute that
    cannot be read gives an entry with a note; the read continues."""
    return _entries(obj, depth, max_items)


def read_payload(source, *, depth: int = _MAX_DEPTH, max_items: int = _MAX_ITEMS) -> list[dict]:
    """The entries of the fields of a message payload.

    ``source`` is an output message (``XMsg``), an input message
    (``XMsgReader``), a C message (``XMsg_C``) or a payload. A C++
    output message is read only when it is linked: its ``read`` links an
    unlinked message, and some modules then write it, which changes the
    run. A C message is read through its payload pointer, not through
    its ``read`` (that copies the payload into the message). The fields
    are in the order of the vendored C header of the payload, with their
    C types and units, when there is one; else in declaration order when
    the payload class gives it (``__fields__``), else in the order of
    ``dir``.

    Raises ``ValueError`` when the source cannot be read without a change
    to the simulation (an unlinked input or output message)."""
    payload = _payload_of(source)
    return _entries(payload, depth, max_items, names=_field_names(payload))


def _payload_of(source):
    """The payload object of ``source`` (see :func:`read_payload`)."""
    kind = type(source).__name__
    if hasattr(source, "payloadPointer"):  # a C message
        payload = source.payloadPointer
        if payload is None:
            raise ValueError(f"{kind} is not linked: it has no payload")
        return payload
    if callable(source) and callable(getattr(source, "isLinked", None)):  # an input message
        if not source.isLinked():
            raise ValueError(f"{kind} is not linked: Basilisk stops on a read of an unlinked input")
        return source()
    if callable(getattr(source, "read", None)):  # an output message
        if not callable(getattr(source, "isLinked", None)) or not source.isLinked():
            raise ValueError(f"{kind} is not linked: a read would link it and change the run")
        return source.read()
    return source


def _field_names(payload) -> list[str] | None:
    """The field names of a payload in declaration order (the class
    method ``__fields__`` of newer Basilisk builds), or None."""
    fields = getattr(type(payload), "__fields__", None)
    try:
        return [str(name) for name in fields()] if callable(fields) else None
    except Exception:  # noqa: BLE001 - the names are optional; dir gives them too
        return None


def _entries(obj, depth: int, max_items: int, names: list[str] | None = None) -> list[dict]:
    """The entries of the attributes ``names`` of ``obj`` (default: the
    public names of ``dir``), in the order of the C header when one is
    found."""
    if names is None:
        try:
            names = dir(obj)
        except Exception:  # noqa: BLE001 - a broken __dir__ gives no entries
            return []
    declared = _declared_fields(obj)
    entries = []
    for name, missing in _in_header_order(names, declared):
        if name.startswith("_") or name in _SKIPPED_NAMES:
            continue
        field = declared.get(name)
        if missing:
            entries.append(_entry(name, None, "", _NOT_ON_OBJECT, field=field))
            continue
        try:
            value = getattr(obj, name)
        except Exception as error:  # noqa: BLE001 - one attribute must not stop the read
            entries.append(_entry(name, None, "", f"not read: {_error_text(error)}", field=field))
            continue
        if _is_left_out(value):
            continue
        entries.append(_read_value(name, value, depth, max_items, field))
    return entries


_NOT_ON_OBJECT = "not on the object: only the C header declares it"


def _struct_name(cls) -> str:
    """The name of the C struct of the class ``cls``, or ``""``: the
    class name of a payload (``XMsgPayload``), the configuration struct of
    a flight software module of the export catalog (the class ``X`` of
    ``Basilisk.fswAlgorithms.X``)."""
    name = getattr(cls, "__name__", "")
    if name.endswith("MsgPayload"):
        return name
    module = catalog.MODULES.get(name)
    if module is not None and getattr(cls, "__module__", "") in (
            f"Basilisk.fswAlgorithms.{name}", f"{controller_extension.PACKAGE}.{name}"):
        return module.config_struct
    return ""


def _declared_fields(obj) -> dict:
    """``{name: cdecl.Field}`` of the C struct of ``obj`` in the order of
    its vendored header; ``{}`` when there is no such header."""
    struct = _struct_name(type(obj))
    return {field.name: field for field in cdecl.vendored_struct(struct)} if struct else {}


def _in_header_order(names: list[str], declared: dict) -> list[tuple[str, bool]]:
    """``(name, missing)`` pairs: the fields of the header first, in its
    order, then the other ``names`` in their order. ``missing`` is True
    for a field of the header that is not in ``names``; messages and
    pointers of the header are left out when missing."""
    if not declared:
        return [(name, False) for name in names]
    present = set(names)
    ordered = [(name, name not in present) for name, field in declared.items()
               if name in present or not (field.is_message or field.pointer)]
    return ordered + [(name, False) for name in names if name not in declared]


def _is_left_out(value) -> bool:
    """True for a value that the reader does not show: a message, a
    callable, a SWIG pointer without a proxy class, a module or a
    Basilisk logger."""
    kind = type(value).__name__
    return kind.endswith(_MESSAGE_CLASS_ENDS) or kind in _LEFT_OUT_CLASSES or callable(value)


def _entry(name: str, value, kind: str, note: str = "", fields: list | None = None, *,
           field: cdecl.Field | None = None) -> dict:
    """One entry; ``field`` is the declaration of the C header, if any."""
    return {"name": name, "value": value, "type": kind, "note": note, "fields": fields or [],
            "c_type": field.declared_type if field else "", "unit": field.unit if field else "",
            "doc": field.description if field else ""}


def _read_value(name: str, value, depth: int, max_items: int, field: cdecl.Field | None = None) -> dict:
    """The entry of one value; an error gives an entry with a note."""
    kind = type(value).__name__
    try:
        plain, note, fields = _convert(value, depth, max_items)
    except Exception as error:  # noqa: BLE001 - one value must not stop the read
        return _entry(name, None, kind, f"not read: {_error_text(error)}", field=field)
    return _entry(name, plain, kind, note, fields, field=field)


def _convert(value, depth: int, max_items: int) -> tuple:
    """``(plain value, note, fields)`` of ``value`` (the rules of the
    section comment above)."""
    if value is None or isinstance(value, (bool, str)):
        return value, "", []
    if isinstance(value, int):
        return int(value), "", []
    if isinstance(value, float):
        return float(value), "", []
    if _is_scalar_array(value):  # a NumPy scalar or 0-d array
        return _convert(value.item(), depth, max_items)
    if _is_sequence(value):
        return _convert_sequence(value, depth, max_items)
    if _is_object(value):
        if depth <= 0:
            return None, "not read: nested deeper than the depth limit", []
        return None, "", _entries(value, depth - 1, max_items)
    return _repr(value), f"shown as repr: uncommon type {type(value).__name__}", []


def _convert_sequence(value, depth: int, max_items: int) -> tuple:
    """A list, tuple, NumPy array or SWIG vector as a plain list; a list
    of objects as fields ``[0]``, ``[1]``, ...; a column (n x 1, as SWIG
    gives an Eigen vector) as a flat list."""
    total = len(value)
    items = []
    for item in value:
        if len(items) == max_items:
            break
        items.append(item)
    notes = [f"first {max_items} of {total} items"] if total > max_items else []
    if any(_is_object(item) for item in items):
        return None, "; ".join(notes), [_read_value(f"[{n}]", item, depth, max_items) for n, item in enumerate(items)]
    plain = []
    for item in items:
        converted, note, _ = _convert(item, depth, max_items)
        plain.append(converted)
        if note and note not in notes:
            notes.append(note)
    if plain and all(isinstance(item, list) and len(item) == 1 for item in plain):
        plain = [item[0] for item in plain]
    return plain, "; ".join(notes), []


def _is_scalar_array(value) -> bool:
    return hasattr(value, "item") and hasattr(value, "dtype") and getattr(value, "shape", None) == ()


def _is_sequence(value) -> bool:
    """True for a list, tuple, NumPy array or SWIG vector (not a str,
    bytes, dict or set)."""
    if isinstance(value, (str, bytes, bytearray, dict, set, frozenset)):
        return False
    if isinstance(value, (list, tuple)):
        return True
    return hasattr(value, "__len__") and hasattr(value, "__getitem__") and hasattr(value, "__iter__")


def _is_object(value) -> bool:
    """True for an object whose attributes the reader reads: a SWIG proxy
    or a Python object with a ``__dict__`` (not a class, function or
    module)."""
    if isinstance(value, type) or callable(value) or type(value).__name__ == "module":
        return False
    return hasattr(value, "this") or hasattr(value, "__dict__")


def _repr(value) -> str:
    try:
        text = repr(value)
    except Exception as error:  # noqa: BLE001 - a broken __repr__
        return f"<{type(value).__name__}: repr failed: {_error_text(error)}>"
    return text if len(text) <= _MAX_REPR else text[:_MAX_REPR] + "..."


def _error_text(error: BaseException) -> str:
    text = str(error).strip().splitlines()
    return f"{type(error).__name__}: {text[0]}" if text else type(error).__name__
