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
"""Tests for gui.main_window.MainWindow -- the full File/Run workflow,
with QFileDialog/QMessageBox monkeypatched so nothing blocks on a real
modal dialog. The "Run" test below genuinely exercises the no-Basilisk
error path in this development sandbox (see test_run_worker.py).
"""

from pathlib import Path

import pytest
from PySide6.QtCore import Signal

pytestmark = pytest.mark.requires_gui


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Every test in this file gets an isolated autosave recovery
    location, same as tests/test_autosave.py's own fixture -- this
    file's own ``window`` fixture constructs a real ``MainWindow``,
    whose autosave timer/startup check (gui.autosave, design
    -philosophy roadmap item M4) must never read or write a real
    user's actual home directory from an automated test run.
    """
    from spacemissionstudio.gui import autosave

    recovery_dir = tmp_path / "autosave"
    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", recovery_dir)
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", recovery_dir / "recovery.json")


@pytest.fixture
def unopened_window(qtbot, monkeypatch):
    """A main window as it starts: on Home, with no scenario open."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    # Safety net: qtbot.addWidget()'s teardown calls .close() on the
    # window, which -- for a test that leaves it dirty on purpose (e.g.
    # test_editing_marks_dirty) -- triggers the REAL, unmocked
    # unsaved-changes QMessageBox.question() prompt. In offscreen mode
    # nothing ever answers it, so teardown hangs forever. Default to
    # "Discard" here; any test that specifically exercises the close
    # -confirmation prompt overrides this with its own monkeypatch.setattr
    # call, which simply takes over for the rest of that test.
    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))

    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


@pytest.fixture
def window(unopened_window):
    """A main window with a new scenario open."""
    unopened_window.on_new()  # the window starts with nothing open (the landing page): New opens a scenario
    return unopened_window


def _add_valid_spacecraft(window):
    from spacemissionstudio.schema.scenario import OrbitIC, SpacecraftConfig

    window.scenario_editor.spacecraft_list.from_list([
        SpacecraftConfig(name="sat-1", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0]))
    ])
    window.scenario_editor.changed.emit()


def test_initial_title_is_untitled(window):
    """A new scenario's title says it is untitled (the window's own title
    at start, "no scenario open", is test_landing_page.py's)."""
    assert window.windowTitle() == "SpaceMissionStudio – untitled"


def _explained(window, qtbot) -> None:
    """Wait for the explanation an edit asked for (250 ms later, from a worker; M4b)."""
    qtbot.waitUntil(lambda: not window.scenario_explainer_widget.pending, timeout=10000)


def test_explain_tab_exists_and_shows_the_default_scenario_on_startup(window):
    """The Explain tab exists and, on start-up, shows its placeholder for the
    default scenario (which has no spacecraft and so does not validate) instead
    of its blank constructor state."""
    assert window.scenario_editor.page_tree.item_of(window.scenario_explainer_widget) is window.overview_item
    assert window.overview_item.text(0) == "Overview"
    # reset_to_default()'s own scenario has zero spacecraft (invalid --
    # Scenario.validate() requires >= 1), so the placeholder is the
    # correct initial state here, not a crash -- this is the real
    # regression this test guards: reset_to_default() runs BEFORE
    # __init__ wires the changed signal, so without the explicit initial
    # call this fix adds, the widget would be left showing its
    # constructor-time blank state instead of ever calling set_scenario()
    # at all.
    assert not window.scenario_explainer_widget._placeholder_label.isHidden()


def test_explain_tab_refreshes_on_edit(window, qtbot):
    """Adding a valid spacecraft makes the Explain tab show a headline and at
    least one stat tile."""
    _add_valid_spacecraft(window)
    _explained(window, qtbot)
    assert window.scenario_explainer_widget._headline_label.isHidden() is False
    from spacemissionstudio.gui.widgets import layout_item_widgets

    tile_labels = {tile for tile in layout_item_widgets(window.scenario_explainer_widget._tiles_row)
                   if tile is not None}
    assert tile_labels  # at least one stat tile rendered for the new spacecraft


def test_explain_tab_shows_placeholder_while_scenario_is_invalid(window):
    """While the scenario does not validate (an empty name), the Explain tab
    shows its placeholder."""
    window.scenario_editor.name_edit.setText("")  # name must not be empty -- an invalid scenario
    window.scenario_editor.changed.emit()
    assert not window.scenario_explainer_widget._placeholder_label.isHidden()


def test_explain_tab_refreshes_on_new(window, qtbot):
    """File > New replaces the explained scenario with the placeholder, not the
    previous headline."""
    _add_valid_spacecraft(window)
    _explained(window, qtbot)
    assert not window.scenario_explainer_widget._headline_label.isHidden()
    window.on_new()
    # on_new() resets to reset_to_default()'s own zero-spacecraft scenario,
    # which does NOT validate (Scenario.validate() requires >= 1
    # spacecraft) -- the placeholder, not the stale "sat-1" headline from
    # before on_new(), is the correct post-reset state.
    assert not window.scenario_explainer_widget._placeholder_label.isHidden()


def test_toolbar_actions_are_all_visible(window, qtbot):
    """Regression test for a real user report, with a screenshot: on
    their platform, one toolbar button simply wasn't
    visible in a single, wide, un-movable QToolBar -- confirmed present
    in the Run menu (so the QAction itself was fine), meaning it was a
    toolbar-width/overflow rendering issue this sandbox's own offscreen
    Fusion-style rendering never reproduced. _build_toolbar() now uses
    two shorter, fixed rows instead of one wide one specifically so no
    single action's visibility depends on window width/platform toolbar
    -overflow behavior. The toolbars are gone (UI overhaul M2a): assert
    every command they held is a visible button where it now lives -- the
    top bar (Save, Run and its mode), the Run area's header (the run
    controls, the reference data check) and Home (New and Open,
    as the page's own New blank scenario and Browse for a file...) --
    not just present as a QAction object somewhere.
    """
    window.show()
    qtbot.waitExposed(window)

    top = window.top_bar
    for widget in (top.save_button, top.run_button, window.run_mode_button):
        assert widget.isVisibleTo(window), f"{widget.text()!r} is not visible in the top bar"
    window.shell.show_area("run")
    header = window.shell.page("run").buttons
    for action in (window.run_action, window.abort_action, window.check_kernels_action):
        assert action in header, f"{action.text()!r} is missing from the Run area"
        assert header[action].isVisibleTo(window), f"{action.text()!r}'s button is not visible"
    # One mode selector, beside the top bar's Run (audit 2026-12 UX-12): none in the Run area's header.
    assert not window.shell.page("run").header.findChildren(type(window.run_mode_button), "runModeButton")
    # M5b: Live plot is on Run > Run
    window.show_view(window.run_page)
    assert window.run_page.live_plot_check.isVisibleTo(window)
    window.shell.show_area("home")
    home = window.load_scenario_widget
    assert home.start_from_scratch.button.isVisibleTo(window) and home.browse_button.isVisibleTo(window)
    # The run modes (Monte Carlo among them) are in the mode buttons' menu, beside Run (U-18).
    assert window.run_mode_button.menu().actions() == window.run_mode_group.actions()
    assert window.monte_carlo_action in window.run_mode_group.actions()


def test_nothing_in_the_window_names_vizard(window):
    """Vizard was removed (2026-11-10): no command, action, object name,
    text, tooltip or setting page of the window names it."""
    from PySide6.QtCore import QObject
    from PySide6.QtGui import QAction

    found = []
    for command in window.commands:
        for value in (command.id, command.label, command.tip, " ".join(command.keywords)):
            if "vizard" in value.lower():
                found.append(f"command {command.id}: {value!r}")
    for obj in [window, *window.findChildren(QObject)]:
        values = [obj.objectName()]
        for getter in ("text", "toolTip", "statusTip", "whatsThis", "windowTitle", "title", "placeholderText"):
            method = getattr(obj, getter, None)
            if callable(method):
                try:
                    value = method()
                except TypeError:  # a getter that needs arguments
                    continue
                if isinstance(value, str):
                    values.append(value)
        if isinstance(obj, QAction):
            values.append(str(obj.data()))
        found.extend(f"{type(obj).__name__}: {value!r}" for value in values if "vizard" in value.lower())
    assert found == []


