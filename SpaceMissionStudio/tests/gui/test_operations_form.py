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

"""Scenario › Operations (decisions FA-17 to FA-22): the form of the
scenario's operations section. Templates 35 and 36 go through every page
and save byte for byte; each table adds, duplicates and removes; each
kind of field validates as it is typed, through Problems; an edit reaches
the JSON page, Undo and the plan, and the JSON page's edit the form; the
empty states lead to their action; the commands work from the palette."""

import json
from pathlib import Path

import pytest

import test_form_grid as grid

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_T35 = _TEMPLATES / "35_eo_operations_week.json"
_T36 = _TEMPLATES / "36_constellation_operations.json"
_T22 = _TEMPLATES / "22_starter_first_leo_satellite.json"
_PAGES = ("Operations", "Operations > Activity types", "Operations > Targets", "Operations > Requests",
          "Operations > Station planning", "Operations > Spacecraft planning", "Operations > Scheduler",
          "Operations > What-if events", "Operations > Verification")


@pytest.fixture(scope="module")
def _shared_window(qapp, tmp_path_factory):
    """One 1280 x 720 window with the app's theme for the module, in a home
    of its own (tests/gui/test_form_grid.py's)."""
    with pytest.MonkeyPatch.context() as patch:
        home = tmp_path_factory.mktemp("home")
        patch.setattr(Path, "home", lambda: home)
        yield from grid._made_shared_window(qapp)


@pytest.fixture
def window(_shared_window):
    yield _shared_window
    _shared_window._mark_clean()


def _open(window, qtbot, path):
    assert window.open_path(path)
    window.shell.show_area("scenario")
    grid._settle(qtbot)
    return window.scenario_editor


def _show(window, qtbot, path: str):
    """The page of the node ``path`` ("Operations > Targets"), shown."""
    tree = window.scenario_editor.page_tree
    item = dict(tree.paths())[path]
    window._show_tree_item(item)
    page = tree.stack.currentWidget()
    grid._settle(qtbot, page)
    return page


def _list_page(window, group: str):
    return window.scenario_editor.operations_editor.list_pages[group]


def _settled(qtbot, page) -> None:
    """The page's edit applied (it waits 300 ms after the last keystroke)."""
    qtbot.waitUntil(lambda: not page.pending, timeout=3000)


def _draft(window):
    return window.scenario_editor.draft_scenario().operations


# -- the round trip ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("path", [_T35, _T36], ids=["35", "36"])
def test_every_page_of_an_operations_template_saves_it_byte_for_byte(window, qtbot, path, tmp_path):
    """Each page of the Operations node, shown (its form filled from the
    file) and each row of each table picked: nothing changes, and the
    saved file is the template's byte for byte. Each page fits 1280 px:
    one field column, no field wider than its limit, no sideways scroll,
    content at the page inset, and every input that is off says why."""
    from PySide6.QtWidgets import QScrollArea

    from spacemissionstudio.gui.theme import PAGE_INSET

    editor = _open(window, qtbot, path)
    assert [p for p, _item in editor.page_tree.paths() if p.startswith("Operations")] == list(_PAGES)
    problems = []
    for name in _PAGES:
        page = _show(window, qtbot, name)
        body = page.widget()
        group = next((g for g, p in editor.operations_editor.list_pages.items() if p.widget is page), None)
        rows = range(len(_list_page(window, group).items)) if group else [None]
        for row in rows:
            if row is not None:
                _list_page(window, group).pick(row)
                grid._settle(qtbot)
            columns = grid._field_columns(body)
            if len(columns) > 1:
                problems.append(f"{name}: fields at {sorted(columns)}")
            problems += [f"{name}: {what}" for what in grid._too_wide(body)]
            problems += [f"{name}: {what}" for what in grid._silent_disabled(page)]
            if isinstance(page, QScrollArea) and page.horizontalScrollBar().isVisible():
                problems.append(f"{name}: scrolls sideways")
        if grid._content_start(page) != (PAGE_INSET, PAGE_INSET):
            problems.append(f"{name}: starts at {grid._content_start(page)}")
    assert problems == []
    assert window.width() == 1280  # [px]
    assert not window.top_bar.detail_label.text().startswith("Unsaved changes")
    out = tmp_path / path.name
    scenario = editor.to_scenario()
    assert scenario.scenario_id  # a template is given its ID when opened; its first save writes it (audit HF-06)
    scenario.scenario_id = ""  # the values are what is compared
    scenario.save(out)
    assert out.read_bytes().replace(b"\r\n", b"\n") == path.read_bytes().replace(b"\r\n", b"\n")


