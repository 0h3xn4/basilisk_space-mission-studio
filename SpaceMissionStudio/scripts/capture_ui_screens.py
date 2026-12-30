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

"""Screenshots of every window, tab, page, menu and dialog of the GUI, for
the UI overhaul (docs/ui/UI_OVERHAUL.md): before it, after each milestone,
and after it. Offscreen, in one theme per process::

    QT_QPA_PLATFORM=offscreen python scripts/capture_ui_screens.py docs/ui/screenshots/before
    QT_QPA_PLATFORM=offscreen python scripts/capture_ui_screens.py OUT --theme dark

``--theme both`` (the default) runs the script once per theme, into
``OUT/light`` and ``OUT/dark``. The example project is template 23 (the
complete small satellite): every scenario page, a run of it (Results,
Events, Log), a second run (Compare), the Monte Carlo template 09 run as a
short batch, an End of Life estimate, the run mode menu, and every dialog, modal ones
included (grabbed while open, then closed). Needs Basilisk and the support
data. The run history and Home's recent scenarios go to a temporary folder,
not ~/.spacemissionstudio.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SIZE = (1440, 900)  # [px] a common laptop screen; the window's size for every shot
DIALOG_SIZE = (1100, 760)  # [px]
EXAMPLE = "23_starter_complete_small_satellite.json"
MONTE_CARLO = "09_monte_carlo_dispersion_analysis.json"


def _slug(text: str) -> str:
    keep = "".join(c.lower() if c.isalnum() else "_" for c in text)
    while "__" in keep:
        keep = keep.replace("__", "_")
    return keep.strip("_")


def capture(out: Path, theme: str) -> int:
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QScrollArea, QTabWidget

    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging

    apply_theme(app, theme)
    out.mkdir(parents=True, exist_ok=True)
    configure_logging(log_dir=Path(tempfile.mkdtemp(prefix="sms-ui-logs-")))  # not beside the screenshots
    runs = Path(tempfile.mkdtemp(prefix="sms-ui-runs-"))
    run_store.default_root = lambda: runs  # keep this capture's runs out of the user's history
    from PySide6.QtCore import QSettings

    from spacemissionstudio.gui import recent_files

    recent_ini = str(Path(tempfile.mkdtemp(prefix="sms-ui-settings-")) / "settings.ini")
    # and the files it opens out of the user's recent scenarios (Home)
    recent_files._settings = lambda: QSettings(recent_ini, QSettings.Format.IniFormat)
    from spacemissionstudio.gui import results_widget

    layout_ini = str(Path(recent_ini).with_name("layout.ini"))  # and Results' saved layouts, both ways
    results_widget._settings = lambda: QSettings(layout_ini, QSettings.Format.IniFormat)
    try:  # the export log (M8) too
        from spacemissionstudio.gui import export_log

        export_log._settings = lambda: QSettings(recent_ini, QSettings.Format.IniFormat)
    except ImportError:
        pass

    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.schema import load_scenario

    taken: list[str] = []
    counter = [0]

    def spin(duration_s: float) -> None:
        end = time.time() + duration_s
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)  # [s]

    def wait(done, limit_s: float, what: str) -> bool:
        end = time.time() + limit_s
        while time.time() < end:
            app.processEvents()
            time.sleep(0.05)  # [s]
            if done():
                spin(1.0)  # [s]
                return True
        print(f"timed out waiting for {what}", file=sys.stderr)
        return False

    def save(widget, name: str) -> None:
        counter[0] += 1
        file = f"{counter[0]:03d}_{_slug(name)}.png"
        widget.grab().save(str(out / file))
        taken.append(file)
        print(f"wrote {out / file}")

    def dialog_shot(dialog, name: str, size=DIALOG_SIZE, settle_s: float = 1.2) -> None:
        dialog.resize(*size)
        dialog.show()
        spin(settle_s)
        save(dialog, name)
        dialog.close()
        dialog.deleteLater()
        spin(0.2)  # [s]

    def modal_shot(trigger, name: str) -> None:
        """Runs ``trigger``, which opens a modal dialog; grabs and closes it."""
        def grab_and_close():
            modal = QApplication.activeModalWidget()
            if modal is None:
                print(f"no modal dialog for {name}", file=sys.stderr)
                return
            spin(0.6)  # [s]
            save(modal, name)
            if isinstance(modal, QDialog):
                modal.reject()
            else:
                modal.close()
        QTimer.singleShot(800, grab_and_close)  # [ms]
        trigger()
        spin(0.3)  # [s]

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window.resize(*SIZE)
    window.show()
    spin(2.0)  # [s]
    save(window, "start_templates")
    # Home (M3): a template selected, and the reference-data card that
    # replaced the start-up dialog (asked here without fetching anything).
    home = window.load_scenario_widget
    home.select(next(card.name for card in home.cards if card.name.startswith("22 ")))
    spin(0.5)  # [s]
    save(window, "start_template_selected")
    home.reference_card.ask()
    spin(0.5)  # [s]
    save(window, "start_reference_data")
    home.reference_card.dismiss()

    def workspace(prefix: str) -> None:
        """Every scenario-tree node (pages and their sections), the other
        areas of the rail with the pages of Run and Results, and the side
        panel's tabs."""
        tree = window.scenario_editor.page_tree
        for path, item in tree.paths():
            window.show_view(window.scenario_editor)
            tree.tree.setCurrentItem(item)
            spin(0.8)  # [s]
            save(window, f"{prefix}_scenario_{path}")
        tabs_of = {"run": window.run_views, "results": window.results_views}
        if hasattr(window, "reports_views"):  # M8: Exports, then Flight Software
            tabs_of["reports"] = window.reports_views
        for area in window.shell.page_areas():
            if area.id == "scenario":
                continue
            tabs = tabs_of.get(area.id)
            if tabs is not None:
                for sub in range(tabs.count()):
                    window.show_view(tabs.widget(sub))
                    spin(1.5)  # [s]
                    save(window, f"{prefix}_{area.label}_{tabs.tabText(sub)}")
            else:
                window.shell.show_area(area.id)
                spin(1.2)  # [s]
                save(window, f"{prefix}_{area.label}")
        for dock in window._docks():
            window.show_view(dock.widget())
            spin(0.8)  # [s]
            save(window, f"{prefix}_panel_{dock.windowTitle().split(' (')[0]}")

    window.open_path(TEMPLATES_DIR / EXAMPLE)
    spin(2.0)  # [s]
    workspace("before_run")

    # No menu bar since M2a: the one menu left is the run mode's.
    menu = window.run_mode_menu
    menu.popup(window.run_mode_button.mapToGlobal(QPoint(0, window.run_mode_button.height())))
    spin(0.6)  # [s]
    save(menu, "menu_run_mode")
    menu.close()
    # M5b: Run > Run in the other two modes (Single is in the workspace's shots).
    for mode in ("monte_carlo", "sil"):
        window.set_run_mode(mode)
        window.show_view(window.run_page)
        spin(1.0)  # [s]
        save(window, f"run_page_{mode}")
    window.set_run_mode("single")

    window.show_view(window.results_widget)
    window.on_run()
    spin(2.5)  # [s]
    save(window, "run_in_progress")
    wait(lambda: window._run_worker is None or not window._busy_progress.isVisible(), 900.0, "the run")  # [s]
    spin(2.0)  # [s]
    workspace("after_run")

    window.scenario_editor.name_edit.setText(window.scenario_editor.name_edit.text() + " (edited)")
    spin(1.2)  # [s]
    window.show_view(window.results_widget)
    spin(1.0)  # [s]
    save(window, "stale_results")
    epoch = window.scenario_editor.epoch_edit.text()
    window.scenario_editor.epoch_edit.setText("2030-13-45T99:00:00")
    spin(1.2)  # [s]
    save(window, "invalid_field")
    window.show_view(window.problems_widget)
    spin(0.6)  # [s]
    save(window, "invalid_field_problems")
    window.scenario_editor.epoch_edit.setText(epoch)
    spin(1.0)  # [s]

    window.on_run()
    spin(1.0)  # [s]
    wait(lambda: not window._busy_progress.isVisible(), 900.0, "the second run")  # [s]
    combo = window.results_widget.compare_combo
    if combo.count() > 1:
        combo.setCurrentIndex(1)
    window.show_view(window.results_widget)
    spin(2.0)  # [s]
    save(window, "results_compared")
    window.show_view(window.compare_widget)
    spin(1.5)  # [s]
    save(window, "compare_two_runs")

    for name, size in {"1280x720": (1280, 720), "2560x1440": (2560, 1440)}.items():
        window.resize(*size)
        spin(1.5)  # [s]
        window.show_view(window.results_widget)
        spin(1.5)  # [s]
        save(window, f"window_{name}_results")
        window.show_view(window.scenario_editor)
        spin(1.0)  # [s]
        save(window, f"window_{name}_scenario")
    window.resize(*SIZE)
    spin(1.0)  # [s]

    window.open_path(TEMPLATES_DIR / "22_starter_first_leo_satellite.json")
    spin(1.5)  # [s]
    window.show_view(window.lifetime_widget)
    window.lifetime_widget.compute()
    wait(lambda: window.lifetime_widget._worker is None, 600.0, "the lifetime estimate")  # [s]
    save(window, "end_of_life_computed")

    # Template 09 as a short batch (3 runs of 0.05 days instead of 20 of a
    # day): the screens are the same, and the full batch takes over 20 min.
    import json

    batch = json.loads((TEMPLATES_DIR / MONTE_CARLO).read_text(encoding="utf-8"))
    batch["monte_carlo"]["num_runs"] = 3
    batch["sim_settings"]["duration_days"] = 0.05  # [day]
    batch_path = Path(tempfile.mkdtemp(prefix="sms-ui-batch-")) / MONTE_CARLO
    batch_path.write_text(json.dumps(batch, indent=2), encoding="utf-8")
    window.open_path(batch_path)
    spin(1.5)  # [s]
    # A batch asks for its archive folder in a modal file dialog: answer it
    # here (the harness only; the app is unchanged), or the capture waits.
    from PySide6.QtWidgets import QFileDialog

    archive = Path(tempfile.mkdtemp(prefix="sms-ui-archive-"))
    QFileDialog.getExistingDirectory = staticmethod(lambda *args, **kwargs: str(archive))
    window.set_run_mode("monte_carlo")
    window.on_run()
    spin(2.0)  # [s]
    save(window, "monte_carlo_running")
    wait(lambda: window._mc_worker is None or not window._busy_progress.isVisible(), 1800.0, "the Monte Carlo batch")
    spin(2.0)  # [s]
    if window.results_views.indexOf(window.monte_carlo_results_widget) >= 0:
        window.show_view(window.monte_carlo_results_widget)
        spin(1.5)  # [s]
        save(window, "monte_carlo_results")
    window.set_run_mode("single")

    window.open_path(TEMPLATES_DIR / EXAMPLE)
    spin(1.5)  # [s]
    editor = window.scenario_editor
    editor.show_json()
    spin(1.0)  # [s]
    save(window, "json_view")
    # M4b: back to Form refused while the JSON does not apply, then Discard.
    editor.json_view.edit.setPlainText("{")
    editor.json_view.flush()
    editor.form_button.click()
    spin(0.5)  # [s]
    save(window, "json_refused")
    editor.json_view.discard_button.click()
    editor.set_json_mode(False)

    # M4b: Explain as Scenario > Overview; a device's and a dispersion's
    # form under its list.
    window.show_view(window.scenario_explainer_widget)
    spin(1.5)  # [s] the explanation, 250 ms after the open, from its worker
    save(window, "scenario_overview")
    window.open_path(TEMPLATES_DIR / "07_attitude_pointing_with_adcs_hardware.json")
    spin(1.0)  # [s]
    item = next(item for path, item in editor.page_tree.paths() if path.endswith("Sensors and actuators"))
    window._show_tree_item(item)
    editor._spacecraft_nodes[0].form.sensor_list.list_widget.setCurrentRow(0)
    spin(1.0)  # [s]
    save(window, "inline_device_form")
    window.open_path(TEMPLATES_DIR / MONTE_CARLO)
    spin(1.0)  # [s]
    window._show_tree_item(editor.monte_carlo_item)
    editor.monte_carlo_group.dispersion_list.list_widget.setCurrentRow(0)
    spin(1.0)  # [s]
    save(window, "inline_dispersion_form")
    window.open_path(TEMPLATES_DIR / EXAMPLE)
    spin(1.0)  # [s]

    # Dialogs, each opened on the example project.
    from spacemissionstudio.gui.command_palette import CommandPalette
    from spacemissionstudio.gui.constellation_dialog import WalkerConstellationDialog
    from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog
    from spacemissionstudio.gui.help_dialog import ManualDialog
    from spacemissionstudio.gui.mission_sequence_editor import _CommandEditorDialog
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog
    from spacemissionstudio.gui.phasing_formation_dialog import PhasingFormationDialog
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.gui.roe_formation_dialog import RoeFormationDialog
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget, _ItemEditorDialog
    from spacemissionstudio.gui.firmware_wizard import FirmwareWizard
    from spacemissionstudio.gui.sil_dialog import SilRunDialog
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.engine.satellite_gallery import Setup
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard, get_wizard_spec

    scenario = load_scenario(TEMPLATES_DIR / EXAMPLE)
    sc = scenario.spacecraft[0]
    names = [s.name for s in scenario.spacecraft]
    dialog_shot(PropagationSetupDialog(scenario.gravity, scenario.sim_settings, scenario.space_weather, parent=window),
                "dialog_propagation_setup")
    sc_dialog = SpacecraftEditorDialog(config=sc, parent=window, simulation_mode=scenario.simulation_mode)
    sc_tabs = sc_dialog.findChildren(QTabWidget)[0]
    sc_dialog.resize(*DIALOG_SIZE)
    sc_dialog.show()
    for index in range(sc_tabs.count()):
        sc_tabs.setCurrentIndex(index)
        spin(0.8)  # [s]
        save(sc_dialog, f"dialog_spacecraft_{sc_tabs.tabText(index)}")
        areas = [a for a in sc_tabs.widget(index).findChildren(QScrollArea) if a.verticalScrollBar().maximum() > 0]
        if isinstance(sc_tabs.widget(index), QScrollArea) and sc_tabs.widget(index).verticalScrollBar().maximum() > 0:
            areas.insert(0, sc_tabs.widget(index))
        if areas:
            bar = areas[0].verticalScrollBar()
            bar.setValue(bar.maximum())
            spin(0.6)  # [s]
            save(sc_dialog, f"dialog_spacecraft_{sc_tabs.tabText(index)}_end")
            bar.setValue(0)
    lists = sc_dialog.findChildren(SensorActuatorListWidget)
    sc_dialog.close()
    for device_list in lists:
        if device_list._items:
            dialog_shot(_ItemEditorDialog(device_list._item_cls, device_list._kind_choices, item=device_list._items[0],
                                          parent=window), f"dialog_device_{device_list._items[0].kind}", size=(900, 700))
    if scenario.ground_stations:
        dialog_shot(GroundStationEditorDialog(scenario.ground_stations[0], parent=window), "dialog_ground_station",
                    size=(760, 620))
    if scenario.mission_sequence:
        dialog_shot(_CommandEditorDialog(command=scenario.mission_sequence[0], parent=window, spacecraft_names=names),
                    "dialog_mission_sequence_step", size=(820, 640))
    dialog_shot(_DispersionEditorDialog(names, parent=window), "dialog_monte_carlo_dispersion", size=(760, 560))
    dialog_shot(ModelEditorDialog(sc.model, spacecraft_name=sc.name), "dialog_3d_model", settle_s=5.0)
    dialog_shot(SatelliteGalleryDialog(Setup(), parent=window), "dialog_satellite_gallery", size=(1160, 780))
    dialog_shot(WalkerConstellationDialog([t for t in names], parent=window), "dialog_walker_constellation",
                size=(820, 640))
    dialog_shot(PhasingFormationDialog(names, parent=window, spacecraft=scenario.spacecraft), "dialog_phasing_formation",
                size=(820, 640))
    dialog_shot(RoeFormationDialog(names, parent=window, spacecraft=scenario.spacecraft), "dialog_roe_formation",
                size=(820, 640))
    dialog_shot(SilRunDialog(sc.name, parent=window), "dialog_sil_run", size=(820, 600))
    dialog_shot(FirmwareWizard(scenario, None, parent=window), "dialog_new_firmware_test", size=(820, 600))  # FIL-25
    dialog_shot(StartupFetchDialog(window), "dialog_startup_fetch", size=(760, 520))
    dialog_shot(CommandPalette(window.palette_entries(), window), "dialog_command_palette", size=(720, 520))
    window.on_keyboard_shortcuts()  # Settings > Keyboard since M2a, no longer a dialog
    spin(0.8)  # [s]
    save(window, "settings_keyboard_shortcuts")
    dialog_shot(ManualDialog(window), "dialog_user_manual")
    window.show_view(window.data_panel_widget)
    spin(1.5)  # [s]
    save(window.data_dialog, "dialog_reference_data")
    window.data_dialog.close()
    spec = get_wizard_spec(EXAMPLE)
    if spec is not None:
        wizard = TemplateCustomizeWizard(scenario, spec, window)
        wizard.resize(1000, 720)
        wizard.show()
        spin(1.2)  # [s]
        save(wizard, "dialog_customize_template")
        wizard.close()
    from spacemissionstudio.gui.facet_editor import BoxFacetDialog
    from spacemissionstudio.gui.model_editor_dialog import _ImportOptionsDialog
    from spacemissionstudio.gui.orbit_ic_widget import OrbitSwitchDialog

    dialog_shot(BoxFacetDialog(window), "dialog_box_facets", size=(640, 420))
    dialog_shot(_ImportOptionsDialog(Path("bus.obj"), True, window), "dialog_obj_import_options", size=(560, 320))
    from spacemissionstudio.schema.scenario import OrbitIC

    # The dialog takes orbits since its value sheets (it took the values as text before).
    elements = OrbitIC(type="classical_elements", semi_major_axis_km=6928.0, eccentricity=0.0, inclination_deg=97.59,
                       raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0)
    converted = OrbitIC(type="cartesian", position_km=[6928.0, 0.0, 0.0], velocity_km_s=[0.0, -1.0, 7.5])
    own = OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 0.0, 7.5])
    dialog_shot(OrbitSwitchDialog(window, "Classical elements", "Cartesian state", elements, converted, own, ""),
                "dialog_orbit_type_switch", size=(640, 300))
    modal_shot(window.on_about, "dialog_about")
    window.scenario_editor.name_edit.setText("unsaved edit")
    spin(0.5)  # [s]
    modal_shot(window.on_new, "dialog_confirm_discard")

    print(f"{len(taken)} screenshots in {out}")
    (out / "INDEX.txt").write_text("\n".join(taken) + "\n", encoding="utf-8")
    window._dirty = False
    window.close()
    return 0


def main(argv: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Screenshots of every screen of the GUI, offscreen.")
    parser.add_argument("out", nargs="?", default="docs/ui/screenshots/before")
    parser.add_argument("--theme", choices=("light", "dark", "both"), default="both")
    args = parser.parse_args(argv)
    if args.theme != "both":
        return capture(Path(args.out), args.theme)
    env = dict(os.environ, QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"))
    failed = 0
    for theme in ("light", "dark"):
        failed |= subprocess.call([sys.executable, __file__, str(Path(args.out) / theme), "--theme", theme], env=env)
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
