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
"""The Spacecraft model area's Overview, Equipment list, Mass budget and
Design checks (workspaces review 2026-12, slice M-1, decisions MDL-1 to
MDL-6): a row per spacecraft's model, the Budgets area's Equipment and
Mass pages and the Run area's Design Checks page moved in, their commands
and the spacecraft picked across the pages."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


@pytest.fixture
def make_window(qtbot, monkeypatch):
    """A shown main window with a scenario open: ``make_window(template)``
    or ``make_window(path)``. Every question is answered Discard."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))

    def make(source):
        window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
        qtbot.addWidget(window)
        window.show()
        path = source if isinstance(source, Path) else next(_TEMPLATES.glob(f"{source}_*.json"))
        assert window.open_path(path)
        return window

    return make


def _overview(qtbot, window):
    """Show the Spacecraft model area; it opens at its Overview."""
    window.shell.rail.buttons["model"].click()
    workspace = window.model_workspace
    assert workspace.current_page() is workspace.overview_page
    table = workspace.overview_page.table
    qtbot.waitUntil(lambda: table.row_count() > 0)
    return workspace, table


def _written(tmp_path, template: str, change) -> Path:
    """Template ``template`` changed by ``change(data)``, written beside it
    under ``tmp_path`` (a stock model: no mesh files to copy)."""
    source = next(_TEMPLATES.glob(f"{template}_*.json"))
    data = json.loads(source.read_text(encoding="utf-8"))
    change(data)
    path = tmp_path / source.name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# -- the Overview ----------------------------------------------------------------------------------------------------

def test_the_area_opens_at_an_overview_of_each_spacecrafts_model(qtbot, make_window):
    """Overview is the area's first page: a row per spacecraft with its
    model's state, its parts, the mass and centre of mass the model gives,
    its facets, whether the spacecraft's values match it and whether it fits
    its launcher, each status a word (MDL-4)."""
    from spacemissionstudio.model3d import model as model3d

    window = make_window("32")
    workspace, table = _overview(qtbot, window)
    assert workspace.tree.topLevelItem(0).text(0) == "Overview"
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Overview"
    assert [table.header_text(c) for c in range(8)] == [
        "Spacecraft", "State", "Parts", "Model mass [kg]", "Centre of mass [cm]", "Facets", "Spacecraft values",
        "Launcher"]
    sc = window.scenario_editor.to_scenario().spacecraft[0]
    derived = model3d.derive(sc.model, _TEMPLATES)
    assert table.row_count() == 1
    assert table.cell(0, 0) == sc.name and table.cell(0, 1) == "Modelled"
    assert table.cell(0, 2) == str(len(sc.model.parts))
    assert table.cell(0, 3) == f"{derived.mass_properties.mass_kg:.4g}"
    assert table.cell(0, 5) == str(len(derived.facets))
    assert table.cell(0, 6) == "Match" and table.cell(0, 7) == "Fits"


def test_a_spacecraft_without_a_model_or_with_other_values_says_so(qtbot, make_window, tmp_path):
    """A spacecraft without a model reads "No model"; one whose dry mass
    was typed over the model's reads "Differ: dry mass", with a tooltip
    that says what to do; no launcher set reads "No launcher"."""
    def change(data):
        data["spacecraft"][0]["dry_mass_kg"] = 123.0  # [kg] not what the model gives
        del data["spacecraft"][1]["model"]

    window = make_window(_written(tmp_path, "05", change))
    _workspace, table = _overview(qtbot, window)
    assert table.row_count() == 2
    assert table.cell(0, 6) == "Differ: dry mass" and "apply it again" in table.cell_tooltip(0, 6)
    assert table.cell(0, 7) == "No launcher"
    assert table.cell(1, 1) == "No model" and "Open 3D model" in table.cell_tooltip(1, 1)


def test_the_status_words_of_the_values_and_the_launcher():
    """The words of the two status columns, and their marks: a status is a
    word, never a colour alone (design rule 1)."""
    from spacemissionstudio.gui.model_workspace import launcher_text, values_text

    assert values_text([], True) == ("Match", "ok")
    assert values_text(["dry_mass_kg", "inertia_kg_m2"], True) == ("Differ: dry mass, inertia", "bad")
    assert values_text(["facets"], False) == ("Not applied", "")
    fits = SimpleNamespace(protrusions=[], limit_problems=lambda: [])
    outside = SimpleNamespace(protrusions=[object(), object()], limit_problems=lambda: [])
    heavy = SimpleNamespace(protrusions=[], limit_problems=lambda: ["mass 90 kg is over its limit 80 kg"])
    assert launcher_text(None) == ("No launcher", "")
    assert launcher_text(fits) == ("Fits", "ok")
    assert launcher_text(outside) == ("Outside: 2 parts", "bad")
    assert launcher_text(heavy) == ("Over limits: 1", "bad")


