"""FSW/SIL/FIL UX probe, offscreen. Read-only on the repo: runs, settings and exports go to temp folders."""
import json, shutil, subprocess, sys, tempfile, time
from pathlib import Path


def main():
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.gui.theme import apply_theme
    from spacemissionstudio.logging_setup import configure_logging
    apply_theme(app, sys.argv[3] if len(sys.argv) > 3 else "light")
    OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
    W, H = (int(v) for v in sys.argv[2].split("x"))
    configure_logging(log_dir=Path(tempfile.mkdtemp(prefix="fsw-logs-")))
    runs = Path(tempfile.mkdtemp(prefix="fsw-runs-"))
    run_store.default_root = lambda: runs
    from spacemissionstudio.gui import recent_files, results_widget, export_log
    ini = str(Path(tempfile.mkdtemp(prefix="fsw-set-")) / "s.ini")
    recent_files._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
    results_widget._settings = lambda: QSettings(ini + ".layout", QSettings.Format.IniFormat)
    export_log._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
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

    work = Path(tempfile.mkdtemp(prefix="fsw-work-"))
    scen = work / "t06.json"
    shutil.copy("/tmp/fsw/t06.json", scen)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window.resize(W, H); window.show(); spin(2.0)
    window.open_path(scen); spin(2.5)
    fsw = window.flight_software_widget

    # 1. Where is it? Menus and palette entries that mention flight software / SIL / firmware.
    for menu_action in window.menuBar().actions():
        menu = menu_action.menu()
        if menu is None:
            continue
        for a in menu.actions():
            t = a.text().replace("&", "")
            if any(k in t.lower() for k in ("flight", "sil", "firmware", "fsw", "export")):
                print("MENU", menu_action.text().replace("&", ""), "->", t, a.shortcut().toString())
    for e in window.palette_entries():
        t = " ".join(str(getattr(e, f, "")) for f in ("title", "label", "text", "name") if hasattr(e, f))
        if any(k in t.lower() for k in ("flight", "sil", "firmware", "fsw", "compiler")):
            print("PALETTE", t)
    from spacemissionstudio.gui.command_palette import CommandPalette
    for q in ("flight", "SIL", "firmware"):
        pal = CommandPalette(window.palette_entries(), window)
        pal.show(); pal.search.setText(q); spin(0.6)
        print(f"PALETTE[{q}] rows:", [pal.list.item(i).text() for i in range(pal.list.count())][:12])
        shot(pal, f"palette_{q.lower()}")
        pal.close()

    # 2. Flight Software page before export.
    window.show_view(fsw); spin(1.5)
    shot(window, "01_fsw_page_before_export")

    # 3. Export from the card.
    exp = work / "fsw_sat-1"
    fsw.choose_folder = lambda name: exp
    fsw.card("sat-1").export_button.click(); spin(0.5)
    shot(window, "02_fsw_exporting")
    wait(lambda: fsw._busy is None, 120)
    shot(window, "03_fsw_after_export")
    print("CARD detail:", fsw.card("sat-1").detail.text(), "| badge:", fsw.card("sat-1").badge.text())

    # 4. SIL mode before the program is built.
    window.set_run_mode("sil"); window.show_view(window.run_page); spin(1.5)
    shot(window, "04_run_sil_not_built")
    window.on_run(); spin(1.5)
    shot(window, "05_run_sil_refused_not_built")
    print("STATUS:", window.statusBar().currentMessage())

    # build outside the app, as the user must
    t0 = time.time()
    subprocess.run(["cmake", "-S", str(exp), "-B", str(exp / "build")], check=True, capture_output=True)
    subprocess.run(["cmake", "--build", str(exp / "build"), "-j4"], check=True, capture_output=True)
    print(f"BUILD outside the app: {time.time() - t0:.1f} s")
    # The form looks for the program when it is built: does it notice the new build?
    window.show_view(fsw); spin(0.5); window.show_view(window.run_page); spin(1.5)
    form = window.run_page.sil_form
    print("FORM path after build (no rebuild of form):", repr(form.path_edit.text()))
    shot(window, "06_run_sil_after_build")
    # Re-select to rebuild the form
    window.run_page._build_sil_form("sat-1"); spin(1.0)
    form = window.run_page.sil_form
    print("FORM path after rebuild:", repr(form.path_edit.text()))
    shot(window, "07_run_sil_form_found")
    form.consent_check.setChecked(True); spin(0.3)
    shot(window, "08_run_sil_trusted")

    def run_sil(tag, binary=None, cancel_after=None):
        f = window.run_page.sil_form
        if binary:
            f.path_edit.setText(str(binary)); spin(0.3)
            f.consent_check.setChecked(True); spin(0.3)
        window.on_run(); spin(3.0)
        shot(window, f"{tag}_running")
        if cancel_after:
            spin(cancel_after); window.on_cancel() if hasattr(window, "on_cancel") else None
        wait(lambda: window._run_worker is None or not window._run_worker.isRunning(), 900)
        spin(3.0)
        print(f"{tag} view after run:", type(window.current_view()).__name__, "| status:", window.statusBar().currentMessage())
        shot(window, f"{tag}_after")
        window.show_view(fsw); spin(2.0)
        shot(window, f"{tag}_fsw_page")
        cmp = fsw.comparison
        print(f"{tag} comparison title:", cmp.title_label.text(), "| status:", cmp.status_label.text()[:300])
        for i in range(1, cmp.views.count()):
            cmp.views.setCurrentIndex(i); spin(3.0)
            shot(window, f"{tag}_fsw_tab{i}_{cmp.views.tabText(i).replace(' ', '_')}")
        cmp.views.setCurrentIndex(0); spin(0.5)
        window.show_view(window.run_page); spin(1.0)
        print(f"{tag} trust tick still on:", window.run_page.sil_form.consent_check.isChecked())

    run_sil("10_sil_fsw_host")
    run_sil("20_sil_own_controller", "/tmp/fsw/b3/fsw_adapter_host")
    run_sil("30_sil_crash", "/tmp/fsw/b1/fsw_adapter_host")
    run_sil("40_sil_template", str(exp / "build" / "fsw_adapter_host"))

    # 5. Edit a gain: stale export.
    window.show_view(fsw); spin(1.0)
    print("Results views:", [window.results_views.tabText(i) for i in range(window.results_views.count())])

    # 6. Settings > Firmware
    sp = window.settings_page
    window.show_view(sp); spin(1.0); sp.show_section("firmware"); spin(1.0)
    shot(window, "50_settings_firmware")
    sp._on_compiler_search(); wait(lambda: sp._compiler_search is None, 120)
    sp.show_section("firmware"); spin(1.0)
    shot(window, "51_settings_firmware_found")
    print("DONE")
    window.close(); spin(1.0)


if __name__ == "__main__":
    main()
