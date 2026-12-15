"""Thermal UX probe 2: edit takes effect only after a re-run; studies; no-3D-model start; template 20."""
import sys, tempfile, time
from pathlib import Path


def main():
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QScrollArea
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, "light")
    OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
    configure_logging(log_dir=Path(tempfile.mkdtemp(prefix="th-logs-")))
    runs = Path(tempfile.mkdtemp(prefix="th-runs-"))
    run_store.default_root = lambda: runs
    from spacemissionstudio.gui import recent_files, results_widget
    ini = str(Path(tempfile.mkdtemp(prefix="th-set-")) / "s.ini")
    recent_files._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    results_widget._settings = lambda: QSettings(ini + ".layout", QSettings.Format.IniFormat)
    from spacemissionstudio.gui.main_window import MainWindow

    def spin(s):
        end = time.time() + s
        while time.time() < end:
            app.processEvents(); time.sleep(0.02)

    def wait(done, limit):
        end = time.time() + limit
        while time.time() < end:
            app.processEvents(); time.sleep(0.05)
            if done():
                spin(1.0); return True
        print("TIMEOUT"); return False

    def shot(w, name):
        w.grab().save(str(OUT / f"{name}.png")); print("shot", name)

    def run(w):
        w.on_run(); spin(2.0)
        wait(lambda: w._run_worker is None or not w._busy_progress.isVisible(), 900); spin(2.0)

    def solve(tw):
        tw.solve(); spin(1.0); wait(lambda: tw._worker is None, 900); spin(2.0)

    def summary(tw):
        return {n.name: round(n.max_c, 2) for n in tw.analysis.cases[0].summary}

    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(1440, 900); w.show(); spin(2.0)
    print("menus:", [a.text() for a in w.menuBar().actions()])
    for a in w.menuBar().actions():
        if a.menu():
            names = [x.text() for x in a.menu().actions()]
            if any("hermal" in n for n in names):
                print("thermal in menu", a.text(), names)
            for x in a.menu().actions():
                if x.menu():
                    sub = [y.text() for y in x.menu().actions()]
                    if any("hermal" in n for n in sub):
                        print("thermal in submenu", a.text(), ">", x.text(), sub)
    w.open_path(TEMPLATES_DIR / "33_microsat_thermal.json"); spin(3.0)
    ed = w.scenario_editor; tree = ed.page_tree
    node = ed._show_node(ed._spacecraft_nodes, 0); spin(1.0)
    tree.show_section(node.item, "3D model"); spin(1.5)
    tg = node.form.thermal_group
    run(w)
    tw = w.thermal_widget
    w.show_view(tw); spin(1.0); solve(tw)
    base = summary(tw); print("baseline:", base)
    # Studies: sweep and sensitivity
    tw.tabs.setCurrentIndex(5); spin(0.5)
    tw.sweep_values.setText("0.1, 0.3, 0.5") if hasattr(tw, "sweep_values") else None
    t0 = time.time(); tw.run_sweep(); spin(0.5); wait(lambda: tw._study_worker is None, 600)
    print("sweep s:", round(time.time() - t0)); spin(1.5); shot(w, "20_study_sweep")
    t0 = time.time(); tw.run_sensitivity(); spin(0.5); wait(lambda: tw._study_worker is None, 900)
    print("sensitivity s:", round(time.time() - t0)); spin(1.5); shot(w, "21_study_sensitivity")
    # Edit, then solve (stale), then re-run and solve
    tree.show_section(node.item, "3D model"); spin(1.0)
    ft = tg.tables["faces"]
    for r in range(ft.row_count()):
        if ft.cell(r, 0) == "radiator":
            ft.set_cell(r, 4, "0.9"); print("radiator absorptance set to 0.9 on row", r)
    spin(1.5)
    w.show_view(tw); spin(1.0)
    print("solve enabled while stale:", tw.solve_button.isEnabled(), "| tooltip:", tw.solve_button.toolTip())
    solve(tw); stale = summary(tw); print("stale solve:", stale, "same as baseline:", stale == base)
    shot(w, "22_stale_solve")
    run(w); w.show_view(tw); spin(1.0); solve(tw)
    fresh = summary(tw); print("after re-run:", fresh, "same as baseline:", fresh == base)
    shot(w, "23_after_rerun_solve")
    # Start from a template with no thermal model and no 3D model
    w.open_path(TEMPLATES_DIR / "22_starter_first_leo_satellite.json"); spin(3.0)
    ed = w.scenario_editor; tree = ed.page_tree
    node = ed._show_node(ed._spacecraft_nodes, 0); spin(1.0)
    tree.show_section(node.item, "3D model"); spin(1.5)
    tg = node.form.thermal_group
    shot(w, "24_no_model_3d_tab")
    tg.setChecked(True); spin(0.8)
    tg._on_generate(); spin(1.0)
    print("generate without model:", tg.status_label.text())
    sa = tg.parentWidget()
    while sa is not None and not isinstance(sa, QScrollArea):
        sa = sa.parentWidget()
    if sa is not None:
        sa.ensureWidgetVisible(tg, 0, 0); spin(0.5)
    shot(w, "25_no_model_generate")
    w.show_view(w.thermal_widget); spin(1.0); shot(w, "26_thermal_page_no_model")
    # Template 20: the Basilisk sensorThermal thermal feature
    w.open_path(TEMPLATES_DIR / "20_thermal_simulation.json"); spin(3.0)
    ed = w.scenario_editor; tree = ed.page_tree
    node = ed._show_node(ed._spacecraft_nodes, 0); spin(1.0)
    tree.show_section(node.item, "Sensors / actuators"); spin(1.5)
    shot(w, "27_template20_sensors")
    print("template 20 thermal model:", node.form.thermal_group.isChecked())
    print("DONE"); w.close(); spin(1.0)


if __name__ == "__main__":
    main()
