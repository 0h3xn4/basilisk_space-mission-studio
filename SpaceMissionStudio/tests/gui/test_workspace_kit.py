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
"""The workspace kit and the rail order (workspaces review 2026-12, slice
W0-2): the rail table and its shortcuts, a subject workspace added to the
rail later in its place, the side lists' rows (WK-14), and the kit's pages:
Overview, spacecraft picker, borrowed form section, group plots, events."""

import warnings
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_ICONS = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "gui" / "assets" / "icons" / "lucide"


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def _content():
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

    widget = QWidget()
    QVBoxLayout(widget).addWidget(QLabel("a workspace"))
    return widget


# -- the rail table -----------------------------------------------------------------------------------------------

def test_the_rail_table_is_in_the_order_of_the_work_with_one_shortcut_each():
    """Home to Results, the five subject workspaces, Thermal and Software,
    then Timeline and Exports (D-2; X-1 folded the Budgets area in). Ctrl+1
    to Ctrl+9 keep their areas, but Ctrl+5 goes to Spacecraft model (it
    was Budgets'); the other workspaces take Ctrl+Shift+2 to Ctrl+Shift+5
    in rail order. Every icon is bundled; the command areas know every
    rail area."""
    from spacemissionstudio.gui.actions import AREAS
    from spacemissionstudio.gui.shell import RAIL_AREAS

    assert [slot.id for slot in RAIL_AREAS] == [
        "home", "scenario", "run", "results", "model", "orbit", "attitude", "power", "comms",
        "thermal", "software", "timeline", "reports"]
    keys = {slot.id: slot.keys for slot in RAIL_AREAS}
    assert [keys[a] for a in ("home", "scenario", "run", "results", "model", "timeline", "reports", "thermal",
                              "software")] == [f"Ctrl+{n}" for n in range(1, 10)]
    assert [slot.keys for slot in RAIL_AREAS if slot.later] == ["Ctrl+5"] + [f"Ctrl+Shift+{n}" for n in range(2, 6)]
    assert [slot.id for slot in RAIL_AREAS if slot.later] == ["model", "orbit", "attitude", "power", "comms"]
    assert len({slot.keys for slot in RAIL_AREAS}) == len(RAIL_AREAS)
    assert all((_ICONS / f"{slot.icon}.svg").is_file() for slot in RAIL_AREAS)
    assert [area for area in AREAS if area not in ("settings", "help", "global")] == [s.id for s in RAIL_AREAS]
    names = {slot.id: (slot.label, slot.name) for slot in RAIL_AREAS}
    assert names["model"] == ("Model", "Spacecraft model")
    assert names["power"] == ("Power", "Power")


def test_the_window_shows_the_rail_in_the_table_order_without_the_workspaces_to_come(window):
    """The window's rail and Go menu follow RAIL_AREAS; the workspaces
    still to come have no button and no registered Go command yet, but
    their place in MENUS. All five subject workspaces are on the rail
    from the window's build (slices M-2, O-1, A-1, P-1, C-1)."""
    from spacemissionstudio.gui.menu_bar import command_ids
    from spacemissionstudio.gui.shell import RAIL_AREAS

    built = {"model", "orbit", "attitude", "power", "comms"}  # the subject workspaces their slices added
    shown = [slot.id for slot in RAIL_AREAS if not slot.later or slot.id in built]
    assert shown == ["home", "scenario", "run", "results", "model", "orbit", "attitude", "power", "comms",
                     "thermal", "software", "timeline", "reports"]
    assert [area.id for area in window.shell.page_areas()] == shown + ["settings"]
    rail = window.shell.rail
    top = [rail._top.itemAt(i).widget() for i in range(rail._top.count())]
    assert top == [rail.buttons[a] for a in shown]
    go = [action.objectName() for action in window.menus["Go"].actions() if action.objectName().startswith("go.")]
    assert go == [f"go.{a}" for a in shown]
    assert all(f"go.{slot.id}" in command_ids() for slot in RAIL_AREAS)
    assert not any(f"go.{slot.id}" in window.commands for slot in RAIL_AREAS if slot.later and slot.id not in built)