def test_editing_marks_dirty(window):
    """An edit marks the scenario unsaved and adds an asterisk to the title."""
    assert not window._dirty
    _add_valid_spacecraft(window)
    assert window._dirty
    assert window.windowTitle().endswith("*")


def test_save_as_then_open_round_trip(window, tmp_path, monkeypatch):
    """Save As writes the file and clears the unsaved mark; New empties the
    editor; Open brings the saved spacecraft back."""
    from PySide6.QtWidgets import QFileDialog

    _add_valid_spacecraft(window)
    save_path = tmp_path / "test_scenario.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(save_path), "")))
    window.on_save_as()

    assert save_path.exists()
    assert not window._dirty
    assert window._current_path == save_path

    window.on_new()
    assert window._current_path is None
    assert window.scenario_editor.spacecraft_list.to_list() == []

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(save_path), "")))
    window.on_open()
    assert window._current_path == save_path
    assert window.scenario_editor.spacecraft_list.to_list()[0].name == "sat-1"


def test_save_after_opening_a_template_asks_where_and_keeps_the_template(window, tmp_path, monkeypatch):
    """Audit of 2026-10-27 (G1): Save after opening a built-in template
    wrote over the template file. It now goes to Save As, which starts in
    the home folder under the template's name; the template is unchanged
    and the saved file becomes the scenario's."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    template = TEMPLATES_DIR / "22_starter_first_leo_satellite.json"
    shipped = template.read_bytes()
    assert window.open_path(template)
    window.scenario_editor.name_edit.setText("my first satellite")
    asked = []
    save_path = tmp_path / "mine.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (asked.append(a[2]), (str(save_path), ""))[1]))
    window.on_save()

    assert asked == [str(Path.home() / template.name)]
    assert template.read_bytes() == shipped
    assert save_path.exists() and window._current_path == save_path and not window._dirty


def test_save_as_refuses_the_templates_folder(window, monkeypatch, reported):
    """Save As into the built-in templates folder is refused with a
    warning; the template is unchanged and the scenario stays unsaved."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    template = TEMPLATES_DIR / "22_starter_first_leo_satellite.json"
    shipped = template.read_bytes()
    assert window.open_path(template)
    window.scenario_editor.name_edit.setText("my first satellite")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(template), "")))
    window.on_save_as()

    assert template.read_bytes() == shipped
    assert reported and reported[-1][1] == "warning" and "built-in templates folder" in reported[-1][0]
    assert window._dirty


def test_save_with_invalid_scenario_shows_error_and_does_not_write(window, tmp_path, monkeypatch, reported):
    """No message box (U-39): a warning toast says why, and Problems opens
    at the field, as a refused run does."""
    from PySide6.QtWidgets import QFileDialog

    save_path = tmp_path / "invalid.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(save_path), "")))

    window.on_save_as()  # no spacecraft yet -- invalid

    assert not save_path.exists()
    assert len(reported) == 1 and reported[0][1] == "warning" and reported[0][0].startswith("Cannot save:")
    assert window.problems_dock.isVisibleTo(window)


def test_a_save_that_cannot_be_written_is_reported(window, tmp_path, monkeypatch, reported):
    """Audit M9: an OSError from saving (here a folder path under a file)
    was only logged; the user now sees "Could not save" and the scenario
    stays unsaved."""
    from PySide6.QtWidgets import QFileDialog

    _add_valid_spacecraft(window)
    blocker = tmp_path / "a_file"
    blocker.write_text("not a folder")
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(blocker / "scenario.json"), "")))
    window.on_save_as()

    assert len(reported) == 1 and reported[0][1] == "error"
    assert reported[0][0].startswith("Could not save the scenario to") and "(more in the Log)" in reported[0][0]
    assert window._current_path is None and window._dirty


def test_open_missing_file_shows_error(window, tmp_path, monkeypatch, reported):
    """Opening a file that does not exist reports one error naming the path and
    keeps no current file."""
    from PySide6.QtWidgets import QFileDialog

    missing = tmp_path / "does_not_exist.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(missing), "")))

    window.on_open()
    assert len(reported) == 1 and reported[0][1] == "error" and str(missing) in reported[0][0]
    assert window._current_path is None


def test_window_starts_on_load_scenario_tab(unopened_window):
    """The window starts on the Load scenario page."""
    window = unopened_window
    assert window.current_view() is window.load_scenario_widget


def test_choosing_a_template_opens_it_and_switches_to_editor_tab(window):
    """Choosing a template opens it as the current file and switches to the
    Scenario Editor."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    template_path = sorted(TEMPLATES_DIR.glob("*.json"))[0]

    window.load_scenario_widget.path_chosen.emit(template_path)

    assert window._current_path == template_path
    assert window.current_view() is window.scenario_editor
    assert len(window.scenario_editor.spacecraft_list.to_list()) >= 1


def test_choosing_a_template_with_unsaved_changes_prompts_first(window, monkeypatch):
    """Choosing a template with unsaved changes asks first; cancelling keeps
    the unsaved scenario and the Load page."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    _add_valid_spacecraft(window)
    question_calls = []
    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: question_calls.append(1) or QMessageBox.StandardButton.Cancel))

    template_path = sorted(TEMPLATES_DIR.glob("*.json"))[0]
    window.shell.show_area("home")  # templates are chosen on Home
    window.load_scenario_widget.path_chosen.emit(template_path)

    assert len(question_calls) == 1
    # Cancelled -- the original (dirty) scenario must still be showing,
    # not the template that was about to replace it.
    assert window._current_path is None
    assert window.current_view() is window.load_scenario_widget


def test_choosing_a_customized_scenario_opens_it_with_no_current_path(window):
    """gui.template_wizard.TemplateCustomizeWizard emits an in-memory
    Scenario, not a file path -- _on_load_scenario_customized must leave
    _current_path at None (so on_save() routes through on_save_as()
    rather than silently writing over the original template file this
    scenario was built from).
    """
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema import load_scenario

    template_path = TEMPLATES_DIR / "03_geo_station_keeping.json"
    scenario = load_scenario(template_path)
    scenario.spacecraft[0].geo_station_keeping.longitude_deadband_deg = 0.1

    window.load_scenario_widget.scenario_customized.emit(scenario)

    assert window._current_path is None
    assert window.current_view() is window.scenario_editor
    loaded = window.scenario_editor.to_scenario()
    assert loaded.spacecraft[0].geo_station_keeping.longitude_deadband_deg == 0.1
    # The original template file itself must be untouched.
    assert load_scenario(template_path).spacecraft[0].geo_station_keeping.longitude_deadband_deg != 0.1


def test_choosing_a_customized_scenario_with_unsaved_changes_prompts_first(window, monkeypatch):
    """Opening a customized template with unsaved changes asks first;
    cancelling stays on the Load page."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema import load_scenario

    _add_valid_spacecraft(window)
    question_calls = []
    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: question_calls.append(1) or QMessageBox.StandardButton.Cancel))

    scenario = load_scenario(TEMPLATES_DIR / "03_geo_station_keeping.json")
    window.shell.show_area("home")  # templates are customized on Home
    window.load_scenario_widget.scenario_customized.emit(scenario)

    assert len(question_calls) == 1
    assert window.current_view() is window.load_scenario_widget


def test_customized_scenario_that_fails_validation_shows_error_not_crash(window, monkeypatch, reported):
    """A customized template that fails validation reports an error and stays
    on the Load page."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(TEMPLATES_DIR / "03_geo_station_keeping.json")
    scenario.spacecraft[0].geo_station_keeping.longitude_deadband_deg = -1.0  # invalid: must be > 0

    window.shell.show_area("home")  # templates are customized on Home
    window.load_scenario_widget.scenario_customized.emit(scenario)

    assert len(reported) == 1 and reported[0][0].startswith("Could not open the customized scenario")
    assert window.current_view() is window.load_scenario_widget


