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

"""Overrides in the scenario file (schema 19, transparency R6-01,
decisions OV-1 to OV-4): a value, a message or a module of the built
simulation replaced on purpose, each with its reason.
``schema.scenario`` re-exports every name (audit CQ-08).

An override names its target by its pipeline path, the names that
Run › Pipeline shows:

* ``value``: ``<module tag>.<attribute>``, a number or a list of numbers
  that replaces the attribute after the build, before the simulation
  starts (``"sat-1_mrpFeedback.K"``);
* ``message``: ``<module tag>.<output message>``, a CSV time series that
  drives the message in place of its module (``"sat-1_sunSafePoint.
  attGuidanceOutMsg"``);
* ``module``: ``<module tag>``, a module that an installed plugin's
  Python function replaces (``plugin`` is ``"<plugin>:<override>"``; the
  scenario names it and holds no code, decision TR-5).

The build applies them (``engine.overrides``); a target that the build
does not make stops it with the reason. Nothing here reads Basilisk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .base import _is_finite_number, _require

#: What an override replaces (``OverrideConfig.kind``).
OVERRIDE_KINDS = ("value", "message", "module")
#: The longest list a value override may hold: a 6 x 6 matrix.
MAX_VALUE_ITEMS = 36

# A module tag, then the attribute or message: names, dots and indexes, as
# the pipeline writes them ("gravField.gravBodies[0].planetBodyInMsg").
_TAG = r"[^.\s\[\]]+"
_PART = r"[A-Za-z_][A-Za-z0-9_]*(\[\d+\])*"
_PATH = re.compile(rf"^{_TAG}(\.{_PART})+$")
_MODULE = re.compile(rf"^{_TAG}$")
_PLUGIN = re.compile(r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$")


def is_attribute_path(target: str) -> bool:
    """True for ``<module tag>.<attribute>`` as Run › Pipeline names it
    (a value override's target, an attribute dispersion's, schema 20)."""
    return isinstance(target, str) and bool(_PATH.match(target))


@dataclass
class OverrideConfig:
    """One override: ``kind`` (see :data:`OVERRIDE_KINDS`), ``target``
    (its pipeline path), what replaces it (``value``, ``file`` or
    ``plugin``, by kind) and ``reason`` (required: why the scenario
    replaces what the build makes)."""

    kind: str
    target: str
    reason: str
    value: float | list | None = None  # kind "value": the number, or the list of numbers, in Basilisk's units
    file: str = ""  # kind "message": the CSV file; relative to the scenario's folder
    plugin: str = ""  # kind "module": "<plugin>:<override>", an installed plugin's add_module_override

    @property
    def module(self) -> str:
        """The tag of the module that the target belongs to."""
        return self.target.split(".", 1)[0]

    @property
    def member(self) -> str:
        """The attribute or message after the module's tag; "" for a module."""
        return self.target.split(".", 1)[1] if "." in self.target else ""

    def validate(self, index: int) -> None:
        where = f"overrides[{index}]"
        _require(self.kind in OVERRIDE_KINDS, f"{where}.kind must be one of {OVERRIDE_KINDS}, got {self.kind!r}",
                 "schema.override_kind")
        _require(isinstance(self.target, str) and bool(self.target), f"{where}.target must name what it replaces")
        where = f"{where} ({self.target})"
        _require(isinstance(self.reason, str) and bool(self.reason.strip()),
                 f"{where}: give the reason for the override", "schema.override_reason")
        pattern, shape = ((_MODULE, "<module tag>") if self.kind == "module" else
                          (_PATH, "<module tag>.<attribute>" if self.kind == "value" else
                           "<module tag>.<output message>"))
        _require(bool(pattern.match(self.target)),
                 f"{where}: a {self.kind} override's target is {shape}, as Run › Pipeline names it",
                 "schema.override_target")
        given = {"value": self.value is not None, "file": bool(self.file), "plugin": bool(self.plugin)}
        wanted = {"value": "value", "message": "file", "module": "plugin"}[self.kind]
        others = [name for name, present in given.items() if present and name != wanted]
        _require(given[wanted], f"{where}: a {self.kind} override needs its {wanted}", "schema.override_source")
        _require(not others, f"{where}: a {self.kind} override takes its {wanted} only, not "
                 f"{' or '.join(others)}", "schema.override_source")
        if self.kind == "value":
            items = self.value if isinstance(self.value, list) else [self.value]
            _require(0 < len(items) <= MAX_VALUE_ITEMS and all(_is_finite_number(item) for item in items),
                     f"{where}: the value must be a finite number or a list of 1 to {MAX_VALUE_ITEMS} finite "
                     f"numbers, got {self.value!r}", "schema.override_value")
        elif self.kind == "message":
            _require(isinstance(self.file, str) and self.file.lower().endswith(".csv"),
                     f"{where}: the file must be a CSV file (.csv), got {self.file!r}", "schema.override_file")
        else:
            _require(isinstance(self.plugin, str) and bool(_PLUGIN.match(self.plugin)),
                     f"{where}: the plugin is \"<plugin>:<override>\", got {self.plugin!r}",
                     "schema.override_plugin")


