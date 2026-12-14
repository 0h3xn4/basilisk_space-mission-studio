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

"""The records a scenario keeps about where its values come from: value marks
(a value computed or overridden, Phase 5b), import records (an orbit, 3D
model, devices, power or budgets read from a file) and preset records,
with their status and the values they are compared with.
``schema.scenario`` re-exports every name (audit CQ-08)."""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .base import _is_finite_number, _require, ScenarioValidationError
from . import budgets as budgets_schema


#: ValueMark.state values (the transparency plan, Phase 5b).
VALUE_MARK_STATES = ("computed", "overridden")

_PATH_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def resolve_value_path(scenario, path: str) -> tuple:
    """``(record, field)`` of the scenario value ``path`` names, such as
    ``"sim_settings.duration_days"`` or
    ``"spacecraft[sat-1].orbit.inclination_deg"``: dotted field names, a
    list item in brackets by its ``name`` (or its index for a list of
    unnamed records). Names cannot hold a ".", so a key ends at the first
    "]" that is followed by "." or ends the path. Raises ValueError, saying
    why, when ``path`` names no field of a record."""
    if not isinstance(path, str) or not path:
        raise ValueError("the path is empty")
    record, position, parts = scenario, 0, []
    while True:
        match = _PATH_NAME.match(path, position)
        if match is None:
            raise ValueError(f"{path!r} is not a path of field names")
        name, position = match.group(0), match.end()
        if not dataclasses.is_dataclass(record) or name not in {f.name for f in dataclasses.fields(record)
                                                                 if f.init}:
            raise ValueError(f"{'.'.join(parts) or 'the scenario'} has no field {name!r}")
        parts.append(name)
        if position == len(path):
            return record, name
        value = getattr(record, name)
        if path[position] == "[":
            end = path.find("].", position)
            end = end if end != -1 else (len(path) - 1 if path.endswith("]") else -1)
            if end == -1 or not isinstance(value, list):
                raise ValueError(f"{'.'.join(parts)} is not a list with an item {path[position:]!r}")
            key = path[position + 1:end]
            named = [item for item in value if getattr(item, "name", None) == key]
            if named:
                value = named[0]
            elif key.isdigit() and int(key) < len(value):
                value = value[int(key)]
            else:
                raise ValueError(f"{'.'.join(parts)} has no item {key!r}")
            position = end + 1
            if position == len(path):
                raise ValueError(f"{path!r} names a list item, not a field")
        if path[position] != ".":
            raise ValueError(f"{path!r} is not a path of field names")
        record, position = value, position + 1


@dataclass
class ValueMark:
    """A value of the scenario that SpaceMissionStudio computed or
    suggested (the transparency plan, Phase 5b).

    ``state`` "computed": the field was filled with ``value`` by
    ``source`` (the Sun-synchronous inclination, a wizard's value, a
    catalog preset), and is shown as computed until it is edited.
    "overridden": the scenario's value replaces ``value`` on purpose, for
    ``reason`` (required). ``author`` and ``time_utc`` say who marked it
    and when, if known. ``path`` is :func:`resolve_value_path`'s."""

    path: str
    state: str
    value: float  # the value computed or suggested, in the field's own unit
    source: str  # what computed or suggested it
    reason: str = ""  # why the scenario's value replaces it: required when overridden
    author: str = ""
    time_utc: str = ""  # ISO 8601 UTC

    def validate(self, scenario, index: int) -> None:
        where = f"value_marks[{index}]"
        _require(isinstance(self.path, str) and bool(self.path), f"{where}.path must name a value")
        where = f"{where} ({self.path})"
        try:
            record, name = resolve_value_path(scenario, self.path)
        except ValueError as exc:
            raise ScenarioValidationError(f"{where}: {exc}") from None
        _require(_is_finite_number(getattr(record, name)),
                 f"{where}: the scenario's value is {getattr(record, name)!r}, not a number -- set it, or remove "
                 "the mark")
        _require(self.state in VALUE_MARK_STATES, f"{where}.state must be one of {VALUE_MARK_STATES}")
        _require(_is_finite_number(self.value), f"{where}.value must be a finite number")
        _require(isinstance(self.source, str) and bool(self.source.strip()),
                 f"{where}.source must say what computed the value")
        for key in ("reason", "author", "time_utc"):
            _require(isinstance(getattr(self, key), str), f"{where}.{key} must be text")
        _require(self.state != "overridden" or bool(self.reason.strip()),
                 f"{where}: an overridden value needs a reason")
        if self.time_utc:
            try:
                datetime.fromisoformat(self.time_utc)
            except ValueError:
                raise ScenarioValidationError(f"{where}.time_utc {self.time_utc!r} is not an ISO 8601 time") from None