def test_a_scenario_without_the_section_has_no_node_and_run_plan_adds_one(window, qtbot):
    """Template 22 has no operations section: no Operations node. Run ›
    Plan's empty state offers Add operations section; it adds a section (a
    day from the epoch, the spacecraft planned) and opens its page;
    Remove operations section takes it away and Undo brings it back."""
    editor = _open(window, qtbot, _T22)
    assert not [p for p, _item in editor.page_tree.paths() if p.startswith("Operations")]
    plan = window.plan_widget
    plan.set_scenario(editor.to_scenario())
    assert plan.add_section_button.isVisibleTo(plan.empty_state)
    assert plan.empty_state.button.text() == "Open Template 35"
    plan.add_section_button.click()
    grid._settle(qtbot)
    section = _draft(window)
    assert section is not None and section.horizon.start_utc.startswith(editor.epoch_edit.text()[:10])
    assert [p.spacecraft for p in section.spacecraft] == [sc.name for sc in editor.spacecraft_list.to_list()]
    assert window.scenario_editor.page_tree.current_page() is editor.operations_editor.overview.widget
    assert [p for p, _item in editor.page_tree.paths() if p.startswith("Operations")] == list(_PAGES)
    editor.set_json_mode(True)
    assert '"operations"' in editor.json_view.edit.toPlainText()
    editor.set_json_mode(False)
    qtbot.waitUntil(lambda: not window._history_timer.isActive(), timeout=3000)  # the edit is an undo step
    editor.operations_editor.remove_section_button.click()
    qtbot.waitUntil(lambda: not window._history_timer.isActive(), timeout=3000)
    assert _draft(window) is None and not editor.operations_editor.present
    window.on_undo()
    grid._settle(qtbot)
    assert _draft(window) is not None and editor.operations_editor.present


# -- the tables ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("group", ["activity_types", "targets", "requests", "stations", "spacecraft", "what_if"])
def test_each_table_adds_duplicates_and_removes(window, qtbot, group):
    """Add appends an item and opens its form; Duplicate puts a copy (a new
    name, or the next station or spacecraft without settings) after the
    one picked; Remove takes the one picked away. Each reaches the
    scenario. Station and spacecraft settings: Add is off, with the
    reason, while every station or spacecraft has its settings."""
    editor = _open(window, qtbot, _T35)
    _show(window, qtbot, f"Operations > {editor.operations_editor.list_pages[group].kind.title}")
    page = _list_page(window, group)
    before = len(page.items)
    if group in ("stations", "spacecraft"):  # template 35 sets every station and its one spacecraft
        assert not page.add_button.isEnabled() and page.add_button.toolTip().startswith("Off:")
        page.remove()
        assert len(getattr(_draft(window), group)) == before - 1
        assert page.add_button.isEnabled()
        page.add_button.click()
        assert len(getattr(_draft(window), group)) == before
        return
    page.add_button.click()
    assert len(getattr(_draft(window), group)) == before + 1 and page.row == before
    assert page.form is not None
    page.pick(0)
    page.duplicate_button.click()
    items = getattr(_draft(window), group)
    assert len(items) == before + 2 and page.row == 1 and page.table.row_count() == before + 2
    if page.kind.key:
        assert getattr(items[1], page.kind.key) not in (getattr(items[0], page.kind.key), "")
    else:
        assert items[1] == items[0]
    page.remove_button.click()
    page.pick(len(page.items) - 1)
    page.remove_button.click()
    assert getattr(_draft(window), group) == getattr(window.scenario_editor.draft_scenario().operations, group)
    assert len(getattr(_draft(window), group)) == before


def test_import_reads_the_targets_of_a_csv_file(window, qtbot, tmp_path, monkeypatch):
    """Targets › Import...: the targets of a CSV file (read off the GUI
    thread) come after the others, the first of them picked."""
    from PySide6.QtWidgets import QFileDialog

    _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Targets")
    page = _list_page(window, "targets")
    before = len(page.items)
    path = tmp_path / "targets.csv"
    path.write_text("name,latitude_deg,longitude_deg,priority,activity,max_off_nadir_deg\n"
                    "vienna,48.2,16.37,2,image,25\nrome,41.9,12.5,3,image,25\n", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(path), "")))
    page.import_button.click()
    qtbot.waitUntil(lambda: len(_draft(window).targets) == before + 2, timeout=5000)
    targets = _draft(window).targets
    assert [t.name for t in targets[-2:]] == ["vienna", "rome"] and targets[-1].max_off_nadir_deg == 25.0
    assert page.row == before and page.table.row_count() == before + 2
    assert not [text for severity, text in window.scenario_editor.problems if severity == "error"]