def test_on_new_switches_to_editor_tab(window):
    """File > New switches to the Scenario Editor."""
    window.show_view(window.load_scenario_widget)
    window.on_new()
    assert window.current_view() is window.scenario_editor


def test_open_path_returns_true_on_success_false_on_failure(window, tmp_path, monkeypatch):
    """open_path returns True for a template and False for a missing file."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    template_path = sorted(TEMPLATES_DIR.glob("*.json"))[0]
    assert window.open_path(template_path) is True

    missing = tmp_path / "does_not_exist.json"
    assert window.open_path(missing) is False


@pytest.mark.usefixtures("basilisk_unavailable")
def test_run_without_basilisk_shows_error_and_reenables_action(window, qtbot):
    """Without Basilisk, Run reports one problem saying Basilisk is not
    installed (in the Log, a toast and the status bar: U-39) and enables
    Run again."""
    _add_valid_spacecraft(window)

    window.on_run()
    assert not window.run_action.isEnabled()
    qtbot.waitUntil(lambda: window.run_action.isEnabled(), timeout=5000)

    assert len(window.run_problems) == 1
    assert "Basilisk is not installed" in window.run_problems[0]


def test_run_with_invalid_scenario_shows_error_without_starting_worker(window):
    """An invalid scenario never starts a worker: the problem is said once
    (Log, toast, status bar; no message box, U-23) and Problems opens."""
    window.on_run()  # no spacecraft -- invalid, should never construct a RunWorker

    assert len(window.run_problems) == 1 and window.run_problems[0].startswith("Cannot run: ")
    assert window.statusBar().currentMessage().startswith("Cannot run: ")
    assert window.problems_dock.isVisibleTo(window)
    assert window._run_worker is None


def test_close_with_unsaved_changes_prompts_and_cancel_blocks_close(window, monkeypatch):
    """Closing with unsaved changes asks; Cancel keeps the window open."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QMessageBox

    _add_valid_spacecraft(window)
    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Cancel))

    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()


def test_close_with_unsaved_changes_discard_allows_close(window, monkeypatch):
    """Closing with unsaved changes asks; Discard closes the window."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QMessageBox

    _add_valid_spacecraft(window)
    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))

    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted()


def test_save_in_the_unsaved_changes_question_saves_then_goes_ahead(window, monkeypatch, tmp_path):
    """Audit G6: the question offered only Discard and Cancel. Save writes
    the scenario (Save As for one with no file) and then goes ahead; a
    Save As cancelled keeps the window open and the changes unsaved."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    asked = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda parent, title, text, buttons, default: asked.append((buttons, default))
        or QMessageBox.StandardButton.Save))
    _add_valid_spacecraft(window)
    assert window._dirty and window._current_path is None
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", "")))
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted() and window._dirty  # Save As cancelled: nothing lost, nothing closed
    buttons, default = asked[0]
    for button in (QMessageBox.StandardButton.Save, QMessageBox.StandardButton.Discard,
                   QMessageBox.StandardButton.Cancel):
        assert buttons & button
    assert default == QMessageBox.StandardButton.Save

    target = tmp_path / "saved.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), "")))
    assert window._confirm_discard_unsaved() is True
    assert target.is_file() and not window._dirty and window._current_path == target

def test_run_passes_the_scenario_folder_to_worker(window, monkeypatch, tmp_path):
    """Run hands the scenario file's folder to the run worker: a 3D
    model's relative mesh paths are read from there."""
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    window._current_path = tmp_path / "mission.json"
    captured = {}
    original_init = RunWorker.__init__

    def spy_init(self, scenario, model_base_dir=None, live=False, parent=None, allow_scripts=False):
        captured["model_base_dir"] = model_base_dir
        original_init(self, scenario, model_base_dir=model_base_dir, live=live, parent=parent,
                      allow_scripts=allow_scripts)

    monkeypatch.setattr(RunWorker, "__init__", spy_init)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run()
    assert captured["model_base_dir"] == str(tmp_path)


def test_run_starts_busy_indicator_and_disables_other_run_actions(window, monkeypatch):
    """Run starts the busy indicator, disables Run, Live plot and Monte Carlo,
    and says it is running."""
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run()
    assert window._busy_timer.isActive()
    assert not window.run_action.isEnabled()
    assert not window.live_plot_action.isEnabled()  # can't toggle it mid-run either
    assert not window.monte_carlo_action.isEnabled()  # can't start a second run while one is in flight
    assert "Running" in window.statusBar().currentMessage()


def test_live_plot_action_is_checked_by_default(window):
    """Live plot is on by default."""
    assert window.live_plot_action.isChecked()


def test_run_passes_live_flag_from_action_to_worker(window, monkeypatch):
    """Run passes the Live plot toggle to the run worker, on and off."""
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    captured = {}
    original_init = RunWorker.__init__

    def spy_init(self, scenario, model_base_dir=None, live=False, parent=None, allow_scripts=False):
        captured["live"] = live
        captured["allow_scripts"] = allow_scripts
        original_init(self, scenario, model_base_dir=model_base_dir, live=live, parent=parent,
                      allow_scripts=allow_scripts)

    monkeypatch.setattr(RunWorker, "__init__", spy_init)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)
    monkeypatch.setattr(type(window), "_confirm_script_blocks", lambda self, blocks: True)

    window.live_plot_action.setChecked(True)
    window.on_run()
    assert captured["live"] is True

    window.live_plot_action.setChecked(False)
    window.on_run()
    assert captured["live"] is False


def test_run_with_live_plot_clears_previous_result_and_shows_results_tab(window, monkeypatch):
    """A live run clears the previous run's plots and switches to the Results
    page."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)

    stale = ResultSet(scenario_name="stale")
    stale.add(TimeSeries("sat-1.position_N", [0.0], ("x", "y", "z"), [[0.0, 0.0, 0.0]], units="m"))
    window.results_widget.set_result(stale)
    window.show_view(window.lifetime_widget)  # some page other than the run views

    window.live_plot_action.setChecked(True)
    window.on_run()

    assert window.results_widget.plot_names() == []
    assert window.current_view() is window.results_widget


def test_run_finished_preserves_users_series_selection(window, start_run):
    """Regression test for an audit finding: _on_run_finished() used to
    call ResultsWidget.set_result(), which unconditionally rebuilds
    the plot catalog and resets the shown plot to the first series -- so the
    instant a live-watched run actually finished, whatever series the
    user had picked to watch snapped back to the first one. It must use
    set_live_result() instead, which only rebuilds when the series set
    itself changes.
    """
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    def _result():
        rs = ResultSet(scenario_name="test")
        rs.add(TimeSeries("sat-1.position_N", [0.0], ("x", "y", "z"), [[0.0, 0.0, 0.0]], units="m"))
        rs.add(TimeSeries("sat-1.velocity_N", [0.0], ("x", "y", "z"), [[0.0, 0.0, 0.0]], units="m/s"))
        return rs

    _add_valid_spacecraft(window)
    worker = start_run(window)
    worker.progress.emit(_result(), 0.5)
    window.results_widget.show_series("sat-1.velocity_N")

    worker.finished_ok.emit(_result(), None)

    assert window.results_widget.current_series_name() == "sat-1.velocity_N"


def test_close_while_run_in_progress_is_blocked(window, qtbot, monkeypatch):
    """Closing during a run is refused, with one problem saying the run is
    still going."""
    import threading

    from PySide6.QtGui import QCloseEvent

    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    release = threading.Event()
    monkeypatch.setattr(RunWorker, "run", lambda self: release.wait(5))

    window.on_run()
    qtbot.waitUntil(lambda: window._run_worker.isRunning(), timeout=5000)

    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()
    assert len(window.run_problems) == 1 and "still running" in window.run_problems[0]

    release.set()
    qtbot.waitUntil(lambda: not window._run_worker.isRunning(), timeout=5000)


def test_run_progress_updates_results_widget_and_busy_bar(window, start_run):
    """A progress update plots the partial result and sets the progress bar to
    its fraction."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    _add_valid_spacecraft(window)
    worker = start_run(window)  # live plot is on: the busy bar shows a fraction
    partial = ResultSet(scenario_name="test")
    partial.add(TimeSeries("sat-1.position_N", [0.0, 1.0], ("x", "y", "z"),
                            [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]], units="m"))

    worker.progress.emit(partial, 0.5)

    assert len(window.results_widget.plot_names()) == 1
    assert window._busy_progress.value() == 50


