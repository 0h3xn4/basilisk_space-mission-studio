import functools, sys, tempfile, time
from pathlib import Path
print = functools.partial(print, flush=True)
def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    apply_theme(app, "light")
    runs = Path(tempfile.mkdtemp()); run_store.default_root = lambda: runs
    from spacemissionstudio.gui.main_window import MainWindow
    def spin(s):
        e = time.time() + s
        while time.time() < e: app.processEvents(); time.sleep(0.02)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(1280, 720); w.show(); spin(1.5)
    w.open_path(TEMPLATES_DIR / "23_starter_complete_small_satellite.json"); spin(1.5)
    tree = w.scenario_editor.page_tree
    item = next(i for p, i in tree.paths() if p.endswith("Orbit / mass"))
    w.show_view(w.scenario_editor); tree.tree.setCurrentItem(item); spin(1.0)
    from PySide6.QtWidgets import QLineEdit
    name = [e for e in w.scenario_editor.findChildren(QLineEdit) if e.isVisible() and e.text() == "smallsat-1"][0]
    y0 = name.mapTo(w, name.rect().topLeft()).y()
    print("problems dock before:", w.problems_dock.isVisible())
    w.grab().save(str(out / "typing_before.png"))
    name.setFocus(); name.selectAll()
    QTest.keyClick(name, Qt.Key.Key_Backspace); spin(1.0)
    print("after clearing the name: problems dock", w.problems_dock.isVisible(), "focus still in field:", name.hasFocus())
    w.grab().save(str(out / "typing_cleared.png"))
    QTest.keyClicks(name, "sat-a"); spin(1.0)
    print("after typing the new name: problems dock", w.problems_dock.isVisible(), "title", w.problems_dock.windowTitle())
    w.grab().save(str(out / "typing_after.png"))
    w._dirty = False; w.close()
if __name__ == "__main__": main()
