"""Model editor interaction probe (review 2026-12)."""
from __future__ import annotations
import json, shutil, sys, tempfile, time
from pathlib import Path
import numpy as np


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QKeySequence
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QTabWidget, QMessageBox
    app = QApplication(sys.argv[:1])
    from spacemissionstudio.gui.theme import apply_theme
    apply_theme(app, "light")
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.model3d import model as m3d

    def spin(s):
        end = time.time() + s
        while time.time() < end:
            app.processEvents(); time.sleep(0.02)
    res = {}
    work = Path(tempfile.mkdtemp(prefix="me2-"))
    sc = load_scenario(TEMPLATES_DIR / "28_octagonal_bus_3d_model.json").spacecraft[0]
    ed = ModelEditorDialog(sc.model, sc.name, base_dir=work, devices=sc)
    ed.resize(1920, 1020); ed.show(); spin(4)
    # A. Equipment tab: does the part form survive?
    ed.parts_list.setCurrentRow(5); spin(1)
    tabs = ed.findChildren(QTabWidget)[0]
    name_box = ed.part_widgets["name"]
    res["A_name_geom_before"] = [name_box.isVisible(), name_box.width(), ed._form_area.horizontalScrollBar().maximum()]
    tabs.setCurrentIndex(2); spin(1.5)
    name_box = ed.part_widgets["name"]
    res["A_name_geom_equipment"] = [name_box.isVisible(), name_box.width(), name_box.mapTo(ed, name_box.rect().topLeft()).x(),
                                    ed._form_area.horizontalScrollBar().maximum(), ed._form_area.width(),
                                    ed._form_area.widget().minimumSizeHint().width()]
    ed.grab().save(str(out / "A_equipment_tab.png"))
    tabs.setCurrentIndex(0); spin(1)
    res["A_after_back"] = [ed._form_area.horizontalScrollBar().maximum(), ed._form_area.widget().width()]
    # B. Delete with no confirmation and no undo
    modal = []
    def watch():
        w = app.activeModalWidget()
        if w is not None:
            modal.append(type(w).__name__); w.close()
    t = QTimer(); t.timeout.connect(watch); t.start(100)
    n0 = len(ed._model.parts)
    ed.parts_list.setCurrentRow(0)  # the bus, 232 kg
    ed.delete_button.click(); spin(1.5)
    n1 = len(ed._model.parts)
    for seq in ("Ctrl+Z", "Ctrl+Shift+Z", "Ctrl+Y"):
        QTest.keySequence(ed, QKeySequence(seq)); spin(0.5)
    n2 = len(ed._model.parts)
    res["B_delete"] = {"parts_before": n0, "after_delete": n1, "after_ctrl_z": n2, "modal_seen": modal[:],
                       "mass_after_kg": float(ed.derived.mass_properties.mass_kg)}
    ed.grab().save(str(out / "B_after_delete_bus.png"))
    # Does the editor offer any shortcuts at all?
    from PySide6.QtGui import QShortcut, QAction
    res["B_shortcuts"] = [s.key().toString() for s in ed.findChildren(QShortcut)] + \
        [a.shortcut().toString() for a in ed.findChildren(QAction) if not a.shortcut().isEmpty()]
    ed.discard()

    # C. Rename to an existing name
    ed = ModelEditorDialog(sc.model, sc.name, base_dir=work, devices=sc); ed.resize(1600, 900); ed.show(); spin(3)
    ed.parts_list.setCurrentRow(1)
    box = ed.part_widgets["name"]; box.setText("bus"); box.editingFinished.emit(); spin(1)
    res["C_rename_dup"] = {"names": [p.name for p in ed._model.parts], "messages": ed.messages_text() if hasattr(ed, "messages_text") else None}
    ed.grab().save(str(out / "C_rename_duplicate.png"))
    modal.clear()
    ed.discard()

    # D. Import a large .obj and time it on the GUI thread
    path = work / "big.obj"
    k = 180
    lines = []
    # a closed, finely tessellated cube (6 faces * k*k quads * 2 triangles)
    vid = {}
    verts = []
    def v(p):
        key = tuple(np.round(p, 9))
        if key not in vid:
            vid[key] = len(verts) + 1; verts.append(key)
        return vid[key]
    faces = []
    g = np.linspace(-0.5, 0.5, k + 1)
    for axis in range(3):
        for sign in (-1, 1):
            for i in range(k):
                for j in range(k):
                    def P(a, b):
                        p = [0, 0, 0]; u, w = [(1, 2), (2, 0), (0, 1)][axis]
                        p[axis] = 0.5 * sign; p[u] = g[a]; p[w] = g[b]; return p
                    q = [v(P(i, j)), v(P(i + 1, j)), v(P(i + 1, j + 1)), v(P(i, j + 1))]
                    if sign < 0: q = q[::-1]
                    faces.append((q[0], q[1], q[2])); faces.append((q[0], q[2], q[3]))
    with open(path, "w") as f:
        f.write("o bigbox\n")
        f.writelines(f"v {a} {b} {c}\n" for a, b, c in verts)
        f.writelines(f"f {a} {b} {c}\n" for a, b, c in faces)
    res["D_obj"] = {"triangles": len(faces), "bytes": path.stat().st_size}
    ed = ModelEditorDialog(None, "sat-1", base_dir=work); ed.resize(1600, 900); ed.show(); spin(3)
    t0 = time.perf_counter(); ed.import_obj(path, units="m"); t1 = time.perf_counter()
    ed.recompute_now(); t2 = time.perf_counter()
    ed.part_widgets["mass_kg"].setValue(5.0); t3 = time.perf_counter(); ed.recompute_now(); t4 = time.perf_counter()
    res["D_times_s"] = {"import_obj": round(t1 - t0, 3), "first_recompute": round(t2 - t1, 3),
                        "recompute_after_mass_edit": round(t4 - t3, 3)}
    spin(3)
    res["D_messages"] = [str(x) for x in (ed.derived.errors + ed.derived.warnings)]
    ed.grab().save(str(out / "D_big_obj.png"))
    ed.discard()

    # E. Fresh mesh import: mass is zero
    ed = ModelEditorDialog(None, "sat-1", base_dir=work); ed.resize(1600, 900); ed.show(); spin(3)
    mesh = TEMPLATES_DIR.parent / "meshes" / "43_synthetic_camera.obj"
    names = ed.import_obj(mesh, units="mm"); ed.recompute_now(); spin(3)
    res["E_mesh_import"] = {"parts": names, "masses": [p.mass_kg for p in ed._model.parts],
                            "notes": [str(x) for x in (ed.derived.errors + ed.derived.warnings)]}
    ed.grab().save(str(out / "E_obj_import_mass_zero.png"))
    ed.discard()

    # F. Empty editor (new spacecraft)
    ed = ModelEditorDialog(None, "sat-1", base_dir=work); ed.resize(1280, 820); ed.show(); spin(3)
    ed.grab().save(str(out / "F_empty_editor.png"))
    ed.add_button.showMenu() if False else None
    ed.discard()
    json.dump(res, open(out / "report.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))

if __name__ == "__main__":
    main()
