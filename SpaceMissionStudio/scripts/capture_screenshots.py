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
"""Capture the screenshots in ``docs/images/`` from the real GUI, offscreen.

Run from the ``SpaceMissionStudio`` folder, in an environment with
Basilisk 2.13.0, the ``gui`` extra and the reference data installed (the
Earth orientation too) and an empty run store (``~/.spacemissionstudio/runs``),
so that the first run is Run 1::

    QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py docs/images

It opens templates 22, 18 and 07 (22 also on its JSON page, a key
misspelt, and on Orbit › Orbit design), opens the Help menu at Template files and the Settings page, runs template 22 for
one day and then two (Plots, Compare), shows the radiation dose of the
first run, fills Software › Modules and modes for template 07, runs the
firmware tests of a wheel project on template 07, runs template 25's
Monte Carlo batch into a temporary folder, estimates template 22's
lifetime and sweeps it over four altitudes, estimates template 18's
propellant budget, opens template 33's Generate dialog, runs template 33
and solves its meshed thermal model, and saves each view at 1600 x 900
pixels. It also opens a part of template 35's run in the 3D View, the steps of
template 08, the design checks of template 32, the plan of template 35, the
trace of a figure of template 22, the pipeline and the ground link of
template 07, the payloads of template 55, the 3D model editor with the satellite of template 28, and the satellite
gallery. The thermal solve
and the batch take the longest (a few minutes each).

On the offscreen platform, the script gives Qt a screen of at least
1920 x 1080 pixels (a configuration file in a temporary folder). The
offscreen platform's own screen is 800 x 800 pixels, and it cuts the
dialogs to that width.

``--theme light|dark`` captures in that theme (default: light, as the
documentation shows) and ``--size WxH`` at another window size, e.g. for
the dark-theme and 2560 x 1440 checks, into another folder::

    QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py /tmp/dark --theme dark --size 1280x720

Offscreen, the 3D view (Qt WebEngine) needs Chromium's software WebGL,
or it shows "WebGL is not supported"; run as root, also without its
sandbox::

    QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --use-angle=swiftshader --enable-unsafe-swiftshader" \
        QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py docs/images
"""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

WINDOW_SIZE = (1600, 900)  # [px]
WIZARD_SIZE = (960, 640)  # [px]
TOAST_S = 5.0  # [s] long enough for the "Opened ..." notice to fade
SCREEN_SIZE = (1920, 1080)  # [px] the smallest offscreen screen the script gives Qt
SWEEP_ALTITUDES = "400, 450, 500, 550"  # [km] the manual's example (Lifetime against altitude)