def named_value_path(scenario, path: str) -> str:
    """``path`` as a form tags it (list items by index:
    ``spacecraft[0].orbit.inclination_deg``, gui.field_paths) as the value
    marks and the change history name it (items by their ``name``:
    ``spacecraft[sat-1].orbit.inclination_deg``). An item without a name,
    and a list of numbers, keep the index. "" when ``path`` does not
    resolve in ``scenario``."""
    value, out = scenario, ""
    for key, index in re.findall(r"([^.\[\]]+)|\[(\d+)\]", path or ""):
        if key:
            value = value.get(key) if isinstance(value, dict) else getattr(value, key, None)
            out = f"{out}.{key}" if out else key
            continue
        if not isinstance(value, list) or int(index) >= len(value):
            return ""
        value = value[int(index)]
        name = getattr(value, "name", None)
        out += f"[{name}]" if isinstance(name, str) and name else f"[{index}]"
    return out


def number_fields(record, prefix: str = "") -> dict:
    """``{path: number}`` of every finite number in ``record`` (a dataclass),
    by field names: a list item by its ``name`` or index, a dictionary
    entry by its key, as text ("dry_mass_kg", "inertia_kg_m2[0]",
    "sensors[st-1].params.noise_arcsec"). For comparing values, not for
    :func:`resolve_value_path`."""
    found = {}

    def walk(value, path):
        if _is_finite_number(value):
            found[path] = value
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            for f in dataclasses.fields(value):
                if f.init:
                    walk(getattr(value, f.name), f"{path}.{f.name}" if path else f.name)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                key = getattr(item, "name", None) or index
                walk(item, f"{path}[{key}]")
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(item, f"{path}.{key}")

    walk(record, prefix)
    return found


# What an import record says was read from a file, and the formats (Phase 8c).
IMPORT_TARGETS = ("orbit", "model", "devices", "power", "budgets")
IMPORT_FORMATS = ("ccsds_opm", "ccsds_omm", "idm_cic")
#: The formats each target is read from.
IMPORT_TARGET_FORMATS = {"orbit": ("ccsds_opm", "ccsds_omm"), "model": ("idm_cic",), "devices": ("idm_cic",),
                         "power": ("idm_cic",), "budgets": ("idm_cic",)}
IMPORT_SOURCE_STATES = ("unchanged", "changed", "missing")


@dataclass
class ImportRecord:
    """A spacecraft's values read from a file (``spacemissionstudio
    ccsds-import`` and ``idm-import``; the transparency plan, Phase 8c):
    what was set (``target``: its orbit, or its 3D model), from which file
    (``source``, its absolute path then) in which format, the file's
    SHA-256 then, and every number set and text as it was read
    (:func:`imported_values`), so a later change of the file, or of the
    values, is seen. ``details`` (written only when set) says how the file
    was read: for a model, its version and the configuration used."""

    spacecraft: str
    target: str  # one of IMPORT_TARGETS
    format: str  # one of IMPORT_FORMATS
    source: str
    sha256: str
    values: dict = field(default_factory=dict)  # {path: number or text}, as imported
    time_utc: str = ""
    author: str = ""
    details: dict = field(default_factory=dict)  # {name: text}

    def validate(self, scenario, index: int) -> None:
        where = f"imports[{index}]"
        _require(isinstance(self.spacecraft, str) and any(sc.name == self.spacecraft for sc in scenario.spacecraft),
                 f"{where}.spacecraft {self.spacecraft!r} is not one of this scenario's spacecraft")
        _require(self.target in IMPORT_TARGETS, f"{where}.target must be one of {IMPORT_TARGETS}")
        _require(self.format in IMPORT_FORMATS, f"{where}.format must be one of {IMPORT_FORMATS}")
        _require(self.target not in IMPORT_TARGET_FORMATS or self.format in IMPORT_TARGET_FORMATS[self.target],
                 f"{where}: a {self.target} is not read from {self.format}")
        _require(isinstance(self.source, str) and bool(self.source.strip()), f"{where}.source must name the file")
        _require(isinstance(self.sha256, str) and len(self.sha256) == 64
                 and all(c in "0123456789abcdef" for c in self.sha256),
                 f"{where}.sha256 must be 64 lowercase hex digits")
        _require(isinstance(self.values, dict) and all(isinstance(k, str) and (_is_finite_number(v) or
                                                                               isinstance(v, str))
                                                       for k, v in self.values.items()),
                 f"{where}.values must map field paths to finite numbers or text")
        for key in ("time_utc", "author"):
            _require(isinstance(getattr(self, key), str), f"{where}.{key} must be text")
        _require(isinstance(self.details, dict) and all(isinstance(k, str) and isinstance(v, str)
                                                        for k, v in self.details.items()),
                 f"{where}.details must map names to text")


