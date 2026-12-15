import functools, sys, tempfile, time
from pathlib import Path
print = functools.partial(print, flush=True)
def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    w_, h_ = (int(v) for v in sys.argv[2].split("x"))
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    apply_theme(app, sys.argv[3] if len(sys.argv) > 3 else "light")
    runs = Path(tempfile.mkdtemp()); run_store.default_root = lambda: runs
    from spacemissionstudio.gui.main_window import MainWindow
    def spin(s):
        e = time.time() + s
        while time.time() < e: app.processEvents(); time.sleep(0.02)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(w_, h_); w.show(); spin(1.5)
    w.open_path(TEMPLATES_DIR / "23_starter_complete_small_satellite.json"); spin(1.5)
    tree = w.scenario_editor.page_tree
    item = next(i for p, i in tree.paths() if p.endswith("Orbit / mass"))
    w.show_view(w.scenario_editor); tree.tree.setCurrentItem(item); spin(1.0)
    print("inspector visible at start:", w.side_dock.isVisible(), w.side_dock.width())
    w.show_view(w.results_widget); spin(0.5)
    w._show_trace_panel(); spin(1.0)
    print("trace path: inspector", w.side_dock.isVisible(), w.side_dock.width(), "trace", w.calculation_dock.isVisible(), w.calculation_dock.width())
    w.grab().save(str(out / "trace_first.png"))
    w.show_view(w.scenario_editor); spin(0.5)
    print("after Ctrl+I:", w.side_dock.isVisible(), w.side_dock.width())
    w.grab().save(str(out / "inspector_empty.png"))
    from PySide6.QtWidgets import QAbstractSpinBox
    spins = [s for s in w.scenario_editor.findChildren(QAbstractSpinBox) if s.isVisible()]
    spins[1].setFocus(); spin(1.0)
    print("focused", spins[1].text(), "dock width", w.side_dock.width())
    w.grab().save(str(out / "inspector_field.png"))
    w._dirty = False; w.close()
if __name__ == "__main__": main()