def _offscreen_screen(size: tuple) -> None:
    """On the plain offscreen platform, a screen of at least
    ``SCREEN_SIZE`` and ``size`` [px], before the QApplication starts.
    The platform's own screen is 800 x 800 px, and a dialog bigger than
    the screen is cut to it (the 3D model editor, the IDM import and the
    Customize dialog)."""
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        return
    width, height = max(size[0], SCREEN_SIZE[0]), max(size[1], SCREEN_SIZE[1])  # [px]
    config = Path(tempfile.mkdtemp(prefix="sms_screens_")) / "offscreen.json"
    config.write_text(json.dumps({"screens": [{"name": "docs", "x": 0, "y": 0, "width": width, "height": height,
                                               "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}),
                      encoding="utf-8")
    os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config}"


def main(out: Path, theme: str = "light", size: tuple = WINDOW_SIZE) -> int:
    _offscreen_screen(size)
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard, get_wizard_spec
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.schema import load_scenario

    apply_theme(app, theme)
    out.mkdir(parents=True, exist_ok=True)

    def process_events() -> None:
        """One turn of the event loop, with the widgets that the app
        gave to deleteLater() gone: processEvents() alone leaves them, and
        a picture then shows an old text under the new one."""
        app.processEvents()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def spin(duration_s: float) -> None:
        end = time.time() + duration_s
        while time.time() < end:
            process_events()
            time.sleep(0.02)  # [s]

    def wait(done, limit_s: float, what: str) -> None:
        end = time.time() + limit_s
        while time.time() < end:
            process_events()
            time.sleep(0.05)  # [s]
            if done():
                spin(1.0)  # [s]
                return
        raise SystemExit(f"timed out waiting for {what}")

    def open_template(name: str) -> None:
        window.open_path(TEMPLATES_DIR / name)
        spin(TOAST_S)

    def save(name: str) -> None:
        window.grab().save(str(out / name))
        print(f"wrote {out / name}")

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window.resize(*size)
    window.show()
    spin(5.0)  # [s] the status bar has its last text

    home = window.load_scenario_widget
    card = next(card for card in home.cards if card.name.startswith("22 "))
    window.activateWindow()
    home.select(card.name)
    card.setFocus()
    spin(1.0)  # [s]
    save("load_scenario_tab.png")
    capture_help_menu(window, out, spin)
    capture_settings(window, out, spin)

    open_template("22_starter_first_leo_satellite.json")
    window.show_view(window.scenario_editor.scenario_page)  # its Scenario page (Explain is the tree's Overview, M4b)
    spin(4.0)  # [s]
    save("scenario_editor_tab.png")
    capture_json_page(window, out, spin)
    capture_orbit_design(window, out, spin, wait)

    window.on_run()
    wait(lambda: window.event_timeline_widget.table.row_count() > 0, 300.0, "the run of template 22")  # [s]
    window.show_view(window.event_timeline_widget)
    spin(2.0 * TOAST_S)  # [s] the notice about Trace, after the first run, is gone
    save("events_tab.png")
    capture_plots(window, out, spin)
    capture_trace(window, out, spin)
    capture_radiation_dose(window, out, spin, wait)
    capture_tle_from_run(window, out, spin, wait)
    capture_orbit_knowledge(window, out, spin, wait)

    # Compare: the same template again, two days long (the manual's caption).
    scenario = window.scenario_editor.to_scenario()
    scenario.sim_settings.duration_days = 2.0  # [day]
    window.scenario_editor.from_scenario(scenario)
    runs_before = len(window.run_history.runs)
    window.on_run()
    wait(lambda: len(window.run_history.runs) > runs_before and not window._run_worker.isRunning(), 300.0,
         "the two-day run of template 22")  # [s]
    window.show_view(window.compare_widget)
    spin(4.0)  # [s] the overlaid plot loads
    save("compare_tab.png")

    window.show_view(window.lifetime_widget)
    window.lifetime_widget.compute()
    wait(lambda: window.lifetime_widget._worker is None, 300.0, "the lifetime estimate")  # [s]
    save("end_of_life_tab.png")
    capture_lifetime_sweep(window, out, spin, wait)

    open_template("18_leo_station_keeping.json")
    window.show_view(window.budget_widget)
    window.budget_widget.compute()
    wait(lambda: window.budget_widget._worker is None, 600.0, "the budget")  # [s]
    save("budget_tab.png")

    # Monte Carlo: template 25's batch, in a temporary folder.
    import tempfile

    from PySide6.QtWidgets import QFileDialog

    batch_dir = Path(tempfile.mkdtemp(prefix="sms_monte_carlo_"))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(batch_dir))
    from PySide6.QtWidgets import QMessageBox

    # A batch an earlier capture left in that folder is replaced, not asked about.
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    open_template("25_monte_carlo_orbit_and_drag_dispersions.json")
    window.on_run_monte_carlo()
    wait(lambda: window.monte_carlo_results_widget.batch is not None and not window._mc_worker.isRunning(),
         3600.0, "the Monte Carlo batch of template 25")  # [s]
    window.show_view(window.monte_carlo_results_widget)
    spin(4.0)  # [s]
    save("monte_carlo_tab.png")

    open_template("04_walker_constellation.json")
    capture_coverage(window, out, spin, wait)

    open_template("07_attitude_pointing_with_adcs_hardware.json")
    window.show_view(window.flight_software_widget)
    spin(1.5)  # [s]
    save("flight_software_tab.png")
    capture_modules_and_modes(window, out, spin)
    open_template("07_attitude_pointing_with_adcs_hardware.json")  # the picture before changed its control law
    capture_ground_link(window, out, spin)
    capture_pipeline(window, out, spin, wait)
    capture_firmware(window, out, spin, wait)
    open_template("57_rate_limited_turn_with_a_steering_law.json")
    capture_controller_test(window, out, spin, wait)
    open_template("07_attitude_pointing_with_adcs_hardware.json")
    capture_controller_design(window, out, spin, wait)
    capture_own_control_law(window, out, spin, wait)
    capture_flight_software_in_c(window, out, spin, wait)
    open_template("19_sun_pointing_comms_link.json")
    capture_sun_outages(window, out, spin, wait)
    capture_thermal(window, out, spin, wait, open_template)
    open_template("35_eo_operations_week.json")
    capture_mission_view(window, out, spin, wait)
    open_template("08_mission_sequence_orbit_raise.json")
    capture_mission_sequence(window, out, spin)
    open_template("32_smallsat_design_checks.json")
    capture_design_checks(window, out, spin, wait)
    open_template("35_eo_operations_week.json")
    capture_operations_plan(window, out, spin, wait)
    open_template("55_earth_observation_payloads.json")
    capture_payloads(window, out, spin)

    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    craft = load_scenario(TEMPLATES_DIR / "28_octagonal_bus_3d_model.json").spacecraft[0]
    editor = ModelEditorDialog(craft.model, spacecraft_name=craft.name)
    editor.resize(*size)
    editor.show()
    spin(6.0)  # [s] the 3D view loads plotly.js and draws
    editor.view._show_camera({"eye": {"x": 0.45, "y": 0.5, "z": 0.25}, "up": {"x": 0.0, "y": 0.0, "z": 1.0},
                              "center": {"x": -0.1, "y": -0.1, "z": -0.15}})
    spin(3.0)  # [s]
    editor.grab().save(str(out / "model_editor.png"))
    print(f"wrote {out / 'model_editor.png'}")
    editor.close()

    capture_idm_import(out, spin)
    capture_satellite_gallery(out, spin)
    capture_satellite_save(out, spin)

    name = "22_starter_first_leo_satellite.json"
    wizard = TemplateCustomizeWizard(load_scenario(TEMPLATES_DIR / name), get_wizard_spec(name))
    wizard.resize(*WIZARD_SIZE)
    wizard.show()
    spin(1.5)  # [s]
    wizard.grab().save(str(out / "customize_wizard.png"))
    print(f"wrote {out / 'customize_wizard.png'}")
    return 0


PICTURE_DAYS = 0.1  # [day] the part of template 35's week that mission_view.png needs
PICTURE_TIME_S = 8110.0  # [s] its camera has the Nile delta in view, in daylight


def _above_the_craft(view) -> None:
    """The camera of ``mission_view.png``: above the spacecraft and a little
    behind it, so that the ground that its own camera sees is beside it.
    The C++ view or the page draws."""
    import numpy as np

    craft, frame = view.scene.crafts[0], view.slider.value()
    up, along = (track[frame] / np.linalg.norm(track[frame]) for track in (craft.position_km, craft.velocity_km_s))
    camera = craft.size_km * (-0.3 * along - 0.3 * np.cross(up, along) + 1.7 * up)  # [km]
    if view.native is not None:
        view.native.do("setCamera", json.dumps(camera.tolist()))
    else:
        view.web_view.page().runJavaScript(f"MV.camera.position.fromArray({json.dumps(camera.tolist())}); "
                                           "MV.controls.update(); MV.dirty = true;")


def capture_satellite_gallery(out: Path, spin) -> None:
    """``satellite_gallery.png``: the gallery for a new spacecraft in a
    blank scenario, with a satellite whose wings turn to the Sun."""
    from spacemissionstudio.engine.satellite_gallery import Setup
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    dialog = SatelliteGalleryDialog(Setup(orbit_only=True))
    dialog.show()
    dialog.choose("earth-observation-150")
    spin(0.5)  # [s]
    dialog.grab().save(str(out / "satellite_gallery.png"))
    print(f"wrote {out / 'satellite_gallery.png'}")
    dialog.close()


def capture_satellite_save(out: Path, spin) -> None:
    """``satellite_save.png``: the window that saves one's own satellite
    into the gallery, with the satellite of a template in it."""
    from spacemissionstudio.engine import satellite_gallery as gallery
    from spacemissionstudio.gui.satellite_save_dialog import SaveSatelliteDialog

    own = gallery.new_spacecraft(gallery.BY_KEY["earth-observation-150"].variants[0], "eo-sat")
    dialog = SaveSatelliteDialog(own, gallery.Setup())
    dialog.name_edit.setText("Our camera satellite")
    dialog.description_edit.setPlainText("The 150 kg bus with the 300 mm telescope.")
    dialog.name_edit.deselect()
    dialog.show()
    spin(0.5)  # [s]
    dialog.grab().save(str(out / "satellite_save.png"))
    print(f"wrote {out / 'satellite_save.png'}")
    dialog.close()


def capture_mission_view(window, out: Path, spin, wait) -> None:
    """``mission_view.png``: the satellite of the open template 35 in
    Results › 3D View over Egypt, with the ground that its camera sees and
    the target that it has in view. The arrows, on-board estimates and
    lines of the orbit are off for the picture, and as they were after."""
    import numpy as np

    scenario = window.scenario_editor.to_scenario()
    scenario.sim_settings.duration_days = PICTURE_DAYS
    window.scenario_editor.from_scenario(scenario)
    runs_before = len(window.run_history.runs)
    window.on_run()
    wait(lambda: len(window.run_history.runs) > runs_before and not window._run_worker.isRunning(), 300.0,
         "the run of the 3D View")  # [s]
    spin(3.0)  # [s] the window opens Results by itself
    view = window.mission_view_widget
    window.show_view(view)
    spin(6.0)  # [s] the globe's textures load
    hidden = [view.toggle_actions[key] for key in ("axes", "headings", "sunSensors", "estimates", "paths", "trails")
              if view.toggle_actions[key].isChecked()]
    for action in hidden:
        action.setChecked(False)
    view.quality_action.setChecked(False)  # a computer without a graphics card draws slowly, but at full quality
    view.view_combo.setCurrentIndex(1)  # Follow
    view.slider.setValue(int(np.argmin(np.abs(np.asarray(view.scene.times_s) - PICTURE_TIME_S))))
    spin(1.0)  # [s]
    _above_the_craft(view)
    spin(5.0)  # [s] the Earth's squares load
    window.grab().save(str(out / "mission_view.png"))
    print(f"wrote {out / 'mission_view.png'}")
    for action in hidden:
        action.setChecked(True)


def capture_plots(window, out: Path, spin) -> None:
    """``results_plots.png``: Results › Plots after the run of the open
    template 22, as the app opens it."""
    window.show_view(window.results_widget)
    spin(5.0)  # [s] the plot loads
    window.grab().save(str(out / "results_plots.png"))
    print(f"wrote {out / 'results_plots.png'}")


def capture_trace(window, out: Path, spin) -> None:
    """``trace_panel.png``: how the eclipse time of the run of the open
    template 22 was computed, beside Results › Overview."""
    from PySide6.QtCore import Qt

    overview = window.results_overview
    window.show_view(overview)
    spin(1.0)  # [s]
    side = window.side_dock.isVisible()
    card = next(card for card in overview.cards if card.figure.key == "my-sat.eclipse_time")
    window.activateWindow()
    card.setFocus()
    window.explain_focused()  # Ctrl+Shift+I
    window.side_dock.hide()
    window.resizeDocks([window.calculation_dock], [660], Qt.Orientation.Horizontal)  # [px] its lines without a scroll bar
    spin(1.5)  # [s]
    window.grab().save(str(out / "trace_panel.png"))
    print(f"wrote {out / 'trace_panel.png'}")
    window.calculation_dock.hide()
    window.side_dock.setVisible(side)
    spin(0.5)  # [s]


def capture_pipeline(window, out: Path, spin, wait) -> None:
    """``pipeline.png``: the modules of the open template 07 as a graph,
    the attitude controller selected."""
    view = window.pipeline_view
    window.show_view(view)
    # The record of the last run stays until that of the open template is built.
    wait(lambda: view.worker is None and any("mrpFeedback" in module["key"] for module in view.record.get("modules", ())),
         120.0, "the pipeline of template 07")  # [s]
    view.show_graph()
    spin(1.0)  # [s]
    view.graph.select(next(key for key, item in view.graph.modules.items() if "mrpFeedback" in key))
    spin(1.0)  # [s]
    window.grab().save(str(out / "pipeline.png"))
    print(f"wrote {out / 'pipeline.png'}")


def capture_ground_link(window, out: Path, spin) -> None:
    """``ground_link.png``: Run › Run for the open template 07, the ground
    link on. Off again after."""
    section = window.run_page.ground_link
    window.show_view(window.run_page)
    section.on_check.setChecked(True)
    spin(1.0)  # [s]
    window.grab().save(str(out / "ground_link.png"))
    print(f"wrote {out / 'ground_link.png'}")
    section.on_check.setChecked(False)


def capture_payloads(window, out: Path, spin) -> None:
    """``payloads.png``: the first payload of the open template 55 and what
    it gives."""
    editor = window.scenario_editor
    window.show_view(editor.payloads_page)
    editor.payloads_group.list.list_widget.setCurrentRow(0)
    spin(3.0)  # [s]
    window.grab().save(str(out / "payloads.png"))
    print(f"wrote {out / 'payloads.png'}")


def capture_mission_sequence(window, out: Path, spin) -> None:
    """``mission_sequence.png``: the steps of the open template 08, its
    burn selected."""
    window.show_view(window.scenario_editor.mission_sequence_page)
    steps = window.scenario_editor.mission_sequence_editor.tree
    steps.setCurrentItem(steps.topLevelItem(2))
    spin(2.0)  # [s]
    window.grab().save(str(out / "mission_sequence.png"))
    print(f"wrote {out / 'mission_sequence.png'}")


def capture_design_checks(window, out: Path, spin, wait) -> None:
    """``design_checks.png``: the checks of the open template 32's 3D model."""
    checks = window.design_checks_widget
    window.show_view(checks)
    checks.check()
    wait(lambda: checks._worker is None and checks.report is not None, 300.0, "the design checks")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "design_checks.png"))
    print(f"wrote {out / 'design_checks.png'}")


