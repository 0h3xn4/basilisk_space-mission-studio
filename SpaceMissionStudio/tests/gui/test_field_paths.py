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

import re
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
    """A field's path is its ancestors' scopes and its own tag (a field
    above it is not part of it); a child of a field (the line edit of a
    spin box) gives the field's path; a scope gives the record's path; a
    widget outside any field gives none."""
    from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QLineEdit, QWidget

    from spacemissionstudio.gui.field_paths import find, path_of, scope, tag, tagged

    page = scope(QWidget(), "spacecraft[0]")
    form = scope(QWidget(page), "params")
    box = tag(QDoubleSpinBox(form), "noise_std")
    holder = tag(QWidget(form), "boresight")
    component = tag(QDoubleSpinBox(holder), "boresight[1]")
    label = QLabel(form)
    assert path_of(box) == "spacecraft[0].params.noise_std"
    assert path_of(box.findChild(QLineEdit)) == "spacecraft[0].params.noise_std"
    assert path_of(component) == "spacecraft[0].params.boresight[1]"
    assert path_of(label) == "" and path_of(None) == ""
    assert path_of(form) == "spacecraft[0].params"  # a scope's own path: the record it holds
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
        seen: dict = {}  # id -> the path a widget had when it was found (a form rebuilt by its edit loses it)

        def _widgets(self):
            found = super()._widgets()
            for _kind, widget in found:
                self.seen[id(widget)] = path_of(widget)
            return found

        def _record(self, kind, widget, expected, shown, label):
            alive = widget is not None and self.live.ok(widget)
            path = path_of(widget) if alive else self.seen.get(id(widget), "") if widget is not None else ""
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


# The generic forms (slice TR-R1a-18): a spacecraft's device forms and its
# pointing and control parameters. Name: (template, pages, mutate).
GENERIC: dict[str, tuple] = {
    "spacecraft": ("23", ("spacecraft 0",), None),
}


@pytest.mark.requires_gui
@pytest.mark.parametrize("name", sorted(GENERIC))
def test_each_tag_of_a_generic_form_is_the_field_its_widget_changes(name, qapp, monkeypatch):
    """Each tagged widget of the generic forms changes its tagged field and
    nothing outside its record (:func:`mismatches`); each widget of a ``ParamForm`` that changes a field has a
    tag; and the forms tag at least one widget that changes a field. These
    are the Python forms; the next test probes the C++ ones, field by field."""
    from spacemissionstudio.gui import native_pages

    monkeypatch.setattr(native_pages, "library", lambda: None)
    fe._answer_dialogs(monkeypatch)
    template, pages, mutate = GENERIC[name]
    page = GenericFormsPage(name, fe._scenario(fe._template(template), mutate), pages)
    found = probe(page, qapp)
    assert [bad for bad in mismatches(found) if bad[1]] == []
    untagged = [r.label for r, path, in_params in found if in_params and leaves(r.changes) and not path]
    assert untagged == []
    assert any(path and leaves(r.changes) for r, path, _ in found)


# -- every form (slice TR-R1a-19) -----------------------------------------------------------------

# Leaves that an edit changes besides its field: the records the app
# writes when a value is edited (a computed value's mark).
_WRITTEN = ("value_marks",)
# Fields that another field's widget sets too: a pattern of the widget's
# path, then (a pattern of the other leaves it may change, the reason).
COUPLED: dict[str, tuple] = {
    r"\.actuators\[\d+\]\.kind$": (r"\.magnetic_momentum_management\.wheel_speed_biases_rad_s$",
                                    "a reaction wheel added or taken away adds or takes away its bias row"),
    r"^operations\.activity_types\[\d+\]\.name$": (r"^operations\.(targets|locked)\[\d+\]\.activity$",
                                                  "a renamed activity type is renamed where it is named"),
    r"^model\.materials\[\d+\]\.name$": (r"^model\.(face_properties\[\d+\]|parts\[\d+\])\.material$",
                                         "a renamed material is renamed where a part or a face names it"),
    r"^model\.parts\[\d+\]\.name$": (r"^(model\.(face_properties|stowed)\[\d+\]\.part|"
                                     r".*\.mount\.part|model\.joints\[\d+\]\.parts\[\d+\])$",
                                     "a renamed part is renamed where a face, a pose, a mount or a joint names it"),
    r"^model\.groups\[\d+\]\.name$": (r"^model\.(parts\[\d+\]\.group|groups\[\d+\]\.parent|"
                                      r"joints\[\d+\]\.groups\[\d+\])$",
                                      "a renamed group is renamed where a part, a group or a joint names it"),
    r"^model\.parts\[\d+\]\.group$": (r"^model\.stowed\[\d+\]\.(position_b_m|rotation_deg)(\[\d\])?$",
                                      "a part put in a group keeps its stowed pose where it is, in the group's frame"),
    r"^(spacecraft|ground_stations)\[\d+\]\.name$": (r"[._](spacecraft|ground_station|target)$",
                                                  "a renamed spacecraft or station is renamed where it is named (E2E-D7)"),
    r"\.control_design(\.\w+)?$": (r"\.control_params\.(K|P)$",
                                    "a gain design works K and P out from the bandwidth and damping (GD-1)"),
    r"\.inertia_kg_m2(\[\d\])?$": (r"\.control_params\.(K|P)$",
                                    "with a gain design on, K and P follow the inertia (GD-1)"),
}