#: The kinds an IDM-CIC import adds to the 3D model's equipment rather than
#: to the sensors and actuators (idm_devices.EQUIPMENT_KINDS, decision IDM-32).
IMPORTED_EQUIPMENT_KINDS = ("thruster",)


def equipment_values(item) -> dict:
    """A thruster's 3D model equipment (``MountedEquipmentConfig``) by
    path (``model.equipment[NAME].KEY``), as an import record of devices
    keeps it."""
    where = f"model.equipment[{item.name}]"
    values = {f"{where}.kind": item.kind}
    for key in ("position_m", "boresight"):
        vector = getattr(item.mount, key)
        if vector is not None:
            values.update({f"{where}.mount.{key}[{i}]": float(v) for i, v in enumerate(vector)})
    if item.mount.plume_half_angle_deg is not None:
        values[f"{where}.mount.plume_half_angle_deg"] = float(item.mount.plume_half_angle_deg)
    if item.thrust_n is not None:
        values[f"{where}.thrust_n"] = float(item.thrust_n)
    return values


def device_values(device, source: str) -> dict:
    """``device``'s kind, its mount and its numeric and text parameters, by
    path (``sensors[NAME].params.KEY``, a vector's components as
    ``KEY[i]``), as an import record keeps them."""
    where = f"{source}[{device.name}]"
    values = {f"{where}.kind": device.kind}
    for key, value in sorted(device.params.items()):
        if isinstance(value, bool):
            values[f"{where}.params.{key}"] = "true" if value else "false"
        elif isinstance(value, (int, float)):
            values[f"{where}.params.{key}"] = float(value)
        elif isinstance(value, str):
            values[f"{where}.params.{key}"] = value
        elif isinstance(value, (list, tuple)) and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                      for v in value):
            values.update({f"{where}.params.{key}[{i}]": float(v) for i, v in enumerate(value)})
    mount = getattr(device, "mount", None)
    if mount is not None:
        for key in ("position_m", "boresight"):
            vector = getattr(mount, key)
            if vector is not None:
                values.update({f"{where}.mount.{key}[{i}]": float(v) for i, v in enumerate(vector)})
    return values


def device_import_values(config) -> dict:
    """Every device of spacecraft ``config`` by :func:`device_values`, and
    its model's thrusters by :func:`equipment_values`: what an import
    record of its devices is compared with."""
    values = {}
    for source in ("sensors", "actuators"):
        for device in getattr(config, source, None) or []:
            values.update(device_values(device, source))
    model = getattr(config, "model", None)
    for item in getattr(model, "equipment", None) or []:
        if item.kind in IMPORTED_EQUIPMENT_KINDS and not item.source_id:  # those of the model import have a source
            values.update(equipment_values(item))
    return values


def imported_values(config, target: str) -> dict:
    """The numbers of ``config``'s ``target`` (its orbit, or the imported
    items of its 3D model: :func:`model_import_values`), as an
    :class:`ImportRecord` keeps them."""
    if target == "model":
        return model_import_values(config.model) if config.model is not None else {}
    if target == "devices":  # the sensors and actuators an IDM-CIC import found (idm_devices)
        return device_import_values(config)
    if target == "power":  # the power budget values an IDM-CIC import set (idm_import.apply_power)
        return power_import_values(config)
    if target == "budgets":  # the equipment list and system modes an IDM-CIC import made (idm_import.apply_budgets)
        return budgets_schema.import_values(config)
    if target != "orbit":
        raise ValueError(f"no import target {target!r}")
    if config.orbit is None:
        return {}
    found = number_fields(config.orbit, "orbit")
    for f in dataclasses.fields(config.orbit):  # and its text: the orbit's type, a TLE's lines
        value = getattr(config.orbit, f.name)
        if isinstance(value, str) and value:
            found[f"orbit.{f.name}"] = value
    return found


