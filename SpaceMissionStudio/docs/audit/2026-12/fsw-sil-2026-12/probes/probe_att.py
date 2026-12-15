import os, shutil, sys, tempfile, time
from pathlib import Path
def main():
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QTabWidget
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, "light"); configure_logging(log_dir=Path(tempfile.mkdtemp()))
    runs = Path(tempfile.mkdtemp()); run_store.default_root = lambda: runs
    from spacemissionstudio.gui import recent_files, results_widget, export_log
    ini = str(Path(tempfile.mkdtemp()) / "s.ini")
    recent_files._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    results_widget._settings = lambda: QSettings(ini + ".l", QSettings.Format.IniFormat)
    export_log._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    from spacemissionstudio.gui.main_window import MainWindow
    def spin(s):
        end = time.time() + s
        while time.time() < end: app.processEvents(); time.sleep(0.02)
    work = Path(tempfile.mkdtemp()); scen = work / "t07.json"
    shutil.copy("/home/user/basilisk_space-mission-studio/SpaceMissionStudio/spacemissionstudio/scenarios/templates/07_attitude_pointing_with_adcs_hardware.json", scen)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False); w.resize(1440, 900); w.show(); spin(2)
    w.open_path(scen); spin(2)
    w.show_view(w.scenario_editor); w.scenario_editor.show_spacecraft(0); spin(1.5)
    for tw in w.findChildren(QTabWidget):
        for i in range(tw.count()):
            if tw.tabText(i) == "Attitude control" and tw.isVisible():
                tw.setCurrentIndex(i); spin(1.5)
    w.grab().save("/tmp/probe/out2/80_attitude_control_tab.png")
    sys.stdout.flush(); os._exit(0)
if __name__ == "__main__": main()
