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

"""Each form widget's scenario path (``gui/field_paths.py``) is the field
that the widget really changes (slices TR-R1a-18 and TR-R1a-19, design
section 5.4).

The probe of ``tests/field_probe.py`` changes each widget as a user does
and reads back what changed in the scenario. Here each change is compared
with the path that the widget is tagged with.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_field_editability as fe  # noqa: E402


# -- the path helpers ----------------------------------------------------------------------------

def test_join_puts_a_dot_between_keys_and_none_before_an_index():
    """``join`` writes a path as the scenario's JSON is read."""
    from spacemissionstudio.gui.field_paths import join

    assert join("spacecraft[0]", "sensors[1]", "params", "noise_std") == "spacecraft[0].sensors[1].params.noise_std"
    assert join("params", "boresight", "[2]") == "params.boresight[2]"
    assert join("", "params", "") == "params"


@pytest.mark.requires_gui
def test_path_of_joins_the_scopes_above_a_field(qapp):
    """A field's path is its ancestors' scopes and its own tag; a child of a
    field (the line edit of a spin box) gives the field's path; a widget
    outside any field gives none."""
    from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QLineEdit, QWidget

    from spacemissionstudio.gui.field_paths import find, path_of, scope, tag, tagged

    page = scope(QWidget(), "spacecraft[0]")
    form = scope(QWidget(page), "params")
    box = tag(QDoubleSpinBox(form), "noise_std")
    holder = tag(QWidget(form), "boresight")
    component = tag(QDoubleSpinBox(holder), "[1]")
    label = QLabel(form)
    assert path_of(box) == "spacecraft[0].params.noise_std"
    assert path_of(box.findChild(QLineEdit)) == "spacecraft[0].params.noise_std"
    assert path_of(component) == "spacecraft[0].params.boresight[1]"
    assert path_of(label) == "" and path_of(form) == "" and path_of(None) == ""
    assert find(page, "spacecraft[0].params.boresight[1]") is component
    assert find(page, "params.noise_std") is box
    assert len(tagged(page)) == 3
    page.deleteLater()


# -- the probe -----------------------------------------------------------------------------------

def leaves(changes: list) -> list[str]:
    """The path of each value that differs in the probe's ``changes``, down
    through dicts and lists of the same length (a dict's key that is only
    in one of them is a leaf)."""
    found: list[str] = []

    def walk(path, old, new):
        if isinstance(old, dict) and isinstance(new, dict):
            for key in sorted(set(old) | set(new), key=str):
                if key not in old or key not in new:
                    found.append(f"{path}.{key}")
                elif old[key] != new[key]:
                    walk(f"{path}.{key}", old[key], new[key])
        elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new) and old:
            for index, (a, b) in enumerate(zip(old, new)):
                if a != b:
                    walk(f"{path}[{index}]", a, b)
        else:
            found.append(path)

    for _record, _field, path, old, new in changes:
        walk(path, old, new)
    return found


def agrees(path: str, leaf: str) -> bool:
    """Whether the changed value ``leaf`` is the field ``path`` or inside it.
    ``path`` may be relative: then it must match the end of ``leaf`` from
    the start of a part."""
    starts = [0] + [i + 1 for i, c in enumerate(leaf) if c == "."] + [i for i, c in enumerate(leaf) if c == "["]
    for start in starts:
        tail = leaf[start:]
        if tail == path or tail.startswith((path + ".", path + "[")):
            return True
    return False


def generic_forms(roots: list) -> list:
    """The generic forms under ``roots``: each ``InlineForm``, and each
    ``ParamForm`` that is not inside one."""
    from spacemissionstudio.gui.inline_form import InlineForm
    from spacemissionstudio.gui.param_form import ParamForm

    inline = [w for r in roots for w in r.findChildren(InlineForm)]
    params = [w for r in roots for w in r.findChildren(ParamForm)
              if not any(i.isAncestorOf(w) for i in inline)]
    return inline + params


class GenericFormsPage(fe.EditorPage):
    """The generic forms of Scenario editor pages, each list's first row
    shown in its form."""

    def load(self) -> None:
        from spacemissionstudio.gui.inline_form import InlineForm

        super().load()
        for inline in (w for r in super().root() for w in r.findChildren(InlineForm)):
            if inline._list.count():
                inline._list.setCurrentRow(0)

    def root(self) -> list:
        return generic_forms(super().root())


def probe(page, qapp) -> list:
    """(result, the widget's path, whether the widget is in a ``ParamForm``)
    of each probe on ``page``."""
    import field_probe as fp
    from PySide6.QtCore import QCoreApplication, QEvent

    from spacemissionstudio.gui.field_paths import path_of
    from spacemissionstudio.gui.param_form import ParamForm

    found = []

    class PathProber(fp.Prober):
        def _record(self, kind, widget, expected, shown, label):
            alive = widget is not None and self.live.ok(widget)
            path = path_of(widget) if alive else ""
            in_params = False
            node = widget if alive else None
            while node is not None and not in_params:
                in_params = isinstance(node, ParamForm)
                node = node.parentWidget()
            record = super()._record(kind, widget, expected, shown, label)
            found.append((self.results[-1], path, in_params))
            return record

    def settle_events() -> None:
        qapp.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    try:
        PathProber(page, settle_events).run()
    finally:
        page.close()
        settle_events()
    return found


def disagreements(found: list) -> list:
    """(label, path, changed leaves) of each tagged widget whose change is
    not its field."""
    bad = []
    for result, path, _in_params in found:
        changed = leaves(result.changes)
        if path and changed and not all(agrees(path, leaf) for leaf in changed):
            bad.append((result.label, path, changed))
    return bad


# The generic forms (slice TR-R1a-18): a spacecraft's device forms and its
# pointing and control parameters. Name: (template, pages, mutate).
GENERIC: dict[str, tuple] = {
    "spacecraft": ("23", ("spacecraft 0",), None),
}


@pytest.mark.requires_gui
@pytest.mark.parametrize("name", sorted(GENERIC))
def test_each_tag_of_a_generic_form_is_the_field_its_widget_changes(name, qapp, monkeypatch):
    """Each tagged widget of the generic forms changes its tagged field and
    nothing else; each widget of a ``ParamForm`` that changes a field has a
    tag; and the forms tag at least one widget that changes a field."""
    fe._answer_dialogs(monkeypatch)
    template, pages, mutate = GENERIC[name]
    page = GenericFormsPage(name, fe._scenario(fe._template(template), mutate), pages)
    found = probe(page, qapp)
    assert disagreements(found) == []
    untagged = [r.label for r, path, in_params in found if in_params and leaves(r.changes) and not path]
    assert untagged == []
    assert any(path and leaves(r.changes) for r, path, _ in found)