def capture_operations_plan(window, out: Path, spin, wait) -> None:
    """``operations_plan.png``: the plan of the open template 35."""
    plan = window.plan_widget
    window.show_view(plan)
    plan.make_plan()
    wait(lambda: plan._worker is None, 900.0, "the plan of template 35")  # [s]
    spin(2.0)  # [s]
    window.grab().save(str(out / "operations_plan.png"))
    print(f"wrote {out / 'operations_plan.png'}")


def capture_json_page(window, out: Path, spin) -> None:
    """``json_page.png``: template 22 on its JSON page, "dry_mass_kg"
    misspelt "dry_mas_kg": the key underlined where it is, and the cursor
    on it giving its message under the text. The form is shown again
    after, with the template's own text."""
    from PySide6.QtGui import QTextCursor

    editor = window.scenario_editor
    editor.show_json()
    spin(1.0)  # [s]
    edit = editor.json_view.edit
    text = edit.toPlainText()
    start = text.index('"dry_mass_kg"')
    cursor = edit.textCursor()
    cursor.setPosition(start + 1)
    cursor.setPosition(start + len('"dry_mass_kg'), QTextCursor.MoveMode.KeepAnchor)
    edit.setTextCursor(cursor)
    edit.insertPlainText("dry_mas_kg")
    editor.json_view.flush()
    cursor = edit.textCursor()
    cursor.setPosition(start + 4)
    edit.setTextCursor(cursor)
    edit.centerCursor()
    edit.setFocus()
    spin(2.0)  # [s]
    window.statusBar().clearMessage()  # "Opened <the template's path on this computer>"
    spin(0.2)  # [s]
    window.grab().save(str(out / "json_page.png"))
    print(f"wrote {out / 'json_page.png'}")
    edit.undo()
    editor.json_view.flush()
    editor.set_json_mode(False)  # the form again, as the template's Thermal model page needs later
    # The misspelt key, a new error, opened the Problems panel (G8); the
    # shots after this one show the template as it is, without it.
    window.problems_dock.hide()
    spin(1.0)  # [s]


