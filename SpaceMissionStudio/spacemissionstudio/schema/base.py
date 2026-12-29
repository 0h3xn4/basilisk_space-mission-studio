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

"""What every module of the scenario schema shares: the error a check
raises, the helpers that raise it, the name rules and the file's schema
version. ``schema.scenario`` re-exports every name; the section modules
(``budgets``, ``thermal``, ``operations``, ``model``, ``migrations``)
import them from here, so none of them imports ``scenario`` back (audit
CQ-04, CQ-08)."""

from __future__ import annotations

import functools
import json
import math
from dataclasses import fields, is_dataclass

from .findings import Finding

CURRENT_SCHEMA_VERSION = 46


class ScenarioValidationError(ValueError):
    """Raised by :meth:`Scenario.validate` (and the dataclass ``__post_init__``
    hooks it calls) with a specific, actionable message -- never a silent
    NaN or a bare ``KeyError``/``TypeError`` from malformed input, per the
    "clear error messages" requirement this project is built around.

    ``finding`` is the message as a :class:`schema.findings.Finding` when
    the check names its rule (a limit of the scenario file, Phase 5a), else
    None; :func:`problem_text` gives whichever there is.
    """

    def __init__(self, *args, finding: Finding | None = None):
        super().__init__(*args)
        self.finding = finding


def problem_text(exc: ScenarioValidationError) -> str:
    """The error's message, as its Finding when it has a rule."""
    finding = getattr(exc, "finding", None)
    return finding if finding is not None else str(exc)


def _require(condition: bool, message: str, rule_id: str | None = None, actual: str | None = None,
             limit: str | None = None) -> None:
    """Raise ``message`` unless ``condition``. With ``rule_id`` (or a
    ``message`` that is already a Finding) the error carries its rule."""
    if not condition:
        finding = Finding(message, rule_id, actual, limit) if rule_id else (
            message if isinstance(message, Finding) else None)
        raise ScenarioValidationError(str(message), finding=finding)


def _prefixed(prefix: str, message: str) -> str:
    """``f"{prefix}: {message}"``, keeping the rule of a Finding."""
    text = f"{prefix}: {message}"
    if isinstance(message, Finding):
        return Finding(text, message.rule_id, message.actual, message.limit)
    return text


@functools.lru_cache(maxsize=None)
def _field_names(kind: type) -> tuple[str, ...]:
    return tuple(field.name for field in fields(kind))


def _json_value(value):
    if is_dataclass(value) and not isinstance(value, type):
        return {name: getattr(value, name) for name in _field_names(type(value))}
    return str(value)


def content_text(config) -> str:
    """The whole content of a schema object as text, the key of what is
    computed from it: the text of ``json.dumps(asdict(config),
    sort_keys=True, default=str)``, without the copy of every value that
    ``asdict`` makes (a detailed satellite has some 10,000 values, and the
    editor asks after every edit)."""
    return json.dumps(config, sort_keys=True, default=_json_value)


def _is_finite_number(value) -> bool:
    """True for a finite int or float (not a bool)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# Spacecraft, station, sensor and actuator names become file names (CSV, OEM,
# OPM, events, Monte Carlo archives) and the first parts of "<spacecraft>.<field>"
# series names. A name must not be able to leave the output folder or split a
# series name: no path separators or other characters Windows refuses in file
# names, no '.', no control characters, no leading/trailing spaces, and not a
# name Windows reserves for devices (audit H3).
_NAME_FORBIDDEN = set('/\\:*?"<>|.')
# A name and the longest series after it stay far inside a file name's 255
# characters: a 300-character name ran the whole simulation, then failed
# to write ("File name too long", audit R8).
MAX_NAME_CHARS = 64
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def name_error(what: str, name) -> str | None:
    """Why ``name`` cannot name a ``what`` (a spacecraft, ground station,
    sensor or actuator), or None when it can."""
    if not isinstance(name, str) or not name:
        return f"{what} name must not be empty"
    bad = sorted({ch for ch in name if ch in _NAME_FORBIDDEN or ord(ch) < 32 or ord(ch) == 127})
    if bad:
        shown = ", ".join(repr(ch) for ch in bad)
        return (f"{what} name {name!r} contains {shown}: names become file names, so they cannot contain "
                "/ \\ : * ? \" < > | . or control characters")
    if len(name) > MAX_NAME_CHARS:
        return Finding(f"{what} name {name[:20]!r}... is {len(name)} characters: names become file names, "
                       f"so at most {MAX_NAME_CHARS}", "schema.name_length", actual=f"{len(name)} characters",
                       limit=f"{MAX_NAME_CHARS} characters")
    if name != name.strip():
        return f"{what} name {name!r} must not start or end with a space"
    if name.upper() in _WINDOWS_RESERVED:
        return f"{what} name {name!r} is a name Windows reserves for devices; choose another"
    return None


def _is_direction_vector(values) -> bool:
    """True for a 3-element ``[x, y, z]`` of finite numbers that is not the
    zero vector -- what every body-frame axis/direction field here needs.
    A zero or non-finite vector used to pass validation and only fail
    mid-run, once Basilisk normalized it into a NaN attitude/thrust axis.
    """
    try:
        components = [float(v) for v in values]
    except (TypeError, ValueError):
        return False
    return (len(components) == 3 and all(math.isfinite(v) for v in components)
            and math.sqrt(sum(v * v for v in components)) > 1e-12)


class _StructureError(ValueError):
    """A scenario's JSON has the wrong shape where a record or a list of
    them belongs; :func:`parse_scenario_text` refuses it as malformed,
    naming where (audit R5's notes: "dictionary update sequence element #0
    has length 1; 2 is required" said neither where nor what)."""


def _finite_vector(values, length: int = 3) -> bool:
    return (isinstance(values, list) and len(values) == length
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values))