def test_a_workspace_added_later_takes_its_place_on_the_rail_the_go_menu_and_the_palette(window, qtbot):
    """add_workspace_area puts each workspace between Results and Thermal (in
    table order among the workspaces), its Go command in the Go menu in its
    place with its key, the palette's Go to, and the empty state
    while no scenario is open. The rail shows the short label; the header,
    the tooltip and the Go command the full name. The window adds all five
    subject workspaces itself (slices M-2, O-1, A-1, P-1, C-1), and an area
    cannot be added twice."""
    from PySide6.QtCore import Qt

    page = window.shell.page("model")  # added by the window itself (slice M-2)
    assert page.content is window.model_workspace and page.title_label.text() == "Spacecraft model"
    assert window.shell.page("power").content is window.power_workspace
    with pytest.raises(ValueError):
        window.add_workspace_area("thermal", _content())  # on the rail from the start
    with pytest.raises(ValueError):
        window.add_workspace_area("power", _content())  # added already
    order = [area.id for area in window.shell.page_areas()]
    assert [a for a in order if a in ("results", "model", "orbit", "attitude", "power", "comms",
                                      "thermal")] == [
        "results", "model", "orbit", "attitude", "power", "comms", "thermal"]
    assert order.index("model") == order.index("results") + 1
    assert order.index("comms") == order.index("power") + 1 == order.index("model") + 4
    rail = window.shell.rail
    top = [rail._top.itemAt(i).widget() for i in range(rail._top.count())]
    assert [top.index(rail.buttons[a]) for a in ("model", "orbit", "attitude", "power", "comms")] == [4, 5, 6, 7, 8]
    assert rail.buttons["model"].text() == "Model"
    assert rail.buttons["model"].toolTip() == "Spacecraft model (Ctrl+5)"
    assert rail.buttons["orbit"].toolTip() == "Orbit and lifetime (Ctrl+Shift+2)"
    assert window.commands.action("go.model").text() == "Go to Spacecraft model"
    go = [action.objectName() for action in window.menus["Go"].actions() if action.objectName().startswith("go.")]
    assert [g for g in go if g in ("go.results", "go.model", "go.orbit", "go.attitude", "go.power",
                                   "go.comms", "go.thermal")] == [
        "go.results", "go.model", "go.orbit", "go.attitude", "go.power", "go.comms", "go.thermal"]
    assert go.index("go.power") == go.index("go.attitude") + 1 == go.index("go.model") + 3
    for area in ("model", "orbit", "attitude", "power", "comms"):
        assert window.shell.page(area).showing_empty, area  # nothing open: the work areas say so
    labels = {entry.label for entry in window.palette_entries()}
    assert {"Go to > Spacecraft model", "Go to > Orbit and lifetime", "Go to > Power"} <= labels

    window.resize(1400, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    # Its shortcuts take key presses. Qt's own active window is what the shortcut map checks:
    # activateWindow is only a request to the window system, which other test workers' windows can
    # refuse on Windows (as in test_keyboard_cursor.py and test_power_workspace.py).
    from PySide6.QtWidgets import QApplication

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(window)
    assert QApplication.activeWindow() is window
    qtbot.keyClick(window, Qt.Key.Key_4, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert window.shell.current_area() == "power"
    assert window.open_path(_TEMPLATES / "33_microsat_thermal.json")
    assert not window.shell.page("power").showing_empty
    window.commands.action("go.model").trigger()
    assert window.shell.current_area() == "model"
    assert window.top_bar.breadcrumb_label.text().startswith("Spacecraft model")


def test_place_command_puts_a_late_command_before_the_next_entry_of_its_menu(qapp):
    """Go commands registered after the menu bar was built land in their
    MENUS order, once each; a command MENUS does not place is refused."""
    from PySide6.QtWidgets import QMenuBar, QWidget

    from spacemissionstudio.gui.actions import ActionRegistry
    from spacemissionstudio.gui.menu_bar import build_menu_bar, place_command

    owner = QWidget()
    registry = ActionRegistry(owner)
    from spacemissionstudio.gui.menu_bar import command_ids

    for command_id in command_ids():
        if command_id not in ("go.attitude", "go.comms", "go.model"):
            registry.add(command_id, command_id, category="Test", area="global")
    bar = QMenuBar()
    menus = build_menu_bar(bar, registry, lambda _action: None)
    go = menus["Go"]
    for command_id in ("go.comms", "go.model", "go.attitude"):
        registry.add(command_id, command_id, category="Test", area="global")
        assert place_command(menus, registry, command_id)
        assert place_command(menus, registry, command_id)  # once only
    names = [a.objectName() for a in go.actions() if a.objectName().startswith("go.")]
    assert names == ["go.home", "go.scenario", "go.run", "go.results", "go.model", "go.orbit",
                     "go.attitude", "go.power", "go.comms", "go.thermal", "go.software", "go.timeline", "go.reports"]
    registry.add("not.placed", "x", category="Test", area="global")
    assert not place_command(menus, registry, "not.placed")
    bar.deleteLater()
    owner.deleteLater()


# -- the side lists (WK-14) ---------------------------------------------------------------------------------------

def test_every_workspace_list_has_the_scenario_trees_rows_and_edge(app_look, window, qtbot):
    """The Software and Thermal lists, filled at start-up before the style
    reached them, had 16 px rows against the Scenario tree's 24 px; they
    sat inset in a box, the Scenario tree flush with the area's edge.
    Measured from the area's edge, in the app's own look, as the Orbit
    list's test: the rail is wider for a moment after a scenario opens."""
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "33_microsat_thermal.json")
    window.shell.show_area("scenario")
    tree = window.scenario_editor.page_tree.tree
    qtbot.waitUntil(lambda: tree.visualItemRect(tree.topLevelItem(0)).height() > 0)
    height = tree.visualItemRect(tree.topLevelItem(0)).height()
    left = tree.mapTo(window.shell.stack, tree.rect().topLeft())
    for area in ("software", "thermal", "attitude"):
        window.shell.show_area(area)
        listed = getattr(window, f"{area}_workspace").tree
        qtbot.waitUntil(lambda listed=listed: listed.visualItemRect(listed.topLevelItem(0)).height() == height)
        assert listed.mapTo(window.shell.stack, listed.rect().topLeft()) == left


# -- the kit's pages ----------------------------------------------------------------------------------------------

class _Spacecraft:
    def __init__(self, name, power=None):
        self.name, self.power = name, power


class _Scenario:
    def __init__(self, names, mode="full_attitude"):
        self.spacecraft = [_Spacecraft(name, power=10.0 if name.endswith("1") else None) for name in names]
        self.simulation_mode = mode


def _rows(scenario):
    from spacemissionstudio.gui.workspace_kit import NEEDS_FULL_ATTITUDE, orbit_only, state_row
    from spacemissionstudio.gui.data_table import Row

    rows = []
    for spacecraft in scenario.spacecraft if scenario is not None else []:
        if orbit_only(scenario):
            rows.append(state_row(spacecraft.name, NEEDS_FULL_ATTITUDE, 3, "Switch to Full attitude"))
        elif spacecraft.power is None:
            rows.append(state_row(spacecraft.name, "No power system", 3))
        else:
            rows.append(Row([spacecraft.name, "Modelled", f"{spacecraft.power:.1f}"]))
    return rows


def test_the_overview_page_lists_each_spacecraft_and_opens_the_one_picked(qtbot):
    """A row per spacecraft with its state word, the pick kept across a new
    scenario, the button opening the one picked, off with a reason."""
    from spacemissionstudio.gui.workspace_kit import NO_SPACECRAFT, OverviewPage

    page = OverviewPage("Each spacecraft's power system.", "Edit power system", ("Spacecraft", "State", "Array [m²]"),
                        _rows, numeric=(2,), open_tip=lambda name: f"Open the power system of {name}")
    qtbot.addWidget(page)
    assert not page.open_button.isEnabled() and "no spacecraft" in page.open_button.toolTip()
    assert page.table.row_count() == 0 and NO_SPACECRAFT
    page.set_scenario(_Scenario(["sat-1", "sat-2"]))
    assert [page.table.cell(r, 1) for r in range(2)] == ["Modelled", "No power system"]
    assert page.table.cell(0, 2) == "10.0" and page.picked() == "sat-1"
    assert page.open_button.toolTip() == "Open the power system of sat-1"
    page.pick("sat-2")
    page.set_scenario(_Scenario(["sat-1", "sat-2", "sat-3"]))
    assert page.picked() == "sat-2"  # the one picked stays picked
    with qtbot.waitSignal(page.open_requested) as sent:
        page.open_button.click()
    assert sent.args == ["sat-2"]
    page.set_scenario(_Scenario(["sat-1"], mode="orbit_only"))
    assert page.table.cell(0, 1) == "Needs Full attitude"
    assert page.table.cell_tooltip(0, 1) == "Switch to Full attitude"


def test_the_spacecraft_picker_keeps_the_pick_and_follows_a_rename(qtbot):
    """The picker says which spacecraft is picked, keeps it, follows a
    rename at the same place, and is off with the reason for one."""
    from spacemissionstudio.gui.workspace_kit import SpacecraftPicker

    picker = SpacecraftPicker("The spacecraft this page edits")
    qtbot.addWidget(picker)
    assert not picker.combo.isEnabled()
    with qtbot.waitSignal(picker.picked_changed) as sent:
        picker.set_names(["a", "b"])
    assert sent.args == ["a"] and picker.combo.isEnabled()
    picker.pick("b")
    picker.set_names(["a", "renamed"])  # the one at its place
    assert picker.picked() == "renamed"
    picker.set_names(["renamed"])
    assert picker.picked() == "renamed" and not picker.combo.isEnabled()
    assert "one spacecraft" in picker.combo.toolTip()


def _form(section="Power"):
    """A stand-in spacecraft form: ``tabs`` with the section's tab."""
    from PySide6.QtWidgets import QLabel, QTabWidget, QWidget

    form = QWidget()
    form.tabs = QTabWidget(form)
    form.tabs.addTab(QLabel("orbit"), "Orbit")
    form.section_page = QLabel("the power system")
    form.tabs.addTab(form.section_page, section)
    return form


def test_a_borrowed_section_moves_in_goes_back_and_goes_with_its_form(qtbot):
    """The section's own widget moves into the page and back to its form;
    a form deleted takes its section with it, and the page says so."""
    from spacemissionstudio.gui.workspace_kit import BorrowedSectionPage, SpacecraftPicker

    picker = SpacecraftPicker()
    page = BorrowedSectionPage("Power", picker=picker)
    qtbot.addWidget(page)
    qtbot.addWidget(picker)
    assert not page.own_picker and page.stack.currentWidget() is page.empty_state
    forms = {"sat-1": _form(), "sat-2": _form()}
    for form in forms.values():
        qtbot.addWidget(form)
    page.set_form_provider(lambda name: forms.get(name))
    picker.set_names(["sat-1", "sat-2"])
    bound = []
    page.bound.connect(bound.append)
    assert page.bind()
    section = forms["sat-1"].section_page
    assert page.holder.indexOf(section) == 0 and page.form() is forms["sat-1"] and bound == [forms["sat-1"]]
    assert page.stack.currentWidget() is page.holder
    page.release()
    assert forms["sat-1"].tabs.indexOf(section) == 1  # back in its place in the form
    assert page.bind() and bound == [forms["sat-1"]]  # the same form: no new binding
    assert page.holder.indexOf(section) == 0
    picker.pick("sat-2")
    assert page.bind() and page.form() is forms["sat-2"]
    assert forms["sat-1"].tabs.indexOf(section) == 1  # the first went back
    with qtbot.waitSignal(page.form_gone):
        forms.pop("sat-2").deleteLater()
    assert page.form() is None and page.holder.count() == 0
    assert not page.bind() and page.stack.currentWidget() is page.empty_state  # no form for sat-2 now


def test_a_page_without_a_picker_has_its_own_and_no_section_shows_the_empty_state(qtbot):
    """Without a shared picker the page has its own in its header; a form
    without the section leaves the empty state, which names the section."""
    from spacemissionstudio.gui.workspace_kit import BorrowedSectionPage

    page = BorrowedSectionPage("Communications")
    qtbot.addWidget(page)
    assert page.own_picker and page.header.indexOf(page.picker) == 0
    form = _form("Power")  # no Communications tab
    qtbot.addWidget(form)
    page.set_form_provider(lambda _name: form)
    page.set_names(["sat-1"])
    assert not page.bind() and page.stack.currentWidget() is page.empty_state
    assert "communications" in page.empty_state.text_label.text()


def test_the_plots_view_shows_a_workspaces_groups_while_on_its_page(qtbot):
    """share_plots moves the view to the page shown and back; on a page,
    its catalog lists that page's groups only."""
    from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

    from spacemissionstudio.gui.workspace_kit import GroupPlotsPage, share_plots

    class View(QWidget):
        def __init__(self):
            super().__init__()
            self.groups = "never set"

        def set_plot_groups(self, groups=None):
            self.groups = groups

    with pytest.raises(ValueError):
        GroupPlotsPage(("Attitude", "Not a group"))
    host = QWidget()
    qtbot.addWidget(host)
    layout = QVBoxLayout(host)
    results = QTabWidget()
    results.addTab(QLabel("overview"), "Overview")
    attitude, comms = GroupPlotsPage(("Attitude",)), GroupPlotsPage(("Link", "Data"))
    for widget in (results, attitude, comms):
        layout.addWidget(widget)
    view = View()
    share = share_plots(view, "Plots", (results, 1), [attitude, comms], parent=host)
    assert results.indexOf(view) == 1
    share.move_to(comms.holder)
    assert comms.holds(view) and view.groups == ("Link", "Data")
    share.move_to(attitude.holder)
    assert attitude.holds(view) and not comms.holds(view) and view.groups == ("Attitude",)
    share.move_to(results)
    assert results.indexOf(view) == 1 and view.groups is None


def test_the_plot_catalog_lists_the_groups_asked_for_only(qtbot):
    """set_groups hides the other topics, works with the search, says when
    the run has no plot of the groups, and None lists every plot again."""
    from spacemissionstudio.gui.plot_catalog import PlotCatalog

    catalog = PlotCatalog()
    qtbot.addWidget(catalog)
    catalog.set_entries([("sat.battery_charge", "Battery charge", "Power"),
                         ("sat.attitude_sigma_BN", "Attitude", "Attitude"),
                         ("sat.control_torque", "Control torque", "Attitude")], [])
    assert len(catalog.visible_names()) == 3
    catalog.set_groups(("Attitude",))
    assert catalog.visible_names() == ["sat.attitude_sigma_BN", "sat.control_torque"]
    catalog.search.setText("torque")
    assert catalog.visible_names() == ["sat.control_torque"]
    catalog.search.clear()
    catalog.set_groups(("Link",))
    assert catalog.visible_names() == [] and catalog.empty_state.title_label.text() == "No link plots in this run"
    catalog.set_groups(None)
    assert len(catalog.visible_names()) == 3


def test_the_events_page_makes_its_timeline_when_shown_with_its_kinds_only(qtbot):
    """The page makes its Timeline only once shown; that Timeline lists the
    page's kinds only and hides the other kinds' boxes."""
    from spacemissionstudio.engine import events as event_model
    from spacemissionstudio.gui.workspace_kit import EventsPage

    with pytest.raises(ValueError):
        EventsPage(("not a kind",))
    page = EventsPage((event_model.ECLIPSE, event_model.MODE))
    qtbot.addWidget(page)
    found = [event_model.Event(event_model.ECLIPSE, "sat-1", 0.0, 60.0, "Eclipse"),
             event_model.Event(event_model.ACCESS, "sat-1", 10.0, 70.0, "Pass", other="Kiruna"),
             event_model.Event(event_model.MODE, "sat-1", 30.0, 40.0, "Mode")]
    page.set_extra_events(found, "test")
    assert page.timeline is None  # nothing made until the page shows
    page.show()
    qtbot.waitUntil(lambda: page.timeline is not None)
    timeline = page.timeline
    assert [event.kind for event in timeline.events] == [event_model.ECLIPSE, event_model.MODE]
    assert timeline.kind_boxes[event_model.ACCESS].isHidden()
    assert not timeline.kind_boxes[event_model.ECLIPSE].isHidden()
    page.set_extra_events(found[1:], "test")
    assert [event.kind for event in timeline.events] == [event_model.MODE]


# -- wave 3: a page added later, the borrower, the events that follow the Timeline ----------------------------------

def test_a_plots_page_added_later_takes_the_view_and_its_groups(qtbot):
    """add_plots_page gives the shared Plots view one more place (a workspace
    built after the sharing began): the view moves there with that page's
    groups, and home with every group."""
    from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

    from spacemissionstudio.gui.workspace_kit import GroupPlotsPage, add_plots_page, share_plots

    class View(QWidget):
        groups = "never set"

        def set_plot_groups(self, groups=None):
            self.groups = groups

    host = QWidget()
    qtbot.addWidget(host)
    layout = QVBoxLayout(host)
    results = QTabWidget()
    results.addTab(QLabel("overview"), "Overview")
    layout.addWidget(results)
    view = View()
    share = share_plots(view, "Plots", (results, 1), [], parent=host)
    orbit = GroupPlotsPage(("Orbit", "Propellant"))
    layout.addWidget(orbit)
    add_plots_page(share, orbit)
    add_plots_page(share, orbit)  # twice: one place
    assert orbit.holder.count() == 1 and not orbit.holds(view)
    share.move_to(orbit.holder)
    assert orbit.holds(view) and view.groups == ("Orbit", "Propellant") and results.indexOf(view) < 0
    share.move_to(results)
    assert results.indexOf(view) == 1 and view.groups is None


def test_the_borrower_keeps_its_pages_on_one_spacecraft_and_gives_them_back(qtbot):
    """A SectionBorrower binds the page shown, keeps every page on the
    spacecraft picked on any of them, and gives every section back to its
    form when another area shows."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui.workspace_area import Workspace
    from spacemissionstudio.gui.workspace_kit import BorrowedSectionPage, SectionBorrower

    workspace = Workspace("Test")
    qtbot.addWidget(workspace)
    orbit, power = BorrowedSectionPage("Orbit"), BorrowedSectionPage("Power")
    borrower = SectionBorrower(workspace, "test")
    workspace.add_page("Overview", QLabel("overview"))
    workspace.add_page("Orbit", borrower.add(orbit))
    workspace.add_page("Power", borrower.add(power))
    forms = {name: _form() for name in ("sat-1", "sat-2")}
    for form in forms.values():
        form.tabs.setTabText(0, "Orbit")  # the stand-in's first tab is its Orbit section
        qtbot.addWidget(form)
    asked = []

    def provider(name, section):
        asked.append((name, section))
        return forms.get(name)

    borrower.set_form_provider(provider)
    borrower.set_names(["sat-1", "sat-2"])
    assert orbit.names() == power.names() == ["sat-1", "sat-2"]
    borrower.on_area_changed("test")
    borrower.show(orbit)
    qtbot.waitUntil(lambda: orbit.form() is forms["sat-1"])
    assert ("sat-1", "Orbit") in asked
    assert orbit.holder.count() == 1 and forms["sat-1"].tabs.indexOf(orbit.holder.widget(0)) < 0

    power.pick("sat-2")
    assert orbit.picked() == "sat-2"  # one spacecraft for every page
    qtbot.waitUntil(lambda: orbit.form() is forms["sat-2"])  # the page shown follows the pick
    assert forms["sat-1"].tabs.count() == 2  # the first spacecraft's section went back

    workspace.show_page(power)
    qtbot.waitUntil(lambda: power.form() is forms["sat-2"])
    borrower.on_area_changed("scenario")
    assert forms["sat-2"].tabs.count() == 2  # both sections back in their form
    assert orbit.holder.indexOf(forms["sat-2"].tabs.widget(0)) < 0


def test_the_events_page_follows_the_timelines_run(qtbot):
    """EventsPage.follow: the page shows the followed Timeline's run and
    its added events, read each time it shows, so the window needs no hook
    for it."""
    from spacemissionstudio.engine import events as event_model
    from spacemissionstudio.gui.event_timeline_widget import EventTimelineWidget
    from spacemissionstudio.gui.workspace_kit import EventsPage

    timeline = EventTimelineWidget()
    qtbot.addWidget(timeline)
    page = EventsPage((event_model.ECLIPSE,))
    qtbot.addWidget(page)
    page.follow(timeline)
    found = [event_model.Event(event_model.ECLIPSE, "sat-1", 0.0, 60.0, "Eclipse"),
             event_model.Event(event_model.ACCESS, "sat-1", 10.0, 70.0, "Pass", other="Kiruna")]
    timeline.set_extra_events(found, "plan")
    page.show()
    qtbot.waitUntil(lambda: page.timeline is not None)
    assert [event.kind for event in page.timeline.events] == [event_model.ECLIPSE]
    page.hide()
    timeline.set_result(None)  # a new run: the added events go
    page.show()
    qtbot.waitUntil(lambda: page.timeline.events == [])