def power_import_values(config, fields=None) -> dict:
    """``{"power.<field>": value}`` of spacecraft ``config``'s power budget
    (only ``fields`` when given), a list field by index: what an import
    record of its power budget keeps and is compared with."""
    power = getattr(config, "power", None)
    if power is None:
        return {}
    found = {}
    for name in (fields if fields is not None else [f.name for f in dataclasses.fields(power) if f.init]):
        value = getattr(power, name)
        if isinstance(value, list):
            found.update({f"power.{name}[{k}]": v for k, v in enumerate(value)})
        else:
            found[f"power.{name}"] = value
    return found


def model_import_values(model) -> dict:
    """The values of a 3D model's imported items (those with a
    ``source_id``), keyed by that identifier rather than by name, so a
    renamed part keeps its record: ``model.parts[<source_id>].mass_kg``,
    its ``position_b_m``, ``rotation_deg``, ``dimensions_m`` and
    ``distribution``; an equipment item's ``mass_kg`` and
    ``mount.position_m``; and a part's stowed pose
    (``model.stowed[<source_id>]...``)."""
    found = {}
    source_of = {}
    for part in model.parts:
        if not part.source_id:
            continue
        source_of[part.name] = part.source_id
        where = f"model.parts[{part.source_id}]"
        found[f"{where}.shape"] = part.shape
        found[f"{where}.distribution"] = part.distribution
        found[f"{where}.mass_kg"] = part.mass_kg
        for k, value in enumerate(part.position_b_m):
            found[f"{where}.position_b_m[{k}]"] = value
        for k, value in enumerate(part.rotation_deg):
            found[f"{where}.rotation_deg[{k}]"] = value
        for key, value in part.dimensions_m.items():
            found[f"{where}.dimensions_m.{key}"] = value
        if part.shape == "mesh":
            found[f"{where}.mesh_group"] = part.mesh_group
    for item in model.equipment:
        if not item.source_id:
            continue
        where = f"model.equipment[{item.source_id}]"
        found[f"{where}.mass_kg"] = item.mass_kg
        for k, value in enumerate(item.mount.position_m or []):
            found[f"{where}.mount.position_m[{k}]"] = value
    for pose in model.stowed:
        if pose.part in source_of:
            where = f"model.stowed[{source_of[pose.part]}]"
            for k, value in enumerate(pose.position_b_m):
                found[f"{where}.position_b_m[{k}]"] = value
            for k, value in enumerate(pose.rotation_deg):
                found[f"{where}.rotation_deg[{k}]"] = value
    return found


def file_state(path: str, sha256: str) -> str:
    """"unchanged", "changed" or "missing": the file at ``path`` against
    the SHA-256 it had when it was imported."""
    from ..hashing import file_sha256

    try:
        digest = file_sha256(Path(path).expanduser())
    except OSError:
        return "missing"
    return "unchanged" if digest == sha256 else "changed"


def import_status(scenario, record: ImportRecord) -> dict:
    """``{"source": state, "kept": n, "changed": [(path, imported, now or
    None)]}``: the file now (:func:`file_state`) and the values as they are
    now against those imported."""
    config = next((sc for sc in scenario.spacecraft if sc.name == record.spacecraft), None)
    now = imported_values(config, record.target) if config is not None else {}
    changed = [(path, value, now.get(path)) for path, value in record.values.items() if now.get(path) != value]
    return {"source": file_state(record.source, record.sha256), "kept": len(record.values) - len(changed),
            "changed": changed}


def put_import(scenario, record: ImportRecord) -> None:
    """``record`` in place of an earlier one of the same spacecraft and target."""
    scenario.imports = [r for r in scenario.imports
                        if (r.spacecraft, r.target) != (record.spacecraft, record.target)] + [record]


