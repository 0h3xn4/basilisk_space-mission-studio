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

"""The scenario field that a form widget edits (slice TR-R1a-18, design
section 5.4, decision TR-32).

A path is written as the scenario's JSON is read: keys joined by dots,
list indices in brackets (``spacecraft[0].sensors[1].params.noise_std``).
The forms tag their widgets in two ways:

- :func:`tag` marks a widget that edits a field. Its path is relative to
  the scopes above it;
- :func:`scope` marks a container that holds the fields of one record or
  dict (``spacecraft[0]``, ``sensors[1]``, ``params``).

:func:`path_of` gives a widget's full path: the scopes of its ancestors,
then its own tag. Only scopes make the prefix: a checkable group box can
be the field of an optional record (``station_keeping``) and hold the
fields of that record (``station_keeping.thrust_n``). A widget without a
tag gives the path of the nearest tagged ancestor below the first scope
(the line edit inside a spin box gives the spin box's path), else "".
A scope asked for its own path gives the record's path: the tick of a
checkable group that holds an optional record adds or removes it.
:func:`tag_fields` tags the widgets of a form from a table of its
attributes. A form that does not know where it sits (a
dialog not yet in a page) gives a path relative to its top scope.

The tags are dynamic properties, so a widget needs no subclass, and a form
that is built again tags its new widgets again.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

_TAG = "smsFieldPath"  # a widget's own part of its path
_SCOPE = "smsFieldScope"  # True: the tag is a scope (a record or dict), not a field


def join(*parts: str) -> str:
    """The parts of a path as one path: a dot between keys, none before an
    index; empty parts are left out (``join("a", "[0]", "b")`` is ``a[0].b``)."""
    path = ""
    for part in parts:
        if not part:
            continue
        path = part if not path else path + part if part.startswith("[") else f"{path}.{part}"
    return path


def tag(widget: QWidget, path: str) -> QWidget:
    """Mark ``widget`` as the editor of the field ``path`` (relative to the
    scopes above it; "" for the scope itself). Returns the widget."""
    widget.setProperty(_TAG, path)
    widget.setProperty(_SCOPE, False)
    return widget


def scope(widget: QWidget, path: str) -> QWidget:
    """Mark ``widget`` as the holder of the record or dict at ``path``
    (relative to the scopes above it). Returns the widget."""
    widget.setProperty(_TAG, path)
    widget.setProperty(_SCOPE, True)
    return widget


def own_tag(widget: QWidget) -> str | None:
    """The tag set on ``widget`` itself, or None."""
    value = widget.property(_TAG)
    return value if isinstance(value, str) else None


def is_scope(widget: QWidget) -> bool:
    """Whether ``widget`` is tagged as a scope."""
    return own_tag(widget) is not None and bool(widget.property(_SCOPE))


def field_widget(widget: QWidget | None) -> QWidget | None:
    """The tagged field widget that ``widget`` is part of (itself, or an
    ancestor below the first scope), or None."""
    node = widget
    while node is not None:
        if own_tag(node) is not None:
            return None if is_scope(node) else node
        node = node.parentWidget()
    return None


def path_of(widget: QWidget | None) -> str:
    """The full scenario path of the field that ``widget`` edits, or "" for
    a widget that edits no tagged field."""
    field = field_widget(widget)
    if field is None:
        field = widget if widget is not None and is_scope(widget) else None
    if field is None:
        return ""
    parts = [own_tag(field)]
    node = field.parentWidget()
    while node is not None:
        if is_scope(node):
            parts.append(own_tag(node))
        node = node.parentWidget()
    return join(*reversed(parts))


def tag_fields(owner, fields: dict[str, str], scopes: dict[str, str] | None = None) -> None:
    """Tag ``owner``'s widget attributes: ``fields`` maps an attribute's
    name to the field it edits, ``scopes`` to the record or dict it holds.
    An attribute that is not built yet (a section built when first shown)
    is left out; call it again once it is. Only the owner's own attributes
    are read: a form whose ``__getattr__`` builds its other sections (the
    spacecraft form's) is not made to build them."""
    built = vars(owner)
    for table, mark in ((fields, tag), (scopes or {}, scope)):
        for name, path in table.items():
            widget = built.get(name)
            if isinstance(widget, QWidget):
                mark(widget, path)


def tagged(root: QWidget) -> list[tuple[QWidget, str]]:
    """(widget, full path) of each field widget under ``root`` (and root)."""
    found = []
    for widget in [root, *root.findChildren(QWidget)]:
        if own_tag(widget) is not None and not is_scope(widget):
            found.append((widget, path_of(widget)))
    return found


def find(root: QWidget, path: str) -> QWidget | None:
    """The field widget under ``root`` whose path is ``path``, else the one
    whose path ends with ``path`` at a part's start, else None."""
    ends = None
    for widget, found in tagged(root):
        if found == path:
            return widget
        if ends is None and found.endswith(("." + path, path if path.startswith("[") else "\0")):
            ends = widget
    return ends
