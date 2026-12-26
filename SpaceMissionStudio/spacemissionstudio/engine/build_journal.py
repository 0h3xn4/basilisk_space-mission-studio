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
"""The build journal: each attribute that the build sets on a Basilisk
module, with its value and its source
(``docs/developer/transparency-design.md`` sections 5.1 to 5.3 and "R2:
See the pipeline"; slice TR-R2-03, decision TR-88).

The build code calls :func:`record` where it sets an attribute::

    build_journal.record(sc_object, "hub.mHub", mass_kg, build_journal.FIELD,
                         "spacecraft[0].dry_mass_kg", unit="kg")

``module`` is the module object (the journal reads its ``ModelTag`` and
its class) or a tag as text, for an object without a tag: a gravity
body is ``gravBody.<name>`` (``engine.gravity_field.body_tag``), the
dynamics task is its name ``dynTask``. Vectors are flat lists. A link
to a message is its owner's tag and the message as text, e.g.
``"eclipse.eclipseOutMsgs[0]"``. A spacecraft added to a shared model
is the input with its index, e.g. ``scStateInMsgs[1]``. A method that
loads more each call (``loadSpiceKernel``) has one entry per call, and
all of them hold. The source kinds:

- :data:`FIELD`: a scenario field; ``detail`` is its path, as
  ``schema.fields.record_at`` reads it (``schema.fields.parse_path``
  gives the keys). A value made from several fields names each path,
  separated by ``", "``. A short note in parentheses can follow the
  paths, e.g. ``"spacecraft[0].orbit, gravity.central_body (classical
  elements to r and v, with the body's mu)"``: a reader takes the paths
  before ``" ("``;
- :data:`PARAMETER`: an open parameter or a registry value; ``detail`` is
  its name or its place in the scenario;
- :data:`ENGINE_DEFAULT`: a value that SpaceMissionStudio sets when the
  scenario gives none; ``detail`` says where it comes from;
- :data:`BASILISK_DEFAULT`: a value that the build does not set, read back
  from the module.

:func:`record` writes to the journal that is active in this thread
(:func:`recording`). :class:`~spacemissionstudio.engine.service.SimulationService`
makes its ``journal`` active while it builds; it has a :class:`BuildJournal`
only when it is made with ``journal=True``. Else the active journal is
:data:`OFF`, whose ``record`` does nothing: a call then costs about two
empty function calls (70 ns against 640 ns when on, Python 3.14). A caller that must compute a value or a path
only for the journal asks :func:`enabled` first.

The pipeline page (TR-R2-16), the series lineage (TR-R2-21) and the
script export (release R3) read the entries. Without Basilisk.
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
from collections.abc import Iterator
from dataclasses import asdict, dataclass

# The source kinds of an entry.
FIELD = "field"
PARAMETER = "parameter"
ENGINE_DEFAULT = "engine_default"
BASILISK_DEFAULT = "basilisk_default"
OVERRIDE = "override"  # one of scenario.overrides (schema 32, decision OV-8); detail: "overrides[i]: <reason>"
SOURCE_KINDS = (FIELD, PARAMETER, ENGINE_DEFAULT, BASILISK_DEFAULT, OVERRIDE)


@dataclass(frozen=True)
class Entry:
    """One attribute that the build set (or left at Basilisk's value).

    ``module``: the module's ModelTag (or the tag given as text);
    ``module_class``: the class of the module object, ``""`` for a tag
    given as text; ``attribute``: the attribute path on the module, e.g.
    ``hub.mHub``; ``value``: a plain copy of the value as set (numbers,
    text, lists, dictionaries; another object as given); ``source``: one of
    :data:`SOURCE_KINDS`; ``detail``: the field path, the parameter name or
    a short note; ``unit``: the value's unit, ``""`` when it has none."""

    module: str
    module_class: str
    attribute: str
    value: object
    source: str
    detail: str = ""
    unit: str = ""

    def as_dict(self) -> dict:
        """The entry as plain data for JSON; a value that is not plain is
        its ``repr``."""
        found = asdict(self)
        found["value"] = _json_value(self.value)
        return found


class BuildJournal:
    """The entries of one build, in the order that the build recorded
    them. An attribute that the build sets two times has two entries;
    :meth:`last` gives the value as built."""

    enabled = True

    def __init__(self):
        self._entries: list[Entry] = []

    def record(self, module, attribute: str, value, source: str, detail: str = "", unit: str = "") -> None:
        """Add an entry. ``module`` is a module object or a tag as text.
        An unknown ``source`` is a ``ValueError``: a fault of the code that
        records, not of the scenario."""
        if source not in SOURCE_KINDS:
            raise ValueError(f"unknown source kind {source!r} (known: {', '.join(SOURCE_KINDS)})")
        if isinstance(module, str):
            tag, class_name = module, ""
        else:
            tag, class_name = str(getattr(module, "ModelTag", "")), type(module).__name__
        self._entries.append(Entry(tag, class_name, attribute, _plain(value), source, detail, unit))

    @property
    def entries(self) -> tuple[Entry, ...]:
        """All entries in the order of the build."""
        return tuple(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def modules(self) -> list[str]:
        """The tags with entries, in the order of their first entry."""
        return list(dict.fromkeys(entry.module for entry in self._entries))

    def for_module(self, tag: str) -> list[Entry]:
        """The entries of the module ``tag``, in the order of the build."""
        return [entry for entry in self._entries if entry.module == tag]

    def last(self, tag: str, attribute: str) -> Entry | None:
        """The last entry of ``attribute`` on the module ``tag`` (the value
        as built); ``None`` when there is none."""
        for entry in reversed(self._entries):
            if entry.module == tag and entry.attribute == attribute:
                return entry
        return None

    def as_dicts(self) -> list[dict]:
        """All entries as plain data for JSON."""
        return [entry.as_dict() for entry in self._entries]


class _OffJournal(BuildJournal):
    """The journal when none is active: it keeps nothing and checks
    nothing."""

    enabled = False

    def record(self, module, attribute: str, value, source: str, detail: str = "", unit: str = "") -> None:
        return None


# The journal when none is active. Its entries stay empty.
OFF: BuildJournal = _OffJournal()

_ACTIVE: contextvars.ContextVar[BuildJournal] = contextvars.ContextVar("build_journal", default=OFF)


def record(module, attribute: str, value, source: str, detail: str = "", unit: str = "") -> None:
    """Record in the active journal (see :meth:`BuildJournal.record`);
    nothing when no journal is active."""
    _ACTIVE.get().record(module, attribute, value, source, detail, unit)


def enabled() -> bool:
    """True when a journal records in this thread."""
    return _ACTIVE.get().enabled


def active() -> BuildJournal:
    """The journal active in this thread: :data:`OFF` when none."""
    return _ACTIVE.get()


@contextlib.contextmanager
def recording(journal: BuildJournal) -> Iterator[BuildJournal]:
    """Make ``journal`` the active journal of this thread in the block;
    the journal before it is active again after the block."""
    token = _ACTIVE.set(journal)
    try:
        yield journal
    finally:
        _ACTIVE.reset(token)


def journaled(method):
    """Decorate a method so that its object's ``journal`` attribute (else
    :data:`OFF`) is the active journal while the method runs."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with recording(getattr(self, "journal", OFF)):
            return method(self, *args, **kwargs)

    return wrapper


def _plain(value):
    """A plain copy of ``value``: numpy values as Python numbers and lists,
    tuples as lists, dictionaries copied; another value as given."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _json_value(value):
    """``value`` as JSON data: a value that is not plain is its ``repr``."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_value(item) for item in value]
    return repr(value)