def test_run_progress_exception_is_caught_not_propagated(window, monkeypatch, start_run):
    """Real user feedback: running another simulation after a previous
    one "seems to break a lot of things in the GUI" -- the app should
    never crash or get stuck just because something unusual happened.
    If a live-progress update ever raises (for whatever reason, on
    whichever chunk), _on_run_progress must swallow it (logged, surfaced
    once in the Log and a toast) rather than let it propagate out through
    Qt's own signal dispatch -- the simulation itself, on its own
    thread, is completely unaffected either way.
    """
    from spacemissionstudio.engine.results import ResultSet

    _add_valid_spacecraft(window)
    worker = start_run(window)
    monkeypatch.setattr(
        window.results_widget, "set_live_result",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")),
    )

    worker.progress.emit(ResultSet(scenario_name="test"), 0.5)  # must not raise

    assert len(window.run_problems) == 1 and "boom" in window.run_problems[0]


def test_run_progress_exception_dialog_shown_only_once_per_run(window, monkeypatch, start_run):
    """A live-plot error is reported once per run, not once per update, and
    again in the next run."""
    from spacemissionstudio.engine.results import ResultSet

    _add_valid_spacecraft(window)
    worker = start_run(window)
    monkeypatch.setattr(
        window.results_widget, "set_live_result",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")),
    )

    for _ in range(5):
        worker.progress.emit(ResultSet(scenario_name="test"), 0.5)

    assert len(window.run_problems) == 1  # not a message-per-chunk storm

    # A fresh on_run() (a new run starting) resets the suppression --
    # confirmed via the same flag on_run() itself resets, not by driving
    # a full real run here.
    window._progress_error_shown = False
    worker.progress.emit(ResultSet(scenario_name="test"), 0.5)
    assert len(window.run_problems) == 2


def test_run_finished_exception_still_stops_busy_indicator(window, monkeypatch, start_run):
    """Same robustness principle as _on_run_progress's own tests, for the
    terminal handler: if displaying a successfully-finished run's results
    ever raises, the busy/Run-disabled state must still clear -- the
    historically worst form of "breaks a lot of things" is the user
    being unable to start another run at all without restarting the app.
    """
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui import main_window as main_window_module

    _add_valid_spacecraft(window)  # Run is enabled again only for a scenario that can run (UI-55)
    worker = start_run(window)
    monkeypatch.setattr(
        window.results_widget, "set_live_result",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    monkeypatch.setattr(main_window_module.QMessageBox, "warning", lambda *a, **k: None)

    worker.finished_ok.emit(ResultSet(scenario_name="test", series={}), None)  # must not raise

    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()


def test_run_cancelled_exception_still_stops_busy_indicator(window, monkeypatch, start_run):
    """An error while showing a cancelled run's result still stops the busy
    indicator, enables Run and disables Abort."""
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui import main_window as main_window_module

    _add_valid_spacecraft(window)  # Run is enabled again only for a scenario that can run (UI-55)
    worker = start_run(window)
    monkeypatch.setattr(
        window.results_widget, "set_live_result",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    monkeypatch.setattr(main_window_module.QMessageBox, "warning", lambda *a, **k: None)

    worker.cancelled.emit(ResultSet(scenario_name="test", series={}), None)  # must not raise

    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()
    assert not window.abort_action.isEnabled()


def test_on_run_clears_previous_results_even_when_not_live(window, monkeypatch):
    """Real gap found while investigating the "breaks a lot of things"
    report: results_widget/mission_dashboard_widget were only cleared at
    the start of a new run when Live Plot was on -- a non-live run (or
    one with a mission_sequence) left the PREVIOUS run's plot on screen
    for the entire new run, indistinguishable from this run already
    having (stale, wrong) results before it actually does.
    """
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    stale = ResultSet(scenario_name="stale")
    stale.add(TimeSeries("sat-1.position_N", [0.0, 1.0], ("x", "y", "z"),
                          [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]], units="m"))
    window.results_widget.set_result(stale)
    assert len(window.results_widget.plot_names()) == 1

    window.live_plot_action.setChecked(False)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run()

    assert window.results_widget.plot_names() == []


def test_on_run_captures_epoch_and_passes_it_to_results_widget(window, monkeypatch):
    """Run remembers the scenario's epoch at the time it starts."""
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    window.scenario_editor.epoch_edit.setText("2031-05-01T00:00:00")
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run()

    assert window._last_run_epoch_utc == "2031-05-01T00:00:00"


def test_run_finished_passes_captured_epoch_to_results_widget(window, start_run):
    """A finished run gives the Results page the epoch captured when it
    started."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    _add_valid_spacecraft(window)
    window.scenario_editor.epoch_edit.setText("2032-01-01T00:00:00")
    worker = start_run(window)
    result = ResultSet(scenario_name="test")
    result.add(TimeSeries("sat-1.position_N", [0.0, 1.0], ("x", "y", "z"),
                           [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]], units="m"))

    worker.finished_ok.emit(result, None)

    assert window.results_widget._epoch_utc == "2032-01-01T00:00:00"


def test_run_finished_stops_busy_indicator_and_reenables_actions(window, start_run):
    """A finished run stops the busy indicator and enables Run and Monte
    Carlo."""
    from spacemissionstudio.engine.results import ResultSet

    _add_valid_spacecraft(window)  # Run is enabled again only for a scenario that can run (UI-55)
    worker = start_run(window)
    worker.finished_ok.emit(ResultSet(scenario_name="test", series={}), None)
    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()
    assert window.monte_carlo_action.isEnabled()


def test_run_failed_stops_busy_indicator_and_reenables_actions(window, monkeypatch, start_run):
    """A failed run stops the busy indicator and enables Run and Monte
    Carlo."""
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: None))
    _add_valid_spacecraft(window)  # Run is enabled again only for a scenario that can run (UI-55)
    worker = start_run(window)
    worker.failed.emit("boom")
    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()
    assert window.monte_carlo_action.isEnabled()


def test_run_failed_dialog_mentions_the_log_file_when_configured(window, monkeypatch, start_run):
    """Direct user feedback: a bare error message with nothing else to go
    on (e.g. a raw C++ exception's str()) left no way to actually
    diagnose an unexpected failure -- see logging_setup's own module
    docstring. Once logging is configured (real entry points always do
    this; a bare MainWindow() in a test does not, by default -- see the
    test right after this one for that case), the error must say where
    the full traceback landed. It goes to the Log, which opens at its
    errors (U-23), rather than a message box.
    """
    from pathlib import Path


    fake_log_path = Path("/tmp/fake/spacemissionstudio_20300101T000000Z.log")
    from spacemissionstudio.gui import main_window_support  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_support, "get_log_file_path", lambda: fake_log_path)

    _add_valid_spacecraft(window)
    start_run(window).failed.emit("boom")

    assert len(window.run_problems) == 1
    shown_message = window.run_problems[0]
    assert "boom" in shown_message
    assert str(fake_log_path) in shown_message
    assert window.current_view() is window.log_widget


def test_run_failed_dialog_omits_the_log_hint_when_logging_was_never_configured(window, monkeypatch, start_run):
    """Without a log file there is no path to name: the message is just the error."""
    from spacemissionstudio.gui import main_window_support  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_support, "get_log_file_path", lambda: None)

    _add_valid_spacecraft(window)
    start_run(window).failed.emit("boom")

    assert window.run_problems == ["Run failed: boom"]


def test_monte_carlo_failed_dialog_mentions_the_log_file_when_configured(window, monkeypatch, start_batch):
    """A failed Monte Carlo batch names the log file, like a failed run."""
    from pathlib import Path


    fake_log_path = Path("/tmp/fake/spacemissionstudio_20300101T000000Z.log")
    from spacemissionstudio.gui import main_window_support  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_support, "get_log_file_path", lambda: fake_log_path)

    _enable_monte_carlo(window)
    start_batch(window).failed.emit("boom")

    assert str(fake_log_path) in window.run_problems[0]


def test_run_monte_carlo_rejects_disabled_monte_carlo(window):
    """Monte Carlo turned off: said once, and the Monte Carlo page opens
    where it is turned on."""
    _add_valid_spacecraft(window)  # monte_carlo defaults to disabled

    window.on_run_monte_carlo()
    assert len(window.run_problems) == 1
    assert "enable monte carlo" in window.run_problems[0].lower()
    assert window._mc_worker is None


def test_run_monte_carlo_starts_worker_with_chosen_archive_dir(window, monkeypatch, tmp_path):
    """Monte Carlo starts its worker with the chosen archive folder and run
    count, disables both run actions and starts the busy indicator."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker
    from spacemissionstudio.schema.scenario import DispersionConfig, MonteCarloConfig

    _add_valid_spacecraft(window)
    window.scenario_editor.monte_carlo_group.set_spacecraft_names(["sat-1"])
    window.scenario_editor.monte_carlo_group.from_dataclass(MonteCarloConfig(
        enabled=True, num_runs=3,
        dispersions=[DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform", bounds=[90, 110])],
    ))

    archive_dir = tmp_path / "mc_archive"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(archive_dir)))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run_monte_carlo()
    assert window._mc_worker is not None
    assert window._mc_worker.archive_dir == archive_dir
    assert window._mc_worker.mc_config.num_runs == 3
    assert not window.monte_carlo_action.isEnabled()
    assert not window.run_action.isEnabled()  # can't start a second run while one is in flight
    assert window._busy_timer.isActive()


def _enable_monte_carlo(window):
    from spacemissionstudio.schema.scenario import DispersionConfig, MonteCarloConfig

    _add_valid_spacecraft(window)
    window.scenario_editor.monte_carlo_group.set_spacecraft_names(["sat-1"])
    window.scenario_editor.monte_carlo_group.from_dataclass(MonteCarloConfig(
        enabled=True, num_runs=2,
        dispersions=[DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform", bounds=[90, 110])],
    ))


def test_run_monte_carlo_refuses_a_folder_holding_other_files(window, monkeypatch, tmp_path):
    """Audit M10: the batch must never mix with (or be mistaken for) other files."""
    from PySide6.QtWidgets import QFileDialog

    _enable_monte_carlo(window)
    (tmp_path / "notes.txt").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path)))

    window.on_run_monte_carlo()
    assert window._mc_worker is None
    assert "empty folder" in window.run_problems[0]


