"""Thermal UX probe, offscreen. Read-only on the repo: runs and settings go to temp folders."""
import json, sys, tempfile, time
from pathlib import Path


def main():
    from PySide6.QtCore import QSettings, Qt, QTimer
    from PySide6.QtWidgets import QApplication, QScrollArea, QAbstractScrollArea
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, "light")
    OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
    template = sys.argv[2] if len(sys.argv) > 2 else "33_microsat_thermal.json"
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

    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    w.resize(1440, 900); w.show(); spin(2.0)
    w.open_path(TEMPLATES_DIR / template); spin(3.0)
    shot(w, "01_opened")

    # Discoverability: the command palette for "thermal", the Analyses menu, the scenario tree.
    from spacemissionstudio.gui.command_palette import CommandPalette
    pal = CommandPalette(w.palette_entries(), w)
    pal.show(); spin(0.5); pal.search.setText("thermal"); spin(0.8)
    shot(pal, "02_palette_thermal")
    lst = [c for c in pal.findChildren(object) if hasattr(c, "count") and hasattr(c, "item")]
    for c in lst:
        try:
            print("palette rows:", [c.item(i).text() for i in range(c.count())])
        except Exception:
            pass
    pal.close(); spin(0.3)
    mb = w.menuBar()
    for act in mb.actions():
        if act.text().replace("&", "") == "Analyses":
            menu = act.menu(); menu.popup(w.mapToGlobal(w.rect().topLeft())); spin(0.6)
            shot(menu, "03_analyses_menu")
            print("Analyses menu:", [a.text() for a in menu.actions()])
            menu.close()
    ed = w.scenario_editor
    tree = ed.page_tree
    node = ed._show_node(ed._spacecraft_nodes, 0); spin(1.5)
    node.item.setExpanded(True); spin(0.5)
    print("tree:", [p for p, _ in tree.paths()])
    shot(w, "04_spacecraft_page")
    tree.show_section(node.item, "3D model"); spin(2.0)
    shot(w, "05_model_tab_top")
    form = node.form
    tg = form.thermal_group
    # where is the group on the page?
    sa = tg.parentWidget()
    while sa is not None and not isinstance(sa, QScrollArea):
        sa = sa.parentWidget()
    if sa is not None:
        print("model tab content height:", sa.widget().height(), "viewport:", sa.viewport().height(),
              "thermal group y:", tg.mapTo(sa.widget(), tg.rect().topLeft()).y())
        sa.ensureWidgetVisible(tg, 0, 0); spin(0.8)
    shot(w, "06_thermal_group_scrolled")
    for i in range(tg.tabs.count()):
        tg.tabs.setCurrentIndex(i); spin(0.6)
        if sa is not None:
            sa.ensureWidgetVisible(tg.tabs, 0, 0); spin(0.4)
        shot(w, f"07_editor_tab_{i}_{tg.tabs.tabText(i).replace(' ', '_')}")
    # table sizes
    for k, t in tg.tables.items():
        print("table", k, "rows", t.row_count())

    # Solve before a run
    w.show_view(w.thermal_widget); spin(1.5)
    shot(w, "08_run_thermal_before_run")
    # Run
    t0 = time.time()
    w.on_run(); spin(2.0)
    wait(lambda: w._run_worker is None or not w._busy_progress.isVisible(), 900)
    spin(3.0); print("run took", round(time.time() - t0), "s; view:", type(w.current_view()).__name__)
    shot(w, "09_after_run")
    w.show_view(w.thermal_widget); spin(1.5)
    shot(w, "10_thermal_ready")
    tw = w.thermal_widget
    t0 = time.time()
    tw.solve(); spin(1.0)
    wait(lambda: tw._worker is None, 900)
    print("solve took", round(time.time() - t0), "s; status:", tw.status_label.text())
    spin(4.0)
    for i in range(tw.tabs.count()):
        tw.tabs.setCurrentIndex(i); spin(3.0)
        shot(w, f"11_result_tab_{i}_{tw.tabs.tabText(i).replace(' ', '_')}")
    a = tw.analysis
    first = a.cases[0]
    print("cases:", [c.name for c in a.cases])
    try:
        hot = {n.name: round(n.max_c, 2) for n in first.summary}
    except Exception as exc:
        hot = repr(exc)
    print("first case summary:", str(hot)[:600])

    # Iterate: change a face absorptance in the editor, then solve again without re-running.
    show_ed = lambda: (tree.show_section(node.item, "3D model"), spin(1.0))
    show_ed()
    ft = tg.tables["faces"]
    cols = [c[0] for c in ft._columns] if hasattr(ft, "_columns") else None
    print("face columns:", cols)
    before = [ft.cell(r, 4) for r in range(min(ft.row_count(), 5))]
    print("absorptance before:", before)
    for r in range(ft.row_count()):
        ft.set_cell(r, 4, "0.95")
    spin(2.0)
    shot(w, "12_after_edit_editor")
    w.show_view(tw); spin(1.5)
    shot(w, "13_thermal_after_model_edit")
    print("stale banner visible:", getattr(w, "stale_results_banner", None) and w.stale_results_banner.isVisible())
    tw.solve(); spin(1.0); wait(lambda: tw._worker is None, 900); spin(2.0)
    a2 = tw.analysis
    try:
        hot2 = {n.name: round(n.max_c, 2) for n in a2.cases[0].summary}
    except Exception as exc:
        hot2 = repr(exc)
    print("after edit, resolve without run:", str(hot2)[:600])
    print("same result:", hot == hot2)
    shot(w, "14_resolved_after_edit")
    print("DONE")
    w.close(); spin(1.0)


if __name__ == "__main__":
    main()