def capture_help_menu(window, out: Path, spin) -> None:
    """``help_menu.png``: the Help menu open on Home, at **Template
    files**. The menu is a window of its own, so it is drawn on the main
    window's picture where it opened."""
    from PySide6.QtGui import QPainter

    bar = window.menuBar()
    help_action = next(a for a in bar.actions() if a.text().replace("&", "") == "Help")
    menu = help_action.menu()
    bar.setActiveAction(help_action)
    spin(1.0)  # [s]
    menu.setActiveAction(next(a for a in menu.actions() if a.text().replace("&", "") == "Template files"))
    spin(1.0)  # [s]
    picture = window.grab()
    painter = QPainter(picture)
    painter.drawPixmap(window.mapFromGlobal(menu.pos()), menu.grab())
    painter.end()
    picture.save(str(out / "help_menu.png"))
    print(f"wrote {out / 'help_menu.png'}")
    menu.close()
    bar.setActiveAction(None)
    spin(0.5)  # [s]


def capture_settings(window, out: Path, spin) -> None:
    """``settings.png``: the top of the Settings page, with the list of its
    sections."""
    window.commands.action("edit.settings").trigger()
    spin(1.0)  # [s]
    window.grab().save(str(out / "settings.png"))
    print(f"wrote {out / 'settings.png'}")