def test_run_monte_carlo_asks_before_replacing_an_earlier_batch(window, monkeypatch, tmp_path):
    """A folder holding an earlier batch is replaced only after the user
    agrees: No starts nothing, Yes starts a worker that overwrites."""
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    _enable_monte_carlo(window)
    for name in ("MonteCarlo.data", "run0.data", "run0.json", "batch_results.json", "batch_results.npz"):
        (tmp_path / name).write_bytes(b"old")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path)))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)
    answers = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]
    # Discard once the two answers are used: closing the window at teardown asks too.
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda *a, **k: answers.pop(0) if answers else QMessageBox.StandardButton.Discard))

    window.on_run_monte_carlo()  # declined
    assert window._mc_worker is None
    window.on_run_monte_carlo()  # accepted
    assert window._mc_worker is not None and window._mc_worker.overwrite


def test_run_monte_carlo_asks_consent_for_script_blocks(window, monkeypatch, tmp_path):
    """Audit H1: every Monte Carlo run now flies the Mission Sequence, so its
    script blocks need the same consent as Run Simulation."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker
    from spacemissionstudio.schema.command import Command

    _enable_monte_carlo(window)
    window.scenario_editor.mission_sequence_editor.from_command_list([
        Command(kind="propagate", params={"duration_days": 0.01}),
        Command(kind="script_block", params={"code": "pass"}),
    ])
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path / "mc")))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)
    consent = [False, True]
    monkeypatch.setattr(window, "_confirm_script_blocks", lambda blocks: consent.pop(0))

    window.on_run_monte_carlo()
    assert window._mc_worker is None
    window.on_run_monte_carlo()
    assert window._mc_worker is not None and window._mc_worker.allow_scripts


def test_monte_carlo_finished_stops_busy_indicator_and_reenables_actions(window, start_batch):
    """A finished Monte Carlo batch stops the busy indicator and enables both
    run actions."""
    _enable_monte_carlo(window)  # Run is enabled again only for a scenario that can run (UI-55)
    start_batch(window).finished_ok.emit([])
    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()
    assert window.monte_carlo_action.isEnabled()


def test_monte_carlo_finished_with_no_failures_shows_a_toast(window, start_batch):
    """Regression guard: found while checking this tab's feedback for
    consistency -- _on_run_finished (the single-run sibling) already
    shows a toast on success, but this Monte Carlo equivalent had none
    at all.
    """
    _enable_monte_carlo(window)
    start_batch(window).finished_ok.emit([])

    toasts = getattr(window, "_spacemissionstudio_active_toasts", [])
    assert any("Monte Carlo complete" in t.text() for t in toasts)


def test_monte_carlo_finished_with_failures_does_not_show_a_toast(window, monkeypatch, start_batch):
    """The QMessageBox.warning already shown for a partial failure is
    strong enough feedback on its own -- same reasoning as
    _on_run_failed having no toast alongside its own QMessageBox.critical.
    """
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))
    _enable_monte_carlo(window)
    start_batch(window).finished_ok.emit([2])

    toasts = getattr(window, "_spacemissionstudio_active_toasts", [])
    assert not any("Monte Carlo complete" in t.text() for t in toasts)


def test_monte_carlo_failed_stops_busy_indicator_and_reenables_actions(window, monkeypatch, start_batch):
    """A failed Monte Carlo batch stops the busy indicator and enables both run
    actions."""
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: None))
    _enable_monte_carlo(window)  # Run is enabled again only for a scenario that can run (UI-55)
    start_batch(window).failed.emit("boom")
    assert not window._busy_timer.isActive()
    assert window.run_action.isEnabled()
    assert window.monte_carlo_action.isEnabled()


def test_run_monte_carlo_cancel_dialog_does_not_start_worker(window, monkeypatch):
    """Cancelling the archive-folder dialog starts no Monte Carlo worker."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.schema.scenario import MonteCarloConfig

    _add_valid_spacecraft(window)
    window.scenario_editor.monte_carlo_group.set_spacecraft_names(["sat-1"])
    window.scenario_editor.monte_carlo_group.from_dataclass(MonteCarloConfig(enabled=True))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: ""))

    window.on_run_monte_carlo()
    assert window._mc_worker is None


def test_run_with_mission_sequence_ignores_live_flag_and_shows_mission_output(window, monkeypatch):
    """A run with a mission sequence is never live, whatever the Live plot
    toggle says (MissionEngine has no live mode)."""
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.schema.command import Command

    _add_valid_spacecraft(window)
    window.scenario_editor.mission_sequence_editor.from_command_list([
        Command(kind="script_block", params={"code": "pass"}),
    ])
    window.scenario_editor.changed.emit()

    captured = {}
    original_init = RunWorker.__init__

    def spy_init(self, scenario, model_base_dir=None, live=False, parent=None, allow_scripts=False):
        captured["live"] = live
        captured["allow_scripts"] = allow_scripts
        original_init(self, scenario, model_base_dir=model_base_dir, live=live, parent=parent,
                      allow_scripts=allow_scripts)

    monkeypatch.setattr(RunWorker, "__init__", spy_init)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)
    monkeypatch.setattr(type(window), "_confirm_script_blocks", lambda self, blocks: True)

    window.live_plot_action.setChecked(True)
    window.on_run()

    # MissionEngine has no run_live() equivalent (see RunWorker.run()) --
    # a mission_sequence run always ignores the live-plot toggle.
    assert captured["live"] is False


