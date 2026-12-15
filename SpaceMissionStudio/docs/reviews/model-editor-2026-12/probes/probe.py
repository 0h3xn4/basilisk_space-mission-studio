"""Model editor UX probe (review 2026-12). Usage: probe.py OUT [--size WxH] [--theme light]"""
from __future__ import annotations
import argparse, json, os, shutil, sys, tempfile, time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--size", default="1920x1080"); ap.add_argument("--theme", default="light")
    ap.add_argument("--template", default="28_octagonal_bus_3d_model.json")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication, QTabWidget, QMenu, QToolButton
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, a.theme)
    configure_logging(log_dir=Path(tempfile.mkdtemp(prefix="me-logs-")))
    runs = Path(tempfile.mkdtemp(prefix="me-runs-")); run_store.default_root = lambda: runs
    from spacemissionstudio.gui import recent_files, results_widget
    ini = str(Path(tempfile.mkdtemp(prefix="me-settings-")) / "settings.ini")
    recent_files._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    results_widget._settings = lambda: QSettings(ini.replace("settings", "layout"), QSettings.Format.IniFormat)
    from spacemissionstudio.gui.main_window import MainWindow

    def spin(s):
        end = time.time() + s
        while time.time() < end:
            app.processEvents(); time.sleep(0.02)
    n = [0]
    def shot(w, name):
        n[0] += 1
        f = out / f"{n[0]:02d}_{name}.png"
        w.grab().save(str(f)); print("shot", f.name, w.width(), w.height())

    sw, sh = (int(v) for v in a.size.split("x"))
    # A copy of the template in a folder of its own, so imports may write beside it.
    work = Path(tempfile.mkdtemp(prefix="me-scn-"))
    src = TEMPLATES_DIR / a.template
    shutil.copy(src, work / src.name)
    meshes = TEMPLATES_DIR.parent / "meshes"
    if meshes.exists():
        shutil.copytree(meshes, work.parent / "meshes", dirs_exist_ok=True)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window.resize(sw, sh); window.show(); spin(2)
    window.open_path(work / src.name); spin(2)
    shot(window, "main_scenario")
    window.on_open_3d_model(); spin(1)
    eds = window.scenario_editor.spacecraft_list.model_editors()
    ed = eds[0]
    spin(4)
    shot(ed, "editor_default_size")
    report = {"editor_size": [ed.width(), ed.height()], "form_min_width": ed._form_area.minimumWidth()}
    ed.resize(sw, sh - 60); spin(3)
    shot(ed, "editor_full")
    for row in range(ed.parts_list.count()):
        ed.parts_list.setCurrentRow(row); spin(1.5)
        shot(ed, f"part_{row}_{ed.selected_part().name.replace(' ', '_').replace('+','p').replace('-','m')}")
    tabs = [t for t in ed.findChildren(QTabWidget)][0]
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i); spin(1.0)
        shot(ed, f"tab_{i}_{tabs.tabText(i).replace(' ', '_')}")
    json.dump(report, open(out / "report.json", "w"), indent=1)
    ed.discard(); window.close()

if __name__ == "__main__":
    main()