def capture_orbit_design(window, out: Path, spin, wait) -> None:
    """``orbit_design.png``: Orbit › Orbit design with its first search."""
    page = window.orbit_workspace.design_page
    window.show_view(page)
    wait(lambda: page.designs, 60.0, "the orbits of Orbit design")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "orbit_design.png"))
    print(f"wrote {out / 'orbit_design.png'}")


def capture_sun_outages(window, out: Path, spin, wait) -> None:
    """``sun_outages.png``: Comms › Sun outages for a satellite over 19.2
    deg east at the station of template 19, a year ahead."""
    page = window.comms_workspace.sun_outage_page
    window.show_view(page)
    page.question_combo.setCurrentIndex(1)
    page.longitude_field.setValue(19.2)  # [deg]
    wait(lambda: page.table.row_count() > 0, 60.0, "the Sun outages")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "sun_outages.png"))
    print(f"wrote {out / 'sun_outages.png'}")


def capture_coverage(window, out: Path, spin, wait) -> None:
    """``coverage.png``: Orbit › Coverage for the run of template 04, a
    Walker constellation of six."""
    page = window.orbit_workspace.coverage_page
    window.on_run()
    wait(lambda: page.spacecraft_combo.count() == 7, 300.0, "the run of template 04")  # [s] all and each of the six
    window.show_view(page)
    wait(lambda: page.found is not None, 120.0, "the coverage of template 04")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "coverage.png"))
    print(f"wrote {out / 'coverage.png'}")


def capture_tle_from_run(window, out: Path, spin, wait) -> None:
    """``tle_from_run.png``: Orbit › TLE from a run for the run of template
    22, fitted to its first half."""
    page = window.orbit_workspace.tle_page
    window.show_view(page)
    page.end_field.setValue(page.end_field.value() / 2.0)
    wait(lambda: page.found is not None, 60.0, "the TLE of template 22")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "tle_from_run.png"))
    print(f"wrote {out / 'tle_from_run.png'}")


def capture_orbit_knowledge(window, out: Path, spin, wait) -> None:
    """``orbit_knowledge.png``: Orbit › Orbit knowledge for the run of
    template 22, tracked for 0.7 days and then predicted."""
    page = window.orbit_workspace.knowledge_page
    window.show_view(page)
    wait(lambda: page.found is not None, 60.0, "the orbit knowledge of template 22")  # [s]
    page.until_box.setChecked(True)
    page.until_field.setValue(0.7)  # [d] of one
    wait(lambda: page.found is not None and page.found.until_s < page.found.time_s[-1], 60.0, "its prediction")  # [s]
    spin(1.0)  # [s]
    window.grab().save(str(out / "orbit_knowledge.png"))
    print(f"wrote {out / 'orbit_knowledge.png'}")


def capture_radiation_dose(window, out: Path, spin, wait) -> None:
    """``radiation_dose.png``: Orbit › Radiation belts › Dose for the run
    of template 22. Without NASA's electron maps (AE8), which a user
    downloads, it shows the protons only and says so."""
    page = window.orbit_workspace.belts_page
    window.show_view(page)
    page.tabs.setCurrentWidget(page.dose_view)
    wait(lambda: page.found is not None, 300.0, "the radiation belts of template 22")  # [s]
    page.dose_view.wait()
    spin(1.5)  # [s]
    window.grab().save(str(out / "radiation_dose.png"))
    print(f"wrote {out / 'radiation_dose.png'}")