def test_script_blocks_run_only_after_the_user_confirms(window, monkeypatch):
    """SRS-S-03: a scenario with a script_block asks first. Declining
    starts nothing; confirming starts the run with the consent passed on."""
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.schema.command import Command

    _add_valid_spacecraft(window)
    window.scenario_editor.mission_sequence_editor.from_command_list([
        Command(kind="script_block", label="mine", params={"code": "print('hello')"}),
    ])
    window.scenario_editor.changed.emit()
    started, asked = [], []
    monkeypatch.setattr(RunWorker, "start", lambda self: started.append(self.allow_scripts))

    monkeypatch.setattr(type(window), "_confirm_script_blocks", lambda self, blocks: asked.append(blocks) or False)
    window.on_run()
    assert started == []
    assert [path for path, _ in asked[0]] == ["mission_sequence[0]"]

    monkeypatch.setattr(type(window), "_confirm_script_blocks", lambda self, blocks: True)
    window.on_run()
    assert started == [True]


def test_script_block_confirmation_shows_the_code_and_defaults_to_no(window, monkeypatch):
    """The confirmation lists each block's path and code, and No is the
    default button."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.schema.command import Command

    seen = {}

    def fake_exec(box):
        seen["details"] = box.detailedText()
        seen["default"] = box.defaultButton() is box.button(QMessageBox.StandardButton.No)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    block = Command(kind="script_block", label="mine", params={"code": "print('hello')"})
    assert window._confirm_script_blocks([("mission_sequence[0]", block)]) is False
    assert "mission_sequence[0] (mine): 14 characters, SHA-256 " in seen["details"]
    assert "print('hello')" in seen["details"]
    assert seen["default"]


def test_script_block_confirmation_shows_all_of_a_long_block(window, monkeypatch):
    """Audit R3: only the first 600 characters were shown, with no sign of
    the cut, and Yes ran all of it. The whole code is shown now, with its
    length and SHA-256, so a payload after harmless lines is seen."""
    import hashlib

    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.schema.command import Command

    seen = {}
    monkeypatch.setattr(QMessageBox, "exec", lambda box: seen.setdefault("details", box.detailedText())
                        and QMessageBox.StandardButton.No)
    code = "x = 1\n" * 200 + "import shutil; shutil.rmtree('/')\n"  # the payload after 1200 harmless characters
    block = Command(kind="script_block", params={"code": code})
    assert window._confirm_script_blocks([("mission_sequence[2]", block)]) is False
    assert code in seen["details"]
    assert f"{len(code)} characters, SHA-256 {hashlib.sha256(code.encode()).hexdigest()}" in seen["details"]


def test_run_finished_with_command_summary_shows_mission_output_tab(window, start_run):
    """A finished mission-sequence run switches to Mission Output, which counts
    the commands run."""
    from spacemissionstudio.engine.results import CommandSummary, ReportEntry, ResultSet

    summary = CommandSummary(reports=[ReportEntry(label="x", t_s=1.0, values={})], commands_executed=1)
    _add_valid_spacecraft(window)
    start_run(window).finished_ok.emit(ResultSet(scenario_name="test", series={}), summary)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them

    assert window.current_view() is window.mission_output_widget
    assert "1 command run" in window.mission_output_widget.summary_label.text()


def test_run_finished_without_command_summary_shows_results_tab(window, start_run):
    """A finished plain run switches to the Results page."""
    from spacemissionstudio.engine.results import ResultSet

    _add_valid_spacecraft(window)
    worker = start_run(window)
    window.show_view(window.lifetime_widget)  # some page other than the run views
    worker.finished_ok.emit(ResultSet(scenario_name="test", series={}), None)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them
    assert window.current_view() is window.results_widget


def test_close_with_no_unsaved_changes_does_not_prompt(window, monkeypatch):
    """Closing without unsaved changes closes at once, without asking."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QMessageBox

    question_calls = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: question_calls.append(1)))

    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted()


# -- Abort Simulation (direct user feedback: "there should also be the
# option to abort a running simulation, if needed, without breaking the
# tool") -- see gui.run_worker.RunWorker's own module docstring for the
# cooperative-cancellation design these tests exercise the MainWindow
# wiring for.

def test_abort_action_disabled_until_a_run_starts(window):
    """Abort is disabled before any run."""
    assert not window.abort_action.isEnabled()


def test_on_run_enables_abort_action(window, monkeypatch):
    """Starting a run enables Abort."""
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread

    window.on_run()

    assert window.abort_action.isEnabled()


def test_on_run_monte_carlo_never_enables_abort_action(window, monkeypatch):
    """MonteCarloWorker has no request_cancel() -- see abort_action's own
    construction comment in main_window.py -- so a Monte Carlo run must
    never enable it.
    """
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker
    from spacemissionstudio.schema.scenario import MonteCarloConfig

    _add_valid_spacecraft(window)
    window.scenario_editor.monte_carlo_group.set_spacecraft_names(["sat-1"])
    window.scenario_editor.monte_carlo_group.from_dataclass(MonteCarloConfig(enabled=True))
    window.scenario_editor.changed.emit()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: "/tmp/mc"))
    monkeypatch.setattr(MonteCarloWorker, "start", lambda self: None)

    window.on_run_monte_carlo()

    assert not window.abort_action.isEnabled()


def test_run_finished_disables_abort_action(window, start_run):
    """A finished run disables Abort."""
    from spacemissionstudio.engine.results import ResultSet

    _add_valid_spacecraft(window)
    worker = start_run(window)
    assert window.abort_action.isEnabled()
    worker.finished_ok.emit(ResultSet(scenario_name="test", series={}), None)
    assert not window.abort_action.isEnabled()


def test_run_failed_disables_abort_action(window, monkeypatch, start_run):
    """A failed run disables Abort."""
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: None))
    _add_valid_spacecraft(window)
    worker = start_run(window)
    assert window.abort_action.isEnabled()
    worker.failed.emit("boom")
    assert not window.abort_action.isEnabled()


def test_on_abort_run_calls_request_cancel_on_the_running_worker(window, monkeypatch):
    """Abort asks the running worker to cancel and disables itself."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.run_worker import RunWorker

    # isRunning() is patched to always return True below (to simulate an
    # in-flight worker without a real thread) -- if that patch is still
    # in effect when qtbot's teardown closes this window, closeEvent()
    # would hit its own real, unmocked "run in progress" QMessageBox and
    # block forever in this offscreen test session waiting for a click
    # that never comes. Mocked here too, same as
    # test_close_while_run_in_progress_is_blocked, so teardown can't hang
    # on it regardless of fixture teardown ordering.
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))

    _add_valid_spacecraft(window)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)
    window.on_run()
    assert window.abort_action.isEnabled()

    cancel_calls = []
    monkeypatch.setattr(RunWorker, "isRunning", lambda self: True)
    monkeypatch.setattr(RunWorker, "request_cancel", lambda self: cancel_calls.append(1))

    window.on_abort_run()

    assert cancel_calls == [1]
    assert not window.abort_action.isEnabled()


def test_on_abort_run_is_a_no_op_without_a_running_worker(window):
    """Abort without a run does nothing and raises nothing."""
    # No run ever started -- window._run_worker is still None -- must not
    # raise.
    window.on_abort_run()
    assert not window.abort_action.isEnabled()


def test_run_cancelled_updates_results_widget_and_status(window, start_run):
    """A cancelled run stops the busy indicator, switches Abort off and Run on,
    plots the partial result with the run's epoch on the Results page and says
    the run was cancelled."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    _add_valid_spacecraft(window)  # Run is enabled again only for a scenario that can run (UI-55)
    window.scenario_editor.epoch_edit.setText("2032-01-01T00:00:00")
    worker = start_run(window)
    assert window.abort_action.isEnabled()
    partial = ResultSet(scenario_name="test")
    partial.add(TimeSeries("sat-1.position_N", [0.0, 1.0], ("x", "y", "z"),
                            [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]], units="m"))

    worker.cancelled.emit(partial, None)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them

    assert not window._busy_timer.isActive()
    assert not window.abort_action.isEnabled()
    assert window.run_action.isEnabled()
    assert len(window.results_widget.plot_names()) == 1
    assert window.results_widget._epoch_utc == "2032-01-01T00:00:00"
    assert window.current_view() is window.results_widget
    assert window.statusBar().currentMessage() == "Run 1 cancelled."