def mismatches(found: list) -> list:
    """(label, path, changed leaves) of each tagged widget that does not
    change its field, or changes a field outside its field's record (a
    kind's choice may set the other fields of its record), or untagged
    with a change: the path must be the full path."""
    bad = []
    for result, path, _in_params in found:
        coupled = [other for key, (other, _why) in COUPLED.items() if re.search(key, path)]
        changed = [leaf for leaf in leaves(result.changes)
                   if not leaf.startswith(_WRITTEN) and not any(re.search(other, leaf) for other in coupled)]
        if not changed:
            continue
        parent = path.rpartition(".")[0]

        def inside(leaf, field):
            return not field or leaf == field or leaf.startswith((field + ".", field + "["))

        # A leaf that holds the field: its optional record, added or taken away with the field's tick.
        if not path or not any(inside(leaf, path) or path.startswith(leaf + ".") for leaf in changed) \
                or not all(inside(leaf, parent) for leaf in changed):
            bad.append((result.label, path, changed))
    return bad


class ControllerPage(fe.EditorPage):
    """The group "Controller" of the spacecraft form (decision CTL-1)."""

    volatile = True  # another controller builds the rows again

    def root(self) -> list:
        from spacemissionstudio.gui.controller_choice import ControllerGroup

        return [group for r in super().root() for group in r.findChildren(ControllerGroup)]


@pytest.mark.requires_gui
@pytest.mark.parametrize("name", ["mrpSteering", "axes", "states"])
def test_every_field_of_the_controller_has_its_path(name, qapp, monkeypatch):
    """Each widget of a steering law and of a design of the user's own (gains
    with filters, state-space matrices) changes the field that its path
    names; the design's fields are all reached."""
    from test_designed_controller import _DESIGNS

    from spacemissionstudio.schema import attitude_controllers as controllers
    from spacemissionstudio.schema import flight_software as fs

    def choose(scenario) -> None:
        fe._without_the_model(scenario)
        section = (fs.FlightSoftwareConfig([fs.FswModuleConfig(fs.DESIGNED, design=_DESIGNS[name])])
                   if name in _DESIGNS else controllers.with_controller(None, controllers.new(name)))
        scenario.spacecraft[0].flight_software = section

    fe._answer_dialogs(monkeypatch)
    found = probe(ControllerPage(name, fe._scenario(fe._template("23"), choose), ("spacecraft 0",)), qapp)
    assert mismatches(found) == []
    reached = {path.split(".params.")[-1].split(".design.")[-1].partition("[")[0]
               for result, path, _ in found if leaves(result.changes)}
    assert reached >= {"mrpSteering": {"K1", "K3", "omega_max", "P", "Ki", "integralLimit"},
                       "axes": {"kp", "kd", "ki", "filters", "deadband_deg", "deadband_rate_deg_s", "max_torque_n_m",
                                "known_torque_n_m", "gyroscopic", "reference_acceleration"},
                       # The probe's text for B has the wrong size, which the form refuses.
                       "states": {"states.a", "states.c", "states.d", "states.sample_time_s"}}[name]


# The pages whose forms are tagged later, with the backlog slice: none since TR-R1a-19b.
LATER: dict[str, str] = {}


def test_each_later_page_is_a_page_of_the_editability_test():
    """:data:`LATER` names pages that ``test_field_editability.py`` has."""
    assert set(LATER) <= set(fe.PAGES)


@pytest.mark.requires_gui
@pytest.mark.parametrize("name", [case for case in fe.cases(every_part=True) if fe.split_case(case)[0] not in LATER])
def test_every_field_a_form_reaches_has_its_path(name, qapp, monkeypatch):
    """Each widget that ``test_field_editability.py`` finds changes a field
    has a tag; the tag is the full path of a field it changes, and the
    other fields it changes are of the same record."""
    fe._answer_dialogs(monkeypatch)
    assert mismatches(probe(fe.make_page(name), qapp)) == []