def capture_modules_and_modes(window, out: Path, spin) -> None:
    """``modules_and_modes.png``: Software › Modules and modes for template
    07 with the User Manual's example: a steering law with its rate servo,
    a safe mode and the change to it when the body turns too fast."""
    page = window.software_workspace.modules_page
    window.show_view(page)

    def fill(group, row: int, **cells) -> None:
        for name, text in cells.items():
            group.table.set_cell(row, group.table.column(name), text)

    page.modules.add_button.click()
    page.modules.add_button.click()
    fill(page.modules, 0, params="K1=0.04, omega_max=0.01")
    fill(page.modules, 1, module="rateServoFullNonlinear", params="P=2.5")
    page.modes.add_button.click()
    fill(page.modes, 0, fsw_params="sHatBdyCmd=1 0 0")
    page.transitions.add_button.click()
    fill(page.transitions, 0, signal="body_rate_deg_s", value="2", hold_s="30")
    if not page.apply():
        raise SystemExit(f"Modules and modes: {page.bar.message.text()}")
    page.modules.table.selectRow(0)
    spin(TOAST_S)
    window.grab().save(str(out / "modules_and_modes.png"))
    print(f"wrote {out / 'modules_and_modes.png'}")


def capture_controller_test(window, out: Path, spin, wait) -> None:
    """``controller_test.png``: Attitude › Controller test for template 57:
    a turn of 110 deg with its steering law and with the standard
    controller."""
    page = window.attitude_workspace.controller_test_page
    window.show_view(page)
    page.turn_spin.setValue(110.0)  # [deg]
    page.band_spin.setValue(2.0)  # [deg]
    page.run_test()
    wait(lambda: page._worker is None and page.result is not None, 300.0, "the controller test of template 57")  # [s]
    page.table.view.selectRow(1)
    spin(1.5)  # [s]
    window.grab().save(str(out / "controller_test.png"))
    print(f"wrote {out / 'controller_test.png'}")


def capture_controller_design(window, out: Path, spin, wait) -> None:
    """``controller_design.png`` and ``control_margins.png``: template 07
    with a controller of the user's own (the how-to's gains and notch, and a
    low-pass filter), then its frequency response and its spread."""
    from PySide6.QtWidgets import QScrollArea

    from spacemissionstudio.gui.controller_choice import ControllerGroup

    window.show_view(window.attitude_workspace.attitude_page)
    spin(1.0)  # [s]
    group = next(g for g in window.findChildren(ControllerGroup) if g.isVisible())
    group.combo.setCurrentIndex(group.combo.findData("designedController"))
    form = group.design_form
    form.frequency.setValue(0.005)  # [Hz]
    form.damping.setValue(0.7)
    form.fill_button.click()
    for row, cells in enumerate((("notch", "0.1"), ("low_pass", "0.2"))):  # [Hz]
        form.filters.add_button.click()
        for name, text in zip(("kind", "frequency_hz"), cells):
            form.filters.table.set_cell(row, form.filters.table.column(name), text)
    spin(0.5)  # [s]
    scroll = group.parentWidget()
    while not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    height = window.height()  # [px]
    window.resize(window.width(), 1240)  # the whole group
    spin(0.5)  # [s]
    scroll.verticalScrollBar().setValue(group.mapTo(scroll.widget(), group.rect().topLeft()).y())
    spin(TOAST_S)
    window.grab().save(str(out / "controller_design.png"))
    print(f"wrote {out / 'controller_design.png'}")
    window.resize(window.width(), height)
    page = window.attitude_workspace.control_margins_page
    window.show_view(page)
    page.spread_button.click()
    wait(lambda: not page.spread_sheet.isHidden(), 60.0, "the spread of the margins")  # [s]
    scroll = page.parentWidget()
    while scroll is not None and not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    if scroll is not None:
        scroll.ensureWidgetVisible(page.spread_sheet, 0, 0)
    spin(1.0)  # [s]
    window.grab().save(str(out / "control_margins.png"))
    print(f"wrote {out / 'control_margins.png'}")