def test_run_cancelled_with_command_summary_shows_mission_output_tab(window, start_run):
    """A cancelled mission-sequence run switches to Mission Output, which
    counts the commands run."""
    from spacemissionstudio.engine.results import CommandSummary, ReportEntry, ResultSet

    summary = CommandSummary(reports=[ReportEntry(label="x", t_s=1.0, values={})], commands_executed=1)
    _add_valid_spacecraft(window)
    start_run(window).cancelled.emit(ResultSet(scenario_name="test", series={}), summary)
    window.finish_run_end()  # M6b: the end of a run is shown in steps; take them

    assert window.current_view() is window.mission_output_widget
    assert "1 command run" in window.mission_output_widget.summary_label.text()


def test_end_to_end_cancel_signal_updates_window_without_crashing(window, qtbot, monkeypatch):
    """Drives the real signal/slot connection (RunWorker.cancelled ->
    MainWindow._on_run_cancelled) through a real background QThread,
    matching test_close_while_run_in_progress_is_blocked's approach for
    the same reason: this is the one thing a pure method-call test like
    the ones above can't prove -- that the Signal(object, object) really
    is connected end to end.
    """
    from spacemissionstudio.engine.results import ResultSet
    from spacemissionstudio.gui.run_worker import RunWorker

    _add_valid_spacecraft(window)
    partial = ResultSet(scenario_name="test", series={})

    def fake_run(self):
        self.cancelled.emit(partial, None)

    monkeypatch.setattr(RunWorker, "run", fake_run)

    window.on_run()
    qtbot.waitUntil(lambda: window._run_worker is not None, timeout=5000)
    qtbot.waitUntil(lambda: not window._run_worker.isRunning(), timeout=5000)
    # cancelled is a queued (cross-thread) connection -- the QThread
    # reporting not-running any more doesn't guarantee the GUI thread has
    # actually processed the queued slot invocation yet, so wait on the
    # slot's own observable effect rather than the thread state.
    qtbot.waitUntil(lambda: not window.abort_action.isEnabled(), timeout=5000)

    assert window.statusBar().currentMessage() == "Run 1 cancelled."


def test_about_dialog_shows_version_and_basilisk_status(window, monkeypatch):
    """Regression guard for a real gap found while auditing the rest of
    the app: spacemissionstudio.__version__ already existed (a packaged
    desktop app, shipping .deb/Windows installers), but nothing in the
    GUI surfaced it anywhere -- no Help menu, no About dialog, no
    version visible at all.
    """
    import spacemissionstudio

    window.on_about()  # a window of the app since UI audit B12 (UI-48), not QMessageBox.about

    shown_text = window._about_dialog.text()
    assert spacemissionstudio.__version__ in shown_text
    assert "Basilisk" in shown_text
    assert "Licensed under the EUPL" in shown_text and "ISC" in shown_text  # legal milestone M2


# -- autosave / crash recovery (design-philosophy roadmap item M4) ----------

def test_autosave_tick_does_nothing_when_not_dirty(window):
    """Without unsaved changes, the autosave timer writes no recovery file."""
    from spacemissionstudio.gui import autosave

    assert not window._dirty
    window._autosave_timer.timeout.emit()  # the timer's tick
    assert autosave.read_recovery_file() is None


def test_autosave_tick_writes_recovery_file_while_dirty(window):
    """With unsaved changes, the autosave timer writes a recovery file holding
    the scenario and no original path."""
    from spacemissionstudio.gui import autosave

    _add_valid_spacecraft(window)
    assert window._dirty

    window._autosave_timer.timeout.emit()  # the timer's tick

    info = autosave.read_recovery_file()
    assert info is not None
    assert info.scenario.spacecraft[0].name == "sat-1"
    assert info.original_path is None  # never saved yet in this test


def test_autosave_tick_skips_silently_when_scenario_currently_invalid(window):
    """Mid-edit, the in-memory scenario can be transiently invalid (e.g.
    a spacecraft with an empty name) -- the autosave tick must skip
    that tick quietly rather than popping an error dialog on a timer
    the user never directly triggered.
    """
    from spacemissionstudio.gui import autosave
    from spacemissionstudio.schema.scenario import OrbitIC, SpacecraftConfig

    window.scenario_editor.spacecraft_list.from_list([
        SpacecraftConfig(name="", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0],
                                                 velocity_km_s=[0, 7.5, 0]))
    ])
    window.scenario_editor.changed.emit()
    assert window._dirty

    window._autosave_timer.timeout.emit()  # the timer's tick; must not raise

    assert autosave.read_recovery_file() is None


def test_saving_clears_the_recovery_file(window, tmp_path, monkeypatch):
    """Saving removes the recovery file."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui import autosave

    _add_valid_spacecraft(window)
    window._autosave_timer.timeout.emit()  # the timer's tick
    assert autosave.read_recovery_file() is not None

    save_path = tmp_path / "scenario.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(save_path), "")))
    window.on_save_as()

    assert autosave.read_recovery_file() is None


def test_discarding_unsaved_changes_clears_the_recovery_file(window, monkeypatch):
    """Discarding unsaved changes (File > New, Discard) removes the recovery
    file."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave

    _add_valid_spacecraft(window)
    window._autosave_timer.timeout.emit()  # the timer's tick
    assert autosave.read_recovery_file() is not None

    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window.on_new()

    assert autosave.read_recovery_file() is None


def test_check_autosave_recovery_with_no_recovery_file_does_nothing(window):
    """Without a recovery file, the start-up check changes nothing."""
    window._check_autosave_recovery()  # must not raise, nothing to restore
    assert window._current_path is None
    assert not window._dirty


def test_check_autosave_recovery_user_accepts_restores_and_marks_dirty(window, monkeypatch):
    """Accepting recovery restores the scenario and its original path, still
    marked unsaved."""
    from pathlib import Path

    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(name="recovered", epoch_utc="2030-01-01T00:00:00Z")
    scenario.spacecraft = [SpacecraftConfig(
        name="recovered-sat", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0])
    )]
    original_path = Path("/does/not/matter/mission.json")
    autosave.write_recovery_file(scenario, original_path)

    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Open))

    window._check_autosave_recovery()
    window.load_scenario_widget.recovered_card.restore_button.click()  # the card on Home, not a box (HOME-5)

    assert window.scenario_editor.spacecraft_list.to_list()[0].name == "recovered-sat"
    assert window._current_path == original_path
    assert window._dirty  # recovered content is still unsaved -- NOT the same as a clean open
    assert window.windowTitle().endswith("*")


