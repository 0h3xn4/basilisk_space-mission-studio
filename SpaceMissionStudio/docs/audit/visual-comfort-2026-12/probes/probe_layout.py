"""Visual comfort audit probe (2026-12, VC-*): screenshots of every page,
panel and dialog at one theme / UI scale / screen size, plus an automatic
check for clipped text, elided labels, overlapping siblings and widgets
that stick out of their parent.

Run (one combination per process, the scale comes from QT_SCALE_FACTOR as
Settings > UI scale sets it):

    QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1.5 python probe_layout.py OUT \
        --theme dark --screen 1920x1080 [--run]

The window is sized to the screen in logical pixels (screen / scale), as a
maximised window on that screen would be. Nothing is written to the user's
history or settings.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

EXAMPLE = "23_starter_complete_small_satellite.json"


def _slug(text: str) -> str:
    keep = "".join(c.lower() if c.isalnum() else "_" for c in text)
    while "__" in keep:
        keep = keep.replace("__", "_")
    return keep.strip("_")[:80]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--theme", default="light")
    parser.add_argument("--screen", default="1280x720")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--dialogs", action="store_true")
    parser.add_argument("--duration-days", type=float, default=None)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    scale = float(os.environ.get("QT_SCALE_FACTOR", "1"))
    sw, sh = (int(v) for v in args.screen.split("x"))
    lw, lh = round(sw / scale), round(sh / scale)

    from PySide6.QtCore import QRect, QSettings, Qt
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QDialog, QHeaderView,
                                   QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QStackedLayout,
                                   QTabBar, QTabWidget, QToolButton, QWidget, QAbstractScrollArea)

    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging

    apply_theme(app, args.theme)
    configure_logging(log_dir=Path(tempfile.mkdtemp(prefix="vc-logs-")))
    runs = Path(tempfile.mkdtemp(prefix="vc-runs-"))
    run_store.default_root = lambda: runs
    from spacemissionstudio.gui import recent_files, results_widget

    ini = str(Path(tempfile.mkdtemp(prefix="vc-settings-")) / "settings.ini")
    recent_files._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    results_widget._settings = lambda: QSettings(ini.replace("settings", "layout"), QSettings.Format.IniFormat)
    try:
        from spacemissionstudio.gui import export_log

        export_log._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    except ImportError:
        pass
    from spacemissionstudio.gui.main_window import MainWindow

    def spin(s: float) -> None:
        end = time.time() + s
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def wait(done, limit_s: float) -> bool:
        end = time.time() + limit_s
        while time.time() < end:
            app.processEvents()
            time.sleep(0.05)
            if done():
                spin(1.0)
                return True
        return False

    # ---------------------------------------------------------------- checks
    def path_of(w: QWidget) -> str:
        parts = []
        cur = w
        for _ in range(6):
            if cur is None:
                break
            name = cur.objectName() or ""
            parts.append(type(cur).__name__ + (f"#{name}" if name and not name.startswith("qt_") else ""))
            cur = cur.parentWidget()
        return " < ".join(parts)

    def visible_rect(w: QWidget) -> QRect:
        """The part of w not clipped by its ancestors, in window coords."""
        r = QRect(w.mapTo(w.window(), w.rect().topLeft()), w.size())
        cur = w.parentWidget()
        while cur is not None and not cur.isWindow():
            pr = QRect(cur.mapTo(cur.window(), cur.rect().topLeft()), cur.size())
            r = r.intersected(pr)
            cur = cur.parentWidget()
        return r

    def w_is_rich(text: str) -> bool:
        return bool(re.search(r"<[a-zA-Z/!][^>]*>", text))

    def plain(text: str) -> str:
        if w_is_rich(text):
            doc = QTextDocument()
            doc.setHtml(text)
            return doc.toPlainText()
        return text

    def check(root: QWidget) -> list[dict]:
        issues: list[dict] = []

        def add(kind, w, detail, need=None, have=None):
            vr = visible_rect(w)
            if vr.isEmpty() or not vr.intersects(QRect(0, 0, w.window().width(), w.window().height())):
                return  # scrolled out of view, not a cut-off
            issues.append({"kind": kind, "class": type(w).__name__, "path": path_of(w),
                           "text": detail[:160], "need": need, "have": have,
                           "rect": [vr.x(), vr.y(), vr.width(), vr.height()]})

        for w in root.findChildren(QWidget):
            if not w.isVisibleTo(root) or not w.isVisible() or w.width() <= 0:
                continue
            fm = w.fontMetrics()
            if isinstance(w, QLabel) and w.text() and w.pixmap().isNull():
                text = plain(w.text())
                if not text.strip():
                    continue
                cr = w.contentsRect()
                avail = cr.width() - 2 * max(w.margin(), 0) - max(w.indent(), 0)
                if not w.wordWrap():
                    need = max(fm.horizontalAdvance(line) for line in text.splitlines() or [text])
                    if need > avail + 2:
                        add("label_clipped_h", w, text, need, avail)
                    lines = max(1, len(text.splitlines()))
                    if fm.height() * lines > cr.height() + 3:
                        add("label_clipped_v", w, text, fm.height() * lines, cr.height())
                else:
                    hfw = w.heightForWidth(w.width())
                    if hfw > w.height() + 3:
                        add("label_clipped_v", w, text, hfw, w.height())
                    longest = max((fm.horizontalAdvance(word) for word in re.split(r"\s+", text) if word), default=0)
                    if longest > avail + 2:
                        add("label_word_clipped", w, text, longest, avail)
                if "…" in w.text() or w.text().endswith("..."):
                    if not w.text().rstrip().endswith(("...", "…")) or len(text) < 400:
                        pass
            elif isinstance(w, (QPushButton, QToolButton, QCheckBox, QRadioButton)):
                text = w.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
                if not text:
                    continue
                if isinstance(w, QToolButton) and w.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
                    continue
                hint = w.sizeHint()
                if hint.width() > w.width() + 2:
                    add("button_clipped_h", w, text, hint.width(), w.width())
                if fm.height() > w.height() + 1:
                    add("button_clipped_v", w, text, fm.height(), w.height())
            elif isinstance(w, QTabBar):
                for i in range(w.count()):
                    if not w.isTabVisible(i):
                        continue
                    rect = w.tabRect(i)
                    hint = w.tabSizeHint(i)
                    horizontal = w.shape() in (QTabBar.Shape.RoundedNorth, QTabBar.Shape.RoundedSouth,
                                               QTabBar.Shape.TriangularNorth, QTabBar.Shape.TriangularSouth)
                    if horizontal and rect.width() + 2 < hint.width():
                        add("tab_elided", w, w.tabText(i), hint.width(), rect.width())
                    if rect.right() > w.width() and horizontal:
                        add("tab_offscreen", w, w.tabText(i), rect.right(), w.width())
            elif isinstance(w, QComboBox):
                text = w.currentText()
                if text:
                    need = fm.horizontalAdvance(text) + 32
                    if need > w.width() + 2:
                        add("combo_clipped", w, text, need, w.width())
            elif isinstance(w, QLineEdit):
                text = w.text()
                if text and not w.hasFocus():
                    need = fm.horizontalAdvance(text) + 16
                    if need > w.width() + 2:
                        add("field_text_hidden", w, text, need, w.width())
            elif isinstance(w, QHeaderView):
                model = w.model()
                if model is None:
                    continue
                orient = w.orientation()
                for i in range(w.count()):
                    if w.isSectionHidden(i):
                        continue
                    text = model.headerData(i, orient, Qt.ItemDataRole.DisplayRole)
                    if not text:
                        continue
                    text = str(text)
                    size = w.sectionSize(i)
                    if orient == Qt.Orientation.Horizontal:
                        need = max(fm.horizontalAdvance(t) for t in text.splitlines()) + 16
                        pos = w.sectionViewportPosition(i)
                        if pos > w.width() or pos + size < 0:
                            continue
                        if need > size + 2:
                            add("header_clipped", w, text, need, size)
            # Overlaps between visible siblings (not in a stacked layout).
        for parent in [root] + root.findChildren(QWidget):
            if not parent.isVisible():
                continue
            lay = parent.layout()
            if isinstance(lay, QStackedLayout) or type(parent).__name__ == 'QDockWidget':
                continue
            kids = [k for k in parent.children() if isinstance(k, QWidget) and k.isVisible() and not k.isWindow()
                    and k.property("role") != "toast" and k.width() > 2 and k.height() > 2
                    and not isinstance(k, QAbstractScrollArea.__mro__[0]) or False]
            kids = [k for k in parent.children() if isinstance(k, QWidget) and k.isVisible() and not k.isWindow()
                    and k.property("role") != "toast" and k.width() > 2 and k.height() > 2]
            if isinstance(parent, QAbstractScrollArea) or parent.objectName() in ("qt_scrollarea_viewport",):
                pass
            for i in range(len(kids)):
                for j in range(i + 1, len(kids)):
                    a, b = kids[i], kids[j]
                    inter = a.geometry().intersected(b.geometry())
                    if inter.width() > 3 and inter.height() > 3:
                        names = {type(a).__name__, type(b).__name__}
                        # Qt's own scroll area internals overlap by design.
                        if any(n.startswith("Q") and n in ("QScrollBar", "QWidget") for n in names) and \
                                (a.objectName().startswith("qt_") or b.objectName().startswith("qt_")):
                            continue
                        if "QScrollBar" in names or "QSizeGrip" in names or "QFocusFrame" in names \
                                or "QRubberBand" in names:
                            continue
                        ta = getattr(a, "text", lambda: "")() if hasattr(a, "text") else ""
                        tb = getattr(b, "text", lambda: "")() if hasattr(b, "text") else ""
                        add("overlap", a, f"{type(a).__name__}[{str(ta)[:40]}] x {type(b).__name__}[{str(tb)[:40]}] "
                            f"in {path_of(parent)}", inter.width() * inter.height(), None)
        return issues

    # ------------------------------------------------------------- capture
    report: dict = {"theme": args.theme, "scale": scale, "screen": [sw, sh], "logical": [lw, lh], "shots": []}
    counter = [0]

    def shot(widget: QWidget, name: str) -> None:
        counter[0] += 1
        file = f"{counter[0]:03d}_{_slug(name)}.png"
        widget.grab().save(str(out / file))
        issues = check(widget)
        from PySide6.QtWidgets import QDockWidget
        docks = {d.objectName(): [d.width(), d.height()] for d in widget.findChildren(QDockWidget) if d.isVisible()}
        report["shots"].append({"file": file, "name": name, "size": [widget.width(), widget.height()], "docks": docks,
                                "issues": issues})

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window.resize(lw, lh)
    window.show()
    spin(2.0)
    report["window_actual"] = [window.width(), window.height()]
    scr = app.primaryScreen()
    report["screen_logical"] = [scr.availableGeometry().width(), scr.availableGeometry().height()]
    report["window_min"] = [window.minimumSizeHint().width(), window.minimumSizeHint().height()]
    shot(window, "home")

    def workspace(prefix: str) -> None:
        tree = window.scenario_editor.page_tree
        for p, item in tree.paths():
            window.show_view(window.scenario_editor)
            tree.tree.setCurrentItem(item)
            spin(0.7)
            shot(window, f"{prefix}_scenario_{p}")
        tabs_of = {"run": window.run_views, "results": window.results_views}
        if hasattr(window, "reports_views"):
            tabs_of["reports"] = window.reports_views
        for area in window.shell.page_areas():
            if area.id == "scenario":
                continue
            tabs = tabs_of.get(area.id)
            if tabs is not None:
                for sub in range(tabs.count()):
                    window.show_view(tabs.widget(sub))
                    spin(1.3)
                    shot(window, f"{prefix}_{area.label}_{tabs.tabText(sub)}")
            else:
                window.shell.show_area(area.id)
                spin(1.0)
                shot(window, f"{prefix}_{area.label}")
        for dock in window._docks():
            window.show_view(dock.widget())
            spin(0.7)
            shot(window, f"{prefix}_panel_{dock.windowTitle().split(' (')[0]}")

    example = TEMPLATES_DIR / EXAMPLE
    if args.duration_days is not None:
        data = json.loads(example.read_text(encoding="utf-8"))
        data["sim_settings"]["duration_days"] = args.duration_days
        example = Path(tempfile.mkdtemp(prefix="vc-ex-")) / EXAMPLE
        example.write_text(json.dumps(data, indent=2), encoding="utf-8")
    window.open_path(example)
    spin(2.0)
    if args.run:
        t0 = time.time()
        window.show_view(window.results_widget)
        window.on_run()
        spin(2.0)
        shot(window, "run_in_progress")
        wait(lambda: window._run_worker is None or not window._busy_progress.isVisible(), 900.0)
        report["run_s"] = time.time() - t0
        spin(2.0)
        workspace("after_run")
    else:
        workspace("before_run")

    if args.dialogs:
        from spacemissionstudio.gui.command_palette import CommandPalette
        from spacemissionstudio.gui.constellation_dialog import WalkerConstellationDialog
        from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog
        from spacemissionstudio.gui.help_dialog import ManualDialog
        from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog
        from spacemissionstudio.gui.phasing_formation_dialog import PhasingFormationDialog
        from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
        from spacemissionstudio.gui.roe_formation_dialog import RoeFormationDialog
        from spacemissionstudio.gui.sil_dialog import SilRunDialog
        from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
        from spacemissionstudio.gui.spacecraft_template_dialog import SpacecraftTemplateDialog
        from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog
        from spacemissionstudio.schema import load_scenario

        scenario = load_scenario(TEMPLATES_DIR / EXAMPLE)
        sc = scenario.spacecraft[0]
        names = [s.name for s in scenario.spacecraft]

        def dshot(dialog, name):
            # A dialog opens at its own size hint, capped to the screen.
            hint = dialog.sizeHint()
            dialog.show()
            spin(1.0)
            report.setdefault("dialog_sizes", {})[name] = {"hint": [hint.width(), hint.height()],
                                                           "min": [dialog.minimumSizeHint().width(),
                                                                   dialog.minimumSizeHint().height()],
                                                           "actual": [dialog.width(), dialog.height()]}
            shot(dialog, name)
            tabs = dialog.findChildren(QTabWidget)
            if tabs:
                t = tabs[0]
                for i in range(1, t.count()):
                    t.setCurrentIndex(i)
                    spin(0.6)
                    shot(dialog, f"{name}_{t.tabText(i)}")
            dialog.close()
            dialog.deleteLater()
            spin(0.2)

        for make, name in [
            (lambda: PropagationSetupDialog(scenario.gravity, scenario.sim_settings, scenario.space_weather,
                                            parent=window), "dialog_propagation_setup"),
            (lambda: SpacecraftEditorDialog(config=sc, parent=window, simulation_mode=scenario.simulation_mode),
             "dialog_spacecraft"),
            (lambda: GroundStationEditorDialog(scenario.ground_stations[0], parent=window), "dialog_ground_station"),
            (lambda: _DispersionEditorDialog(names, parent=window), "dialog_dispersion"),
            (lambda: SpacecraftTemplateDialog(window), "dialog_spacecraft_preset"),
            (lambda: WalkerConstellationDialog(list(names), parent=window), "dialog_walker"),
            (lambda: PhasingFormationDialog(names, parent=window, spacecraft=scenario.spacecraft), "dialog_phasing"),
            (lambda: RoeFormationDialog(names, parent=window, spacecraft=scenario.spacecraft), "dialog_roe"),
            (lambda: SilRunDialog(sc.name, parent=window), "dialog_sil_run"),
            (lambda: StartupFetchDialog(window), "dialog_startup_fetch"),
            (lambda: CommandPalette(window.palette_entries(), window), "dialog_command_palette"),
            (lambda: ManualDialog(window), "dialog_user_manual"),
        ]:
            try:
                dshot(make(), name)
            except Exception as exc:  # noqa: BLE001 - keep probing the rest
                report.setdefault("errors", []).append(f"{name}: {exc!r}")

    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    window._dirty = False
    window.close()
    print(f"{counter[0]} shots, {sum(len(s['issues']) for s in report['shots'])} issues -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