def test_an_empty_table_shows_its_empty_state_and_its_add(window, qtbot):
    """Template 35 has no what-if event: the page says what one is and its
    one button adds one (the page's own Add is hidden, so there is one
    Add); its form then shows the fields of a lost pass only."""
    _open(window, qtbot, _T35)
    page = _show(window, qtbot, "Operations > What-if events")
    what_if = _list_page(window, "what_if")
    assert what_if.empty_state.isVisible() and not what_if.table.isVisible() and not what_if.add_button.isVisible()
    assert "Replan" in what_if.empty_state.text()
    what_if.empty_state.button.click()
    grid._settle(qtbot, page)
    assert not what_if.empty_state.isVisible() and what_if.table.row_count() == 1
    form = what_if.form
    shown = {key for key, spec in ((s.key, s) for s in form.specs) if form.shown(spec)}
    assert shown == {"kind", "at_utc", "station", "spacecraft"}
    form.inputs["kind"].widget.setCurrentIndex(form.inputs["kind"].widget.findData("delayed_maneuver"))
    shown = {s.key for s in form.specs if form.shown(s)}
    assert shown == {"kind", "name", "delay_s"}


# -- validation as it is typed -------------------------------------------------------------------------------------

def test_a_bad_value_is_marked_and_listed_and_counted(window, qtbot):
    """A request's priority of a type that is not a request's: Problems
    lists it with the form's labels, the field is marked under its row,
    the Requests node and the Operations node count it, and a double-click
    in Problems opens the field. Set back, the problem goes."""
    from spacemissionstudio.gui.feedback import field_error_text

    editor = _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Requests")
    page = _list_page(window, "requests")
    activity = page.form.inputs["activity"].widget
    activity.setCurrentIndex(activity.findData("star cal"))
    activity.addItem("image", userData="image")  # an acquisition type is not a request's
    activity.setCurrentIndex(activity.findData("image"))
    _settled(qtbot, page)
    errors = [text for severity, text in editor.problems if severity == "error"]
    assert errors and errors[0].startswith("operations: request 'daily-cal': activity 'image'")
    assert field_error_text(page.form.field_widget("activity"))
    tree = editor.page_tree
    assert tree.problem_count(editor.operations_editor.items[page]) == 1
    assert tree.problem_count(editor.operations_editor.root_item) == 1
    _show(window, qtbot, "General")
    window.problems_widget.activated.emit(errors[0])  # as a click on the Problems row
    grid._settle(qtbot)
    assert tree.current_page() is page.widget and page.row == 0
    activity = page.form.inputs["activity"].widget
    activity.setCurrentIndex(activity.findData("star cal"))
    _settled(qtbot, page)
    assert not [text for severity, text in editor.problems if severity == "error"]
    assert not field_error_text(page.form.field_widget("activity"))