def test_the_overview_fills_only_while_it_shows(qtbot, make_window):
    """MDL-5: a change while the area is not shown costs it nothing; the
    Overview fills when it shows."""
    window = make_window("05")
    workspace, table = _overview(qtbot, window)
    names = [config.name for config in window.scenario_editor.spacecraft_list.to_list()]
    assert [table.cell(r, 0) for r in range(table.row_count())] == names
    window.shell.show_area("scenario")
    window.scenario_editor.spacecraft_list.from_list(window.scenario_editor.spacecraft_list.to_list()[:1])
    window._refresh_scenario_explainer()
    assert table.row_count() == 2  # not refilled while hidden
    window.shell.show_area("model")
    qtbot.waitUntil(lambda: table.row_count() == 1)


def test_open_3d_model_shows_the_picked_spacecrafts_model_on_parts(qtbot, make_window):
    """Open 3D model (and a double click) opens the picked spacecraft's
    editor on the Parts page; the spacecraft follows to the other pages
    (MDL-6)."""
    window = make_window("05")
    workspace, table = _overview(qtbot, window)
    names = workspace.overview_page.names()
    workspace.overview_page.pick(names[1])
    assert names[1] in workspace.overview_page.open_button.toolTip()
    workspace.overview_page.open_button.click()
    assert workspace.tree.currentItem() is workspace.parts_item
    qtbot.waitUntil(lambda: workspace.editor() is not None)
    assert workspace.editor().spacecraft_name == names[1]
    assert workspace.equipment_list_page.spacecraft_name() == names[1]
    assert workspace.mass_budget_page.spacecraft_name() == names[1]
    workspace.equipment_list_page.show_spacecraft(names[0])
    assert workspace.mass_budget_page.spacecraft_name() == names[0] and workspace.editor_page.picked() == names[0]


# -- the pages moved in ---------------------------------------------------------------------------------------------

def test_equipment_list_mass_budget_and_design_checks_moved_in(qtbot, make_window):
    """MDL-1 and MDL-2: Equipment list and Mass budget are the Budgets
    area's pages, moved; Design checks is the Run area's page, moved. The
    Budgets and Run areas no longer have them, the palette and the
    breadcrumbs name them in the Spacecraft model area, and Analyses ›
    Design Checks leads there."""
    window = make_window("38")
    workspace = window.model_workspace
    titles = [workspace.tree.topLevelItem(i).text(0) for i in range(workspace.tree.topLevelItemCount())]
    assert titles[-5:] == ["Mass and drag", "Equipment list", "Mass budget", "Design checks", "Results"]
    budgets = [window.budgets_views.tabText(i) for i in range(window.budgets_views.count())]
    assert "Equipment" not in budgets and "Mass" not in budgets
    assert "Design Checks" not in [window.run_views.tabText(i) for i in range(window.run_views.count())]
    labels = {entry.label: entry for entry in window.palette_entries()}
    labels["Go to > Spacecraft model > Mass budget"].run()
    assert window.shell.current_area() == "model" and window.current_view() is workspace.mass_budget_page
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Mass budget"
    page = workspace.mass_page
    qtbot.waitUntil(lambda: page.table.row_count() > 0)
    assert page.title_label.text().startswith("Mass budget of eo-sat")
    labels["Go to > Spacecraft model > Equipment list"].run()
    assert workspace.equipment_page.items_table.cell(0, 0)
    assert window.commands["analyses.design_checks"].area == "model"
    window.commands.action("analyses.design_checks").trigger()
    assert window.shell.current_area() == "model"
    assert window.current_view() is window.design_checks_widget
    assert window.top_bar.breadcrumb_label.text() == "Spacecraft model › Design checks"


def test_the_equipment_commands_and_copy_act_in_the_model_area(qtbot, make_window, monkeypatch):
    """MDL-3: Add equipment item keeps its id and keys and acts on Spacecraft
    model › Equipment list; Copy as CSV copies the Mass budget page while it
    is shown there; a budgets finding opens the equipment list."""
    from PySide6.QtGui import QGuiApplication

    from spacemissionstudio.gui import model_workspace

    toasts = []
    monkeypatch.setattr(model_workspace, "show_toast", lambda _w, message, kind="success", **_k: toasts.append(
        message))
    window = make_window("38")
    workspace = window.model_workspace
    assert window.commands["budgets.add_item"].area == "model" and window.commands["budgets.add_item"].keys == \
        "Ctrl+Shift+N"
    window.shell.show_area("scenario")
    window.commands.action("budgets.remove_item").trigger()  # from another area: shows the page only
    assert window.current_view() is workspace.equipment_list_page
    window.commands.action("budgets.add_item").trigger()
    name = workspace.equipment_list_page.spacecraft_name()
    items = next(sc for sc in window.scenario_editor.draft_scenario().spacecraft if sc.name == name).budgets.equipment
    assert items[-1].name == "item 1"
    workspace.show_mass_budget()
    qtbot.waitUntil(lambda: workspace.mass_page.table.row_count() > 0)
    QGuiApplication.clipboard().clear()
    window.commands.action("budgets.copy_csv").trigger()
    assert "Scenario SHA-256" in QGuiApplication.clipboard().text()
    assert "Copied the mass budget as CSV." in toasts and window.shell.current_area() == "model"
    window.shell.show_area("home")
    window.show_budgets(name)
    assert window.shell.current_area() == "model" and window.current_view() is workspace.equipment_list_page
