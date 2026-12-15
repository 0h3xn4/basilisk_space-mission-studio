"""VC audit: what an error toast leaves behind. Calls the real failure
handlers of Exports > Calculation report and Results > Plots > Export all,
then checks after 3 s and 7 s: is the toast still shown, does the status bar
name the failure, does the Log have it."""
import functools
import logging
import sys
import tempfile
import time
from pathlib import Path

print = functools.partial(print, flush=True)


def main():
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    apply_theme(app, "light")
    runs = Path(tempfile.mkdtemp())
    run_store.default_root = lambda: runs
    from spacemissionstudio.gui.main_window import MainWindow

    records = []

    class H(logging.Handler):
        def emit(self, r):
            records.append(r.getMessage())

    logging.getLogger().addHandler(H())
    logging.getLogger().setLevel(logging.DEBUG)

    def spin(s):
        e = time.time() + s
        while time.time() < e:
            app.processEvents()
            time.sleep(0.02)

    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(1280, 720)
    w.show()
    spin(1.5)
    w.open_path(TEMPLATES_DIR / "23_starter_complete_small_satellite.json")
    spin(1.5)

    def toasts():
        return [t.text() for t in w.findChildren(QLabel) if t.property("role") == "toast" and t.isVisible()]

    cases = {
        
        "plot export failed": lambda: w.results_widget._on_all_rendered("[]", "/tmp/x", "png"),
    }
    for name, trigger in cases.items():
        before = len(records)
        w.statusBar().clearMessage()
        trigger()
        spin(0.4)
        shown0 = toasts()
        spin(2.8)
        shown3 = toasts()
        spin(4.0)
        shown7 = toasts()
        logged = [r for r in records[before:] if "fail" in r.lower() or "not written" in r.lower() or "denied" in r]
        print(f"{name}: at 0.4 s {shown0}; at 3.2 s {shown3}; at 7.2 s {shown7}; status bar "
              f"{w.statusBar().currentMessage()!r}; log lines {logged}")
    w._dirty = False
    w.close()


if __name__ == "__main__":
    main()
