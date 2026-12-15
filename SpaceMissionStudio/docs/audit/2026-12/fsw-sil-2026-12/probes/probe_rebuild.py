import os, shutil, sys, tempfile, time
from pathlib import Path
def main():
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, "light")
    configure_logging(log_dir=Path(tempfile.mkdtemp()))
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
    work = Path(tempfile.mkdtemp()); scen = work / "t06.json"; shutil.copy("/tmp/fsw/t06.json", scen)
    prog = work / "fsw_adapter_host"; shutil.copy("/tmp/fsw/b3/fsw_adapter_host", prog)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False); w.resize(1440, 900); w.show(); spin(2)
    w.open_path(scen); spin(2); w.set_run_mode("sil"); w.show_view(w.run_page); spin(1.5)
    f = w.run_page.sil_form; f.path_edit.setText(str(prog)); spin(0.3); f.consent_check.setChecked(True); spin(0.3)
    shutil.copy("/tmp/fsw/b1/fsw_adapter_host", prog)  # "rebuild" with a change
    for attempt in (1, 2):
        w.on_run(); spin(6)
        print(f"attempt {attempt}: tick={w.run_page.sil_form.consent_check.isChecked()} status={w.statusBar().currentMessage()!r}", flush=True)
        w.grab().save(f"/tmp/probe/out2/70_rebuilt_attempt{attempt}.png")
    sys.stdout.flush(); os._exit(0)
if __name__ == "__main__": main()