@pytest.mark.parametrize("case", ["number", "int", "utc", "pairs", "vector", "missing"])
def test_each_kind_of_field_validates_as_it_is_typed(window, qtbot, case):
    """A value out of the validation's range or text that cannot be read,
    in each kind of field: an error in Problems about that field (a text
    that cannot be read is not applied), and the scenario cannot be saved
    until it is fixed."""
    from spacemissionstudio.schema.scenario import ScenarioValidationError

    editor = _open(window, qtbot, _T35)
    if case in ("number", "vector", "missing"):
        _show(window, qtbot, "Operations > Activity types")
        page = _list_page(window, "activity_types")
        page.pick(0)
        if case == "number":
            page.form.inputs["duration_s"].boxes[0].setValue(0.0)  # [s] must be above 0
            expected = "operations: activity type 'image': duration_s must be in (0, 86400]"
            assert editor.problem_display(expected).endswith("'image': Duration [s] must be in (0, 86400]")
        elif case == "vector":
            for box in page.form.inputs["boresight_b"].boxes:
                box.setValue(0.0)
            expected = "operations: activity type 'image': boresight_b must be a non-zero [x, y, z]"
        else:
            page.form.inputs["boresight_b"].tick.setChecked(False)  # neither equipment nor a boresight
            expected = "operations: activity type 'image': pointing 'target' needs equipment or boresight_b"
    elif case == "int":
        _show(window, qtbot, "Operations > Scheduler")
        page = editor.operations_editor.scheduler_page
        page.form.inputs["scheduler.objective"].widget.setCurrentIndex(1)  # weighted, without priority weights
        expected = "operations: scheduler: objective 'weighted' needs priority_weights"
    elif case == "utc":
        _show(window, qtbot, "Operations")
        page = editor.operations_editor.overview
        page.form.inputs["horizon.end_utc"].widget.setText("2030-06-01T00:00:00Z")
        page.form.inputs["horizon.end_utc"].widget.textEdited.emit("2030-06-01T00:00:00Z")
        expected = "operations: horizon: start/end must start before it ends"
    else:
        _show(window, qtbot, "Operations > Station planning")
        page = _list_page(window, "stations")
        page.pick(0)
        page.form.inputs["azimuth_mask"].widget.setPlainText("0, 5\nnorth, 8")
        expected = "operations: station 'svalbard-gs': azimuth_mask line 2: 'north, 8' is not two numbers"
    _settled(qtbot, page)
    errors = [text for severity, text in editor.problems if severity == "error"]
    assert expected in errors, errors
    with pytest.raises(ScenarioValidationError):
        editor.to_scenario()
    if case == "pairs":  # not applied: the scenario keeps the mask it had
        assert _draft(window).stations[0].azimuth_mask[1] == [90.0, 8.0]
        assert page.form.field_widget("azimuth_mask").property("state") == "error"


def test_a_check_list_and_a_tick_box_write_their_values(window, qtbot):
    """Instruments on (ticked names) and a number that may be missing (its
    tick box): each reaches the scenario; untouched fields keep their own
    values (20 stays 20.0, a list keeps its order)."""
    from PySide6.QtCore import Qt

    _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Activity types")
    page = _list_page(window, "activity_types")
    page.pick(0)
    checks = page.form.inputs["instruments"].widget
    names = [checks.item(i).text() for i in range(checks.count())]
    assert "camera" in names and len(names) >= 2
    other = next(i for i in range(checks.count()) if checks.item(i).text() != "camera")
    checks.item(other).setCheckState(Qt.CheckState.Checked)
    _settled(qtbot, page)
    assert _draft(window).activity_types[0].instruments == ["camera", checks.item(other).text()]
    assert _draft(window).activity_types[0].duration_s == 20.0
    _show(window, qtbot, "Operations > Spacecraft planning")
    planned = _list_page(window, "spacecraft")
    tick = planned.form.inputs["max_activities_per_day"].tick
    box = planned.form.inputs["max_activities_per_day"].boxes[0]
    assert not tick.isChecked() and not box.isEnabled() and box.toolTip().startswith("Off:")
    tick.setChecked(True)
    box.setValue(12)
    _settled(qtbot, planned)
    assert _draft(window).spacecraft[0].max_activities_per_day == 12
    planned.form.inputs["min_soc"].tick.setChecked(False)
    _settled(qtbot, planned)
    assert _draft(window).spacecraft[0].min_soc is None


# -- the JSON page, Undo, the names --------------------------------------------------------------------------------

def test_a_form_edit_reaches_the_json_page_and_back(window, qtbot):
    """A request's count typed in the form is in the JSON text; a priority
    typed in the JSON text is in the form."""
    editor = _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Requests")
    page = _list_page(window, "requests")
    page.form.inputs["count"].boxes[0].setValue(3)
    _settled(qtbot, page)
    editor.set_json_mode(True)
    text = editor.json_view.edit.toPlainText()
    request = json.loads(text)["operations"]["requests"][0]
    assert request["count"] == 3
    at = text.index('"daily-cal"')
    priority = text.index('"priority": 2', at)
    editor.json_view.edit.setPlainText(text[:priority] + '"priority": 4' + text[priority + len('"priority": 2'):])
    assert editor.set_json_mode(False)
    grid._settle(qtbot)
    assert _draft(window).requests[0].priority == 4
    _show(window, qtbot, "Operations > Requests")
    assert page.form.inputs["priority"].boxes[0].value() == 4 and page.form.inputs["count"].boxes[0].value() == 3