def capture_own_control_law(window, out: Path, spin, wait) -> None:
    """``controller_test_own_law.png``: Attitude › Controller test for
    template 07 with a control law in C beside the spacecraft's own
    controller: the starter law with twice its rate gain."""
    import re

    from PySide6.QtWidgets import QScrollArea

    from spacemissionstudio.analyses import controller_test
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    folder = Path(tempfile.mkdtemp(prefix="sms-shot-law-"))
    data = json.loads((TEMPLATES_DIR / "07_attitude_pointing_with_adcs_hardware.json").read_text(encoding="utf-8"))
    data["spacecraft"][0]["fsw_mode"] = "hillPoint"
    path = folder / "scenario.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    window.open_path(path)
    spin(TOAST_S)

    def drive(wizard) -> bool:
        wizard.create_starter()
        for job in wizard._jobs:
            job.wait()
        spin(1.0)  # [s]
        return wizard.create()

    page = window.attitude_workspace.controller_test_page
    shown, window.exec_firmware_wizard = window.exec_firmware_wizard, drive
    try:
        window.show_view(page)
        page.law_button.click()
    finally:
        window.exec_firmware_wizard = shown
    spin(1.0)  # [s]
    law = folder / "control_law" / "control_law.c"
    law.write_text(re.sub(r"(KD\[3\] = \{)(.*?)\}", lambda m: m.group(1) + ", ".join(
        f"{2 * float(gain):.4g}" for gain in m.group(2).split(",")) + "}", law.read_text(encoding="utf-8")),
        encoding="utf-8")
    page.turn_spin.setValue(controller_test.DEFAULT_TURN_DEG)  # not the turn of the page's test before (template 57)
    page.band_spin.setValue(controller_test.DEFAULT_BAND_DEG)
    page.run_button.click()
    wait(lambda: page._worker is None and page.result is not None, 300.0, "the test of the control law in C")  # [s]
    page.table.view.selectRow(len(page.result.runs) - 1)
    spin(1.5)  # [s]
    area = page.parentWidget()
    while area is not None:  # the selection scrolled the page down: its choices are part of the picture
        if isinstance(area, QScrollArea):
            area.verticalScrollBar().setValue(0)
        area = area.parentWidget()
    spin(0.3)  # [s]
    window.grab().save(str(out / "controller_test_own_law.png"))
    print(f"wrote {out / 'controller_test_own_law.png'}")


def capture_flight_software_in_c(window, out: Path, spin, wait) -> None:
    """``flight_software_in_c_source.png``, ``..._criteria.png`` and
    ``..._run.png``: template 58 with the C files that the app writes,
    built (Software › Firmware › Source), its SIL criteria, and the SIL run
    with the values that the code sends."""
    import shutil

    from spacemissionstudio.gui.firmware_page import SOURCE_TAB
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    name = "58_flight_software_in_c.json"
    path = Path(tempfile.mkdtemp(prefix="sms-shot-c-")) / name
    shutil.copy(TEMPLATES_DIR / name, path)
    window.open_path(path)
    spin(TOAST_S)
    page = window.software_workspace.firmware_page
    window.show_view(page)
    wait(lambda: page.starter.button.isEnabled(), 60.0, "the project of template 58")  # [s]
    page.starter.create(next(choice for choice in page.starter.choices() if choice.starter))
    wait(lambda: page.files.row_count() > 1, 60.0, "the C files of template 58")  # [s]
    page.build_button.click()
    wait(lambda: page._job is None and page.badge.text() == "Built", 300.0, "the build of template 58")  # [s]
    page.tabs.setCurrentIndex(next(k for k in range(page.tabs.count()) if page.tabs.tabText(k) == SOURCE_TAB))
    spin(1.5)  # [s]
    window.grab().save(str(out / "flight_software_in_c_source.png"))

    window.show_view(window.software_workspace.sil_criteria_page)
    spin(1.5)  # [s]
    window.grab().save(str(out / "flight_software_in_c_criteria.png"))

    page.fly_button.click()
    spin(2.0)  # [s]
    window.on_run()
    runs = window.software_workspace.sil_runs_page
    wait(lambda: runs.comparison.plots is not None and runs.comparison.report is not None, 300.0,
         "the SIL run of template 58")  # [s]
    window.show_view(runs)
    plots = runs.comparison.plots
    runs.comparison.views.setCurrentWidget(plots)
    plots.show_series("sat-1.sil_debug.mode")
    spin(5.0)  # [s]
    window.grab().save(str(out / "flight_software_in_c_run.png"))
    print(f"wrote {out / 'flight_software_in_c_*.png'}")


def capture_lifetime_sweep(window, out: Path, spin, wait) -> None:
    """``lifetime_sweep.png``: End of Life › Lifetime against altitude
    for template 22 at the manual's four altitudes, kept Sun-synchronous,
    the page scrolled to the table and the plot."""
    from PySide6.QtWidgets import QScrollArea

    section = window.lifetime_widget.sweep_section
    section.altitudes_edit.setText(SWEEP_ALTITUDES)
    section.compute()
    wait(lambda: section._worker is None, 600.0, "the altitude sweep of template 22")  # [s]
    scroll = section.parentWidget()
    while scroll is not None and not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    if scroll is not None:
        scroll.ensureWidgetVisible(section, 0, 0)
    spin(1.0)  # [s]
    window.grab().save(str(out / "lifetime_sweep.png"))
    print(f"wrote {out / 'lifetime_sweep.png'}")