def test_check_autosave_recovery_user_declines_clears_file_and_leaves_editor_untouched(window, monkeypatch):
    """Declining recovery removes the recovery file and leaves the editor empty
    and unchanged."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SpacecraftConfig

    scenario = Scenario(name="recovered", epoch_utc="2030-01-01T00:00:00Z")
    scenario.spacecraft = [SpacecraftConfig(
        name="recovered-sat", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0])
    )]
    autosave.write_recovery_file(scenario, None)

    monkeypatch.setattr(QMessageBox, "question",
                         staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))

    window._check_autosave_recovery()
    window.load_scenario_widget.recovered_card.discard_button.click()  # the card on Home, not a box (HOME-5)

    assert window.scenario_editor.spacecraft_list.to_list() == []
    assert not window._dirty
    assert autosave.read_recovery_file() is None


def test_join_finished_worker_waits_out_a_thread_that_already_signalled(qtbot):
    """Regression test: a worker emits its terminal signal from INSIDE
    run(), so Run can be re-enabled while that thread is still returning;
    on_run()/on_run_monte_carlo() replacing the last reference to it then
    made Qt abort the whole app ("QThread: Destroyed while thread is still
    running"). _join_finished_worker() must leave it fully stopped first.
    """
    import threading

    from PySide6.QtCore import QThread

    from spacemissionstudio.gui.main_window import _join_finished_worker

    release = threading.Event()

    class _SignalsThenLingers(QThread):
        done = Signal()

        def run(self):
            self.done.emit()
            release.wait(5)  # still "returning" after its terminal signal  # [s]

    worker = _SignalsThenLingers()
    with qtbot.waitSignal(worker.done, timeout=5000):
        worker.start()
    assert worker.isRunning()

    threading.Timer(0.05, release.set).start()  # [s]
    _join_finished_worker(worker)
    assert not worker.isRunning()
    _join_finished_worker(None)  # no previous worker: a no-op


def test_explain_tab_title_counts_pre_run_warnings(window, qapp, qtbot):
    """Pre-run checks (engine.scenario_checks) only help if they're seen:
    the Explain tab's own title says when there's something to check."""
    from pathlib import Path

    templates = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
    from spacemissionstudio.schema import load_scenario

    assert window.open_path(next(templates.glob("19_*.json")))
    _explained(window, qtbot)
    assert window.overview_item.text(0) == "Overview"
    late = load_scenario(next(templates.glob("19_*.json")))
    late.epoch_utc = "2030-01-01T00:00:00"  # the old epoch: no Berlin pass in the run
    window.scenario_editor.from_scenario(late)
    window.scenario_editor.changed.emit()
    _explained(window, qtbot)
    assert window.overview_item.text(0) == "Overview (1 to check)"


def test_a_run_hands_the_scenarios_featured_series_to_the_results_tab(window, monkeypatch):
    """The Results tab's one-click suggestions come from the scenario
    being run -- template 19's description names five series."""
    from pathlib import Path

    from spacemissionstudio.engine.series_names import featured_series
    from spacemissionstudio.gui.run_worker import RunWorker
    from spacemissionstudio.schema import load_scenario

    path = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                .glob("19_*.json"))
    assert window.open_path(path)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread
    window.on_run()
    assert window.results_widget._featured == featured_series(load_scenario(path))
    assert len(window.results_widget._featured) == 5


def test_a_run_hands_the_wheels_names_to_the_results_tab(window, monkeypatch):
    """The Results tab labels a reaction wheel's line with the wheel's
    name (SRelD K-46): template 12's four wheels, rw-1 to rw-4, name the
    columns wheel_0 to wheel_3 of sat-1's wheel speeds."""
    from pathlib import Path

    from spacemissionstudio.gui.run_worker import RunWorker

    path = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                .glob("12_*.json"))
    assert window.open_path(path)
    monkeypatch.setattr(RunWorker, "start", lambda self: None)  # don't actually spin up the thread
    window.on_run()
    assert window.results_widget._device_labels == {
        "sat-1.rw_speeds": {"wheel_0": "rw-1", "wheel_1": "rw-2", "wheel_2": "rw-3", "wheel_3": "rw-4"}}


def test_finished_runs_are_kept_for_comparison(window):
    """Each finished or cancelled run joins the session's history, and the
    Results tab offers the earlier ones (UX/UI guidelines, run comparison)."""
    import numpy as np

    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    window._last_run_scenario = window.scenario_editor.draft_scenario()
    window._last_run_epoch_utc = window._last_run_scenario.epoch_utc
    for _ in range(2):
        result = ResultSet("r")
        result.add(TimeSeries("sat-1.position_N", np.arange(3.0), ("x", "y", "z"), np.zeros((3, 3)), units="m"))
        window._keep_run(result, cancelled=False)
    assert [r.number for r in window.run_history.runs] == [1, 2]
    assert window.results_widget.compare_combo.findData(1) >= 0
    window._clear_run_views()
    assert not window.results_widget.compare_combo.isVisibleTo(window.results_widget)


def test_the_run_page_says_monte_carlo_is_off_before_run(window):
    """Audit G5: the run mode could be Monte Carlo while the scenario's
    Monte Carlo was off, and Run said so only after the click. The Run
    page's Monte Carlo options now say it is off, with Enable Monte Carlo,
    which turns it on and opens Scenario > Monte Carlo; the note goes when
    Monte Carlo is on."""
    group = window.scenario_editor.monte_carlo_group
    group.enabled_check.setChecked(False)
    window.set_run_mode("monte_carlo")
    window.show_view(window.run_page)
    note = window.run_page.monte_carlo_off
    assert note.isVisibleTo(window.run_page)
    window.run_page.enable_monte_carlo_button.click()
    assert group.enabled_check.isChecked()
    assert not note.isVisibleTo(window.run_page)
    assert window.current_view() is window.scenario_editor
    assert window.scenario_editor.page_tree.current_page() is window.scenario_editor.monte_carlo_page


def test_a_running_monte_carlo_batch_can_be_cancelled_and_the_window_closed(window, monkeypatch, tmp_path):
    """Audit G3: the window would not close while a batch ran, and Esc did
    not stop it. Esc now cancels it; closing asks Cancel and close (the
    batch is cancelled and waited for, the runs finished kept) or Keep
    running (the default: the window stays)."""
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QMessageBox

    calls = []

    class Batch:
        def isRunning(self):
            return True

        def request_cancel(self):
            calls.append("cancel")

        def wait(self):
            calls.append("wait")

    window._mc_worker, window._mc_total, window._mc_archive_dir = Batch(), 4, tmp_path
    window.on_abort_run()
    assert calls == ["cancel"]

    answers = []
    monkeypatch.setattr(QMessageBox, "exec", lambda self: answers.append(self.text()) or 0)
    choice = {"text": "Keep running"}
    monkeypatch.setattr(QMessageBox, "clickedButton",
                        lambda self: next(b for b in self.buttons() if b.text() == choice["text"]))
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted() and calls == ["cancel"]
    assert answers[0].startswith("A Monte Carlo batch is running (0 of 4 runs finished). Cancel it and close?")

    choice["text"] = "Cancel and close"
    window._mark_clean()
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() and calls == ["cancel", "cancel", "wait"]
    window._mc_worker = None


def test_a_run_from_an_unchanged_file_records_the_file_and_an_edited_one_does_not(window, tmp_path, start_run):
    """Transparency audit 2b: the run's provenance names the scenario file
    and the SHA-256 of its bytes when the run starts from it unchanged. After
    an edit the file is not the scenario run, so nothing is recorded."""
    import hashlib

    from spacemissionstudio.engine.results import ResultSet, RunProvenance
    from spacemissionstudio.schema import OrbitIC, Scenario, SpacecraftConfig

    path = tmp_path / "mine.json"
    Scenario(name="mine", epoch_utc="2030-01-01T00:00:00", spacecraft=[SpacecraftConfig(
        name="sat-1", orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0],
                                    velocity_km_s=[0.0, 7.5, 0.0]))]).save(path)
    assert window.open_path(path)

    def finished_run():
        result = ResultSet(scenario_name="mine", provenance=RunProvenance(
            spacemissionstudio_version="test", basilisk_version="test", run_started_utc="-", integrator="rkf78",
            dynamics_task_rate_s=10.0))
        start_run(window).finished_ok.emit(result, None)  # Run records the file as it starts
        return result.provenance

    unchanged = finished_run()
    assert (unchanged.scenario_file, unchanged.scenario_file_sha256) == (
        "mine.json", hashlib.sha256(path.read_bytes()).hexdigest())
    window._mark_dirty()
    assert finished_run().scenario_file == ""


def test_opening_and_undo_update_the_views_once(window, qtbot, monkeypatch):
    """Each field that is filled in is a change, but the views follow once,
    when the whole scenario is in (decision FAST-6)."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    updates = []
    explainer = window.scenario_explainer_widget
    request = explainer.request
    monkeypatch.setattr(explainer, "request", lambda scenario: updates.append(scenario) or request(scenario))
    assert window.open_path(next(TEMPLATES_DIR.glob("23_*.json")))
    assert [scenario.name for scenario in updates] == [window.scenario_editor.name_edit.text()]
    first = window.scenario_editor.name_edit.text()
    window.scenario_editor.name_edit.setText("another name")
    window._record_history()
    updates.clear()
    window.on_undo()
    assert [scenario.name for scenario in updates] == [first]