def import_records(scenario) -> list[dict]:
    """Every value read from a file, with the file's state now, as the
    provenance records it: the import records, and each imported mass
    properties file (``ModelMassPropertiesConfig.source_path``)."""
    records = []
    for record in scenario.imports:
        status = import_status(scenario, record)
        records.append({"spacecraft": record.spacecraft, "target": record.target, "format": record.format,
                        "source": record.source, "sha256": record.sha256, "time_utc": record.time_utc,
                        "author": record.author, "source_now": status["source"], "values": len(record.values),
                        "kept": status["kept"],
                        "changed": [{"path": path, "imported": value, "now": now}
                                    for path, value, now in status["changed"]]})
    for sc in scenario.spacecraft:
        mass = sc.model.mass_properties if sc.model is not None else None
        if mass is not None and mass.source_path and mass.source_sha256:
            records.append({"spacecraft": sc.name, "target": "model.mass_properties", "format": "mass_properties",
                            "source": mass.source_path, "sha256": mass.source_sha256,
                            "source_now": file_state(mass.source_path, mass.source_sha256)})
    return records


@dataclass
class PresetRecord:
    """A spacecraft made from one of SpaceMissionStudio's presets
    (**New from template...**, engine.spacecraft_templates; the
    transparency plan, Phase 5b): the preset's name and every number it
    gave the spacecraft as added (:func:`number_fields`, its name and orbit
    left out: the orbit is set after), so a value still as the preset gave
    it can be told from one changed since, whatever later versions do to
    the preset."""

    spacecraft: str
    preset: str
    values: dict = field(default_factory=dict)  # {path: number}, as added
    time_utc: str = ""

    def validate(self, scenario, index: int) -> None:
        where = f"presets[{index}]"
        _require(isinstance(self.spacecraft, str) and any(sc.name == self.spacecraft for sc in scenario.spacecraft),
                 f"{where}.spacecraft {self.spacecraft!r} is not one of this scenario's spacecraft")
        _require(isinstance(self.preset, str) and bool(self.preset.strip()), f"{where}.preset must name the preset")
        _require(isinstance(self.values, dict) and all(isinstance(k, str) and _is_finite_number(v)
                                                       for k, v in self.values.items()),
                 f"{where}.values must map field paths to finite numbers")
        _require(isinstance(self.time_utc, str), f"{where}.time_utc must be text")


def preset_values(config) -> dict:
    """The numbers a preset gives ``config``, as :class:`PresetRecord`
    keeps them: its name and orbit left out."""
    return {path: value for path, value in number_fields(config).items()
            if not path.startswith("orbit.") and path != "orbit"}


def preset_status(scenario, record: PresetRecord) -> dict:
    """``{"kept": n, "changed": [(path, preset value, value now or None)]}``
    of the preset's values in the spacecraft as it is now; None once a
    field is gone (a device removed)."""
    config = next((sc for sc in scenario.spacecraft if sc.name == record.spacecraft), None)
    now = preset_values(config) if config is not None else {}
    changed = [(path, value, now.get(path)) for path, value in record.values.items() if now.get(path) != value]
    return {"kept": len(record.values) - len(changed), "changed": changed}


def preset_records(scenario) -> list[dict]:
    """Each preset record with its status, as the provenance records it."""
    records = []
    for record in scenario.presets:
        status = preset_status(scenario, record)
        records.append({"spacecraft": record.spacecraft, "preset": record.preset, "time_utc": record.time_utc,
                        "values": len(record.values), "kept": status["kept"],
                        "changed": [{"path": path, "preset": value, "now": now}
                                    for path, value, now in status["changed"]]})
    return records


def value_mark_status(scenario, mark: ValueMark) -> str:
    """"overridden"; "computed" while the scenario's value is the one
    computed (exactly: the field holds the number that was written); or
    "edited" once it differs, the mark then only recording what was
    computed."""
    if mark.state == "overridden":
        return "overridden"
    record, name = resolve_value_path(scenario, mark.path)
    return "computed" if getattr(record, name) == mark.value else "edited"


def put_value_marks(marks: list, new: list) -> list:
    """``marks`` with each of ``new`` in place of a mark of the same path."""
    paths = {mark.path for mark in new}
    return [mark for mark in marks if mark.path not in paths] + list(new)


def live_value_marks(scenario, marks: list) -> list:
    """The ``marks`` that still name a number of ``scenario``: one whose
    spacecraft or station was removed, or whose field no longer holds a
    number (an orbit given another way), goes with what it marked."""
    live = []
    for mark in marks:
        try:
            record, name = resolve_value_path(scenario, mark.path)
        except ValueError:
            continue
        if _is_finite_number(getattr(record, name)):
            live.append(mark)
    return live