def capture_firmware(window, out: Path, spin, wait) -> None:
    """``firmware_page.png``: Software › Firmware for template 07 with a
    wheel project for the tests' reference firmware (slice FIL-25), built
    and run: the Report tab with the plot of RW-02, the torque step. The build goes
    to the app's own firmware folder, as a user's does."""
    import shutil

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    folder = Path(tempfile.mkdtemp(prefix="sms-shot-fw-"))
    data = json.loads((TEMPLATES_DIR / "07_attitude_pointing_with_adcs_hardware.json").read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [{
        "id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
        "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}]}
    (folder / "fw").mkdir()
    shutil.copy(Path(__file__).resolve().parents[1] / "tests" / "data" / "fil" / "rw_reference" / "rw_firmware.c",
                folder / "fw" / "rw_firmware.c")
    path = folder / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    window.open_path(path)
    spin(TOAST_S)
    page = window.software_workspace.firmware_page
    window.commands["software.run_firmware_tests"].action.trigger()
    wait(lambda: page._job is None and page.shown_report is not None, 900.0, "the firmware tests")  # [s]
    step = next(r for r in range(page.verdicts.row_count()) if page.verdicts.cell(r, 0) == "RW-02")
    page.verdicts.view.selectRow(step)  # the torque step: a plot with something on it
    spin(1.5)  # [s]
    window.grab().save(str(out / "firmware_page.png"))
    print(f"wrote {out / 'firmware_page.png'}")


def capture_thermal(window, out: Path, spin, wait, open_template) -> None:
    """``thermal_generate_dialog.png``: template 33's Generate dialog
    (Scenario › Spacecraft › microsat-1 › Thermal model › Generate from
    the 3D model) with its mesh preview; nothing is generated.
    ``thermal_map.png``: template 33 run and solved, Run › Thermal ›
    3D model, the banded temperature map of the hottest temperatures."""
    from spacemissionstudio.gui.thermal_editor import ThermalGroup

    open_template("33_microsat_thermal.json")
    window.open_thermal_model("microsat-1")

    def shown_group():
        return next((group for group in window.findChildren(ThermalGroup) if group.isVisible()), None)

    wait(lambda: shown_group() is not None, 60.0, "the thermal model page of template 33")  # [s]
    editor = shown_group()
    editor.generate_button.click()
    dialog = editor.generate_dialog
    spin(1.0)  # [s]
    wait(lambda: not dialog.busy(), 120.0, "the Generate dialog's preview")  # [s]
    spin(6.0)  # [s] the preview's web view loads plotly.js and draws
    dialog.grab().save(str(out / "thermal_generate_dialog.png"))
    print(f"wrote {out / 'thermal_generate_dialog.png'}")
    dialog.reject()
    spin(1.0)  # [s]

    runs_before = len(window.run_history.runs)
    window.on_run()
    wait(lambda: len(window.run_history.runs) > runs_before and not window._run_worker.isRunning(), 600.0,
         "the run of template 33")  # [s]
    thermal = window.thermal_widget
    window.show_view(thermal)
    spin(1.0)  # [s]
    thermal.solve()
    wait(lambda: thermal._worker is None and thermal.analysis is not None, 1800.0,
         "the thermal solve of template 33")  # [s]
    thermal.tabs.setCurrentWidget(thermal.model_page)
    spin(10.0)  # [s] the 3D view loads plotly.js and draws the map
    camera = {"eye": {"x": 0.85, "y": 0.85, "z": 0.5}, "up": {"x": 0.0, "y": 0.0, "z": 1.0},
              "center": {"x": 0.0, "y": 0.0, "z": 0.0}}
    thermal.model_view._show_camera(camera)
    spin(3.0)  # [s]
    window.statusBar().clearMessage()
    spin(0.2)  # [s]
    window.grab().save(str(out / "thermal_map.png"))
    print(f"wrote {out / 'thermal_map.png'}")


def capture_idm_import(out: Path, spin) -> None:
    """``idm_import.png``: the IDM-CIC import dialog on a synthetic test
    model (``tests/data/idm/axessat``, made up; never a real model), its
    devices listed with the axes their shapes show, scrolled to the
    thruster added to the 3D model from its plume cone."""
    import tempfile

    from spacemissionstudio.gui.idm_import_dialog import IdmImportDialog

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    from idm_fixtures import model_xml, write_idm

    with tempfile.TemporaryDirectory() as folder:
        dialog = IdmImportDialog(write_idm(Path(folder) / "axessat.idm", model_xml("axessat")))
        dialog.resize(900, 720)  # [px] its own default size: the tabs and the origin row fit
        dialog.show()
        end = time.time() + 30.0  # [s] the file read and the import planned in the worker
        while (dialog.busy() or dialog.plan() is None) and time.time() < end:
            spin(0.1)  # [s]
        dialog.devices_table.scrollToBottom()
        spin(1.0)  # [s]
        dialog.grab().save(str(out / "idm_import.png"))
        print(f"wrote {out / 'idm_import.png'}")
        dialog.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Capture the GUI's screenshots, offscreen.")
    parser.add_argument("out", nargs="?", default="docs/images", help="the folder to write them to")
    parser.add_argument("--theme", choices=("light", "dark"), default="light")
    parser.add_argument("--size", default=f"{WINDOW_SIZE[0]}x{WINDOW_SIZE[1]}", help="the window size, WxH [px]")
    args = parser.parse_args()
    width, height = (int(v) for v in args.size.lower().split("x"))
    sys.exit(main(Path(args.out), args.theme, (width, height)))