def validate_overrides(overrides: list) -> None:
    """Each override is valid; no target is overridden twice, and no
    value or message of a module that a module override replaces."""
    seen: dict[str, int] = {}
    replaced = {o.target: index for index, o in enumerate(overrides)
                if isinstance(o, OverrideConfig) and o.kind == "module"}
    for index, override in enumerate(overrides):
        _require(isinstance(override, OverrideConfig), f"overrides[{index}] must be an object")
        override.validate(index)
        _require(override.target not in seen,
                 f"overrides[{index}] ({override.target}): overrides[{seen.get(override.target)}] already "
                 "overrides it -- keep one", "schema.override_twice")
        seen[override.target] = index
        if override.kind != "module":
            _require(override.module not in replaced,
                     f"overrides[{index}] ({override.target}): overrides[{replaced.get(override.module)}] replaces "
                     f"the module {override.module} -- the plugin's function writes its outputs",
                     "schema.override_twice")


# The tags of a spacecraft's modules: its name, "<name>_<device>",
# "<name><Device>" or one of these prefixes and the name (as
# engine.pipeline.owner_of reads them, decision TR-87); a ground station's
# modules: these prefixes and its name.
_SPACECRAFT_PREFIXES = ("geodeticProxy_", "midStepState_")
_GROUND_STATION_PREFIXES = ("groundStation_", "geodeticAccess_")


def _renamed_tag(tag: str, kind: str, old_name: str, new_name: str, names) -> str | None:
    """``tag`` with ``old_name`` (a ``kind``: "spacecraft" or
    "ground_station") replaced by ``new_name``, or None when the module is
    not that one's. For a spacecraft the longest of ``names`` that fits
    owns the tag, so "sat_2_imu" stays sat_2's when "sat" is renamed."""
    prefixes = _SPACECRAFT_PREFIXES if kind == "spacecraft" else _GROUND_STATION_PREFIXES
    for prefix in prefixes:
        if tag == prefix + old_name:
            return prefix + new_name
    if kind != "spacecraft":
        return None
    for name in sorted(set(names) | {old_name}, key=len, reverse=True):
        rest = tag[len(name):]
        if tag == name or (tag.startswith(name) and ((rest[:1] == "_" and len(rest) > 1) or rest[:1].isupper())):
            return new_name + rest if name == old_name else None
    return None


def references(overrides, kind: str, name: str, names=()) -> list[str]:
    """The paths of the overrides whose module is the ``kind`` ``name``'s
    (``names``: the scenario's spacecraft names)."""
    return [f"overrides[{index}].target" for index, override in enumerate(overrides or ())
            if _renamed_tag(override.module, kind, name, name, names) is not None]


def rename(overrides, kind: str, old_name: str, new_name: str, names=()) -> int:
    """Rename the ``kind`` ``old_name`` in the overrides' targets; returns
    how many changed."""
    updated = 0
    for override in overrides or ():
        tag = _renamed_tag(override.module, kind, old_name, new_name, names)
        if tag is not None:
            override.target = tag + override.target[len(override.module):]
            updated += 1
    return updated


def dispersion_references(dispersions, kind: str, name: str, names=()) -> list[str]:
    """The paths of the Monte Carlo dispersions of a module attribute
    whose module is the ``kind`` ``name``'s (schema 20, decision MCA-1)."""
    return [f"monte_carlo.dispersions[{index}].target" for index, dispersion in enumerate(dispersions or ())
            if dispersion.target and _renamed_tag(dispersion.target.split(".", 1)[0], kind, name, name, names)
            is not None]


def rename_dispersions(dispersions, kind: str, old_name: str, new_name: str, names=()) -> int:
    """Rename the ``kind`` ``old_name`` in the targets of the dispersions
    of a module attribute; returns how many changed."""
    updated = 0
    for dispersion in dispersions or ():
        module = dispersion.target.split(".", 1)[0]
        tag = _renamed_tag(module, kind, old_name, new_name, names) if dispersion.target else None
        if tag is not None:
            dispersion.target = tag + dispersion.target[len(module):]
            updated += 1
    return updated


def module_overrides(overrides) -> list[tuple[str, OverrideConfig]]:
    """Each module override as ``(path, override)``: an installed
    plugin's Python runs in the simulation for it, so a run asks for the
    same consent as a script block (decision OV-13)."""
    return [(f"overrides[{index}]", override) for index, override in enumerate(overrides or ())
            if override.kind == "module"]


def consent_text(overrides) -> str:
    """The module overrides in one line, for a consent message; "" when none."""
    found = module_overrides(overrides)
    return ", ".join(f"{path}: {override.plugin} in place of {override.target}" for path, override in found)