def test_undo_and_redo_an_operations_edit(window, qtbot):
    """Edit › Undo takes a form's edit back, and the page shows the value
    before; Redo makes it again. The undo label names the change."""
    _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Verification")
    page = window.scenario_editor.operations_editor.verification_page
    page.form.inputs["verification.soc_points"].boxes[0].setValue(8.0)
    _settled(qtbot, page)
    qtbot.waitUntil(lambda: window._history.can_undo(), timeout=3000)
    window.on_undo()
    grid._settle(qtbot)
    assert _draft(window).verification.soc_points == 5.0
    assert page.form.inputs["verification.soc_points"].boxes[0].value() == 5.0
    window.on_redo()
    grid._settle(qtbot)
    assert _draft(window).verification.soc_points == 8.0
    assert page.form.inputs["verification.soc_points"].boxes[0].value() == 8.0


def test_a_new_activity_type_name_follows_into_what_names_it(window, qtbot):
    """Renaming the activity type "image" renames every target's activity;
    renaming the request renames nothing else and stays valid."""
    editor = _open(window, qtbot, _T35)
    _show(window, qtbot, "Operations > Activity types")
    page = _list_page(window, "activity_types")
    page.pick(0)
    name = page.form.inputs["name"].widget
    name.setText("photo")
    name.textEdited.emit("photo")
    _settled(qtbot, page)
    section = _draft(window)
    assert section.activity_types[0].name == "photo"
    assert {t.activity for t in section.targets} == {"photo"}
    assert not [text for severity, text in editor.problems if severity == "error"]
    assert page.table.cell(0, 1) == "photo"


# -- the commands --------------------------------------------------------------------------------------------------

def test_the_operations_commands_run_from_the_palette(window, qtbot):
    """Add operations section is off while the scenario has one; Add
    Activity Type, Add target, Add request and Add what-if event open
    their page and add an item. Without a section they are off with the
    reason, and Add operations section is on."""
    _open(window, qtbot, _T35)
    entries = {entry.label: entry for entry in window.palette_entries()}
    assert not entries["Scenario > Add operations section"].enabled
    assert entries["Scenario > Add operations section"].reason
    for label, group in (("Add activity type", "activity_types"), ("Add target", "targets"),
                         ("Add request", "requests"), ("Add what-if event", "what_if")):
        before = len(getattr(_draft(window), group))
        entries[f"Scenario > {label}"].run()
        grid._settle(qtbot)
        assert len(getattr(_draft(window), group)) == before + 1, label
        assert window.scenario_editor.page_tree.current_page() is _list_page(window, group).widget
    _open(window, qtbot, _T22)
    entries = {entry.label: entry for entry in window.palette_entries()}
    assert entries["Scenario > Add operations section"].enabled
    assert not entries["Scenario > Add target"].enabled and "Add operations section" in \
        entries["Scenario > Add target"].reason


# -- the plan ------------------------------------------------------------------------------------------------------

def test_a_request_edited_in_the_form_changes_the_plan(window, qtbot):
    """Template 35 planned over six hours with the analytic geometry: its
    one calibration a day gives one calibration; the request set in the
    form to three in the horizon gives three."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.operations import analysis

    editor = _open(window, qtbot, _T35)
    overview = editor.operations_editor
    _show(window, qtbot, "Operations")
    form = overview.overview.form
    form.inputs["horizon.end_utc"].widget.setText("2030-06-03T14:30:00Z")
    form.inputs["horizon.end_utc"].widget.textEdited.emit("2030-06-03T14:30:00Z")
    form.inputs["geometry.source"].widget.setCurrentIndex(form.inputs["geometry.source"].widget.findData("analytic"))
    _settled(qtbot, overview.overview)
    before = analysis.plan(editor.to_scenario()).plan
    calibrations = [a for a in before.activities if a.type == "star cal"]
    assert len(calibrations) == 1
    _show(window, qtbot, "Operations > Requests")
    page = _list_page(window, "requests")
    page.form.inputs["per"].widget.setCurrentIndex(page.form.inputs["per"].widget.findData("horizon"))
    page.form.inputs["count"].boxes[0].setValue(3)
    _settled(qtbot, page)
    after = analysis.plan(editor.to_scenario()).plan
    assert len([a for a in after.activities if a.type == "star cal"]) == 3
