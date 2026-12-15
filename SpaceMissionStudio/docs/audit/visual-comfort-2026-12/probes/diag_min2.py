import sys, time, tempfile, os, functools
print = functools.partial(print, flush=True)
from pathlib import Path
def main():
    from PySide6.QtWidgets import QApplication, QWidget
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    apply_theme(app, "light")
    runs = Path(tempfile.mkdtemp()); run_store.default_root = lambda: runs
    from spacemissionstudio.gui.main_window import MainWindow
    def spin(s):
        e=time.time()+s
        while time.time()<e: app.processEvents(); time.sleep(0.02)
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(853,480); w.show(); spin(1.5)
    w.open_path(TEMPLATES_DIR/"23_starter_complete_small_satellite.json"); spin(1.5)
    print("before", w.size(), w.minimumSizeHint())
    from PySide6.QtWidgets import QStackedWidget, QDockWidget, QToolBar
    def walk(x, depth=0):
        for st in x.findChildren(QStackedWidget):
            pass
    st = w.findChild(QWidget, "") 
    stack = [s for s in w.findChildren(QStackedWidget) if type(s).__name__=="AreaStack"][0]
    for i in range(stack.count()):
        p=stack.widget(i); m=p.minimumSizeHint(); print(" page", i, type(p).__name__, p.objectName(), m.width(), m.height())
        for sub in p.findChildren(QStackedWidget):
            for j in range(sub.count()):
                q=sub.widget(j); mm=q.minimumSizeHint()
                if mm.width()>780 or mm.height()>300: print("    sub", type(q).__name__, q.objectName(), mm.width(), mm.height())
    for d in w.findChildren(QDockWidget): print(" dock", d.objectName(), d.isVisible(), d.minimumSizeHint().width(), d.minimumSizeHint().height())
    for d in [w.menuBar(), w.statusBar()]+w.findChildren(QToolBar): print(" bar", type(d).__name__, d.isVisible(), d.minimumSizeHint().width(), d.minimumSizeHint().height())
    hdr=w.findChild(QWidget,"windowHeader"); print(" header", hdr.minimumSizeHint())
    return
    w.show_view(w.results_widget); w.on_run(); spin(1.5)
    print("running", w.size(), w.minimumSizeHint())
    def chain(top, depth=0):
        kids=[k for k in top.findChildren(QWidget, options=__import__('PySide6.QtCore',fromlist=['Qt']).Qt.FindChildOption.FindDirectChildrenOnly) if k.isVisible()]
        for k in kids:
            m=k.minimumSizeHint(); ms=k.minimumSize()
            h=max(m.height(), ms.height()); wd=max(m.width(), ms.width())
            if h>=300 or wd>=700:
                print("  "*depth, type(k).__name__, k.objectName(), "minHint", m.width(), m.height(), "min", ms.width(), ms.height())
                if depth<9: chain(k, depth+1)
    chain(w)
    e=time.time()+120
    while time.time()<e and not (w._run_worker is None or not w._busy_progress.isVisible()): spin(0.5)
    spin(1)
    w.show_view(w.results_widget.parent().parent() if False else w.mission_view_widget) if hasattr(w,'mission_view_widget') else None
    spin(2)
    print("3d", w.size(), w.minimumSizeHint()); chain(w)
    w._dirty=False; w.close()
if __name__=="__main__": main()
