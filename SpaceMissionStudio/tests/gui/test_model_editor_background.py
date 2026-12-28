#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""Review slice S8 (ME-10): a detailed model is read, derived, drawn,
checked and measured in workers, so the editor keeps answering; small
models still work out at once, as before."""

import threading
import time

import pytest

from spacemissionstudio.model3d import shapes
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

pytestmark = pytest.mark.requires_gui


def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="mast", shape="box", dimensions_m={"x": 0.1, "y": 0.1, "z": 1.0},
                        position_b_m=[0.0, 0.0, 1.5], mass_kg=2.0)])


def _editor(qtbot, model=None):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(model if model is not None else _model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    return dialog


def _write_obj(path, size=1.0) -> None:
    mesh = shapes.mesh("box", {"x": size, "y": size, "z": size})
    path.write_text("o block\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in mesh.vertices)
                    + "".join(f"f {a + 1} {b + 1} {c + 1}\n" for a, b, c in mesh.triangles))


# -- the worker ---------------------------------------------------------------------------------------------


def test_the_worker_gives_only_the_newest_result(qtbot):
    """Jobs asked for while one runs: the waiting one is replaced, and only
    the newest result arrives."""
    from spacemissionstudio.gui.model_worker import SerialWorker

    worker = SerialWorker()
    results = []
    worker.finished.connect(lambda result, error: results.append((result, error)))
    gate = threading.Event()
    worker.request(lambda: gate.wait(5) and "first")
    worker.request(lambda: "second")  # waits, then is replaced
    worker.request(lambda: "third")
    assert worker.busy
    gate.set()
    qtbot.waitUntil(lambda: not worker.busy, timeout=5000)
    assert results == [("third", "")]


def test_a_cancelled_job_gives_nothing_and_a_failing_one_says_why(qtbot):
    """A cancelled job's result never arrives; a job that raises arrives as
    None with the error's text."""
    from spacemissionstudio.gui.model_worker import SerialWorker

    worker = SerialWorker()
    results = []
    worker.finished.connect(lambda result, error: results.append((result, error)))
    worker.request(lambda: time.sleep(0.05) or "late")
    worker.cancel()
    assert not worker.busy
    worker.wait()
    qtbot.wait(50)
    assert results == []
    worker.request(lambda: 1 / 0)
    qtbot.waitUntil(lambda: results != [], timeout=5000)
    assert results == [(None, "ZeroDivisionError: division by zero")]


class _Marker:
    """Records on which thread it is let go (``__del__``)."""

    def __init__(self, deaths: list) -> None:
        self._deaths = deaths

    def __del__(self) -> None:
        self._deaths.append(threading.current_thread() is threading.main_thread())


def test_deleting_the_owner_does_not_wait_for_its_running_job(qtbot):
    """K44-15: the owner of a worker (a 3D model editor) closed while a long
    job runs (a CAD file read) is deleted at once. Its pool waited for the
    job on the GUI thread before, and the window froze until the read
    ended. The job ends later, unseen."""
    from shiboken6 import delete

    from spacemissionstudio.gui import model_worker
    from PySide6.QtCore import QObject

    owner = QObject()
    worker = model_worker.SerialWorker(owner)
    results = []
    worker.finished.connect(lambda result, error: results.append(result))
    started, gate = threading.Event(), threading.Event()
    worker.request(lambda: started.set() or gate.wait(3) and "late")
    assert started.wait(5)
    start = time.perf_counter()
    delete(owner)
    waited = time.perf_counter() - start
    gate.set()
    assert waited < 0.5, f"deleting the owner waited {waited:.2f} s for its job"
    qtbot.waitUntil(lambda: model_worker.jobs_running() == 0, timeout=5000)
    qtbot.wait(50)
    assert results == []


def test_a_job_and_its_result_are_let_go_on_the_gui_thread(qtbot):
    """K44-15 keeps K-44's rule: what a job refers to and what it returns
    are let go on the GUI thread, also when the owner went while the job
    ran. A widget that only a job still held was so never freed in a
    worker thread. Before, the pool let the job go in its thread."""
    from shiboken6 import delete

    from spacemissionstudio.gui import model_worker
    from PySide6.QtCore import QObject

    deaths: list = []
    for owner_goes in (False, True):
        owner = QObject()
        worker = model_worker.SerialWorker(owner)
        held, gate = _Marker(deaths), threading.Event()

        def job(held=held, gate=gate):
            gate.wait(3)
            return _Marker(deaths) if held else None

        worker.request(job)
        del held, job
        if owner_goes:
            delete(owner)
        gate.set()
        count = 2 if not owner_goes else 4  # the job's marker and the result's, each round
        qtbot.waitUntil(lambda count=count: len(deaths) >= count, timeout=5000)
        if not owner_goes:
            delete(owner)
    assert deaths == [True] * 4, deaths


def test_closing_the_editor_during_an_import_does_not_wait_for_the_read(qtbot, tmp_path, monkeypatch):
    """K44-15: the 3D model editor closed while a file is read goes at once
    (the window does not freeze until the read ends), and the read's result
    is dropped: nothing is reported."""
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from shiboken6 import isValid

    from spacemissionstudio.gui import model_editor_dialog, model_worker
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    path = tmp_path / "part.obj"
    _write_obj(path)
    started, gate = threading.Event(), threading.Event()
    real = model_editor_dialog.mesh_files.read_mesh
    monkeypatch.setattr(model_editor_dialog.mesh_files, "read_mesh",
                        lambda *a, **k: started.set() or gate.wait(3) and real(*a, **k))
    said = []
    monkeypatch.setattr(model_editor_dialog, "report", lambda parent, text, **kw: said.append(text))
    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)  # as the spacecraft editors open it
    dialog.show()
    dialog.start_import(str(path))
    assert started.wait(5)
    dialog.reject()  # nothing edited: closes without asking
    start = time.perf_counter()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    waited = time.perf_counter() - start
    gate.set()
    assert not isValid(dialog)
    assert waited < 0.5, f"closing the editor waited {waited:.2f} s for the read"
    qtbot.waitUntil(lambda: model_worker.jobs_running() == 0, timeout=5000)
    qtbot.wait(50)
    assert said == []


# -- deriving ----------------------------------------------------------------------------------------------


def test_a_small_model_still_works_out_at_once(qtbot):
    """A small model is derived on the spot, as before the worker."""
    dialog = _editor(qtbot)
    dialog._model.parts[1].mass_kg = 4.0
    dialog._recompute_soon()
    assert not dialog._deriver.busy and dialog.derived.computed.mass_kg == pytest.approx(104.0)


def test_a_slow_model_is_derived_in_the_worker_and_the_window_answers(qtbot, monkeypatch):
    """ME-10: with a derive that takes 0.4 s, the edit returns at once,
    the top row says the model is updating, and the result arrives."""
    from spacemissionstudio.gui import model_editor_dialog

    dialog = _editor(qtbot)
    real = model3d.derive

    def slow(*args, **kwargs):
        time.sleep(0.4)
        return real(*args, **kwargs)

    monkeypatch.setattr(model_editor_dialog.model3d, "derive", slow)
    monkeypatch.setattr(model_editor_dialog, "_BACKGROUND_DERIVE_S", -1.0)  # every model counts as slow
    dialog._model.parts[1].mass_kg = 4.0
    start = time.perf_counter()
    dialog._recompute_soon()
    assert time.perf_counter() - start < 0.2
    assert dialog._deriver.busy and dialog.busy_label.isVisibleTo(dialog)
    assert dialog.busy_label.text() == "Updating the model…"
    assert dialog.derived.computed.mass_kg == pytest.approx(102.0)  # the old result until the new one comes
    qtbot.waitUntil(lambda: not dialog._deriver.busy, timeout=5000)
    assert dialog.derived.computed.mass_kg == pytest.approx(104.0)
    assert dialog.header_values["mass"].text() == "104 kg"
    assert not dialog.busy_label.isVisibleTo(dialog)


def test_a_result_older_than_a_derive_done_meanwhile_is_dropped(qtbot, monkeypatch):
    """OK derives at once (recompute_now): a slower worker result that
    started before must not overwrite it."""
    from spacemissionstudio.gui import model_editor_dialog

    dialog = _editor(qtbot)
    gate = threading.Event()
    real = model3d.derive
    in_worker = []

    def gated(*args, **kwargs):
        if threading.current_thread() is not threading.main_thread():
            in_worker.append(True)
            gate.wait(5)
        return real(*args, **kwargs)

    monkeypatch.setattr(model_editor_dialog.model3d, "derive", gated)
    monkeypatch.setattr(model_editor_dialog, "_BACKGROUND_DERIVE_S", -1.0)
    dialog._model.parts[1].mass_kg = 4.0
    dialog._recompute_soon()
    qtbot.waitUntil(lambda: bool(in_worker), timeout=5000)
    dialog._model.parts[1].mass_kg = 8.0
    dialog.recompute_now()
    assert dialog.derived.computed.mass_kg == pytest.approx(108.0)
    gate.set()
    dialog._deriver.wait()
    qtbot.wait(50)
    assert dialog.derived.computed.mass_kg == pytest.approx(108.0)


def test_a_large_mesh_file_opens_without_waiting_for_its_derive(qtbot, monkeypatch, tmp_path):
    """A model with a large mesh file is derived in the worker when the
    editor opens."""
    from spacemissionstudio.gui import model_editor_dialog
    from spacemissionstudio.schema.scenario import ModelMeshConfig

    path = tmp_path / "big.obj"
    _write_obj(path)
    monkeypatch.setattr(model_editor_dialog, "_BACKGROUND_FILE_BYTES", 10)  # this file counts as large
    model = SpacecraftModelConfig(meshes=[ModelMeshConfig(path=str(path))], parts=[
        ModelPartConfig(name="block", shape="mesh", mesh_index=0, mesh_group="block", mass_kg=3.0)])
    dialog = _editor(qtbot, model)
    qtbot.waitUntil(lambda: not dialog._deriver.busy, timeout=5000)
    assert dialog.derived.computed.mass_kg == pytest.approx(3.0)


# -- importing ---------------------------------------------------------------------------------------------


def test_an_import_is_read_in_the_worker(qtbot, tmp_path):
    """ME-10: Import reads the file in the worker, then adds its groups as
    parts."""
    path = tmp_path / "part.obj"
    _write_obj(path, 0.5)
    dialog = _editor(qtbot)
    dialog.start_import(str(path))
    assert not dialog.import_button.isEnabled() or not dialog._reader.busy
    qtbot.waitUntil(lambda: not dialog._reader.busy, timeout=5000)
    assert [p.name for p in dialog._model.parts] == ["bus", "mast", "block"]
    assert dialog.import_button.isEnabled() and not dialog.cancel_import_button.isVisibleTo(dialog)
    dialog.recompute_now()
    assert next(p for p in dialog.derived.parts if p.name == "block").mesh is not None


def test_a_cancelled_import_adds_nothing(qtbot, tmp_path, monkeypatch):
    """ME-10: Cancel while the file is read adds nothing, and Import is back
    at once."""
    from spacemissionstudio.gui import model_editor_dialog

    path = tmp_path / "part.obj"
    _write_obj(path)
    gate = threading.Event()
    real = model_editor_dialog.obj_io.read_obj
    monkeypatch.setattr(model_editor_dialog.obj_io, "read_obj", lambda *a, **k: gate.wait(5) and real(*a, **k))
    dialog = _editor(qtbot)
    dialog.start_import(str(path))
    assert dialog.busy_label.text() == "Reading part.obj…"
    assert dialog.cancel_import_button.isVisibleTo(dialog) and not dialog.import_button.isEnabled()
    dialog.cancel_import_button.click()
    assert dialog.import_button.isEnabled() and not dialog.busy_label.isVisibleTo(dialog)
    gate.set()
    dialog._reader.wait()
    qtbot.wait(50)
    assert [p.name for p in dialog._model.parts] == ["bus", "mast"]


def test_a_file_that_cannot_be_read_is_said(qtbot, tmp_path, monkeypatch):
    """A file that cannot be read is said in a message, as before, and
    nothing is added."""
    from spacemissionstudio.gui import model_editor_dialog

    said = []
    monkeypatch.setattr(model_editor_dialog, "report", lambda parent, text, **kw: said.append(text))
    dialog = _editor(qtbot)
    dialog.start_import(str(tmp_path / "missing.obj"))
    qtbot.waitUntil(lambda: not dialog._reader.busy, timeout=5000)
    assert len(said) == 1 and said[0].startswith(f"Could not import {tmp_path / 'missing.obj'}: ")
    assert [p.name for p in dialog._model.parts] == ["bus", "mast"]


# -- drawing, checking, measuring -----------------------------------------------------------------------------


def test_a_detailed_model_is_drawn_from_the_worker(qtbot, monkeypatch):
    """Above BACKGROUND_TRIANGLES the view's figure is built in the worker
    and shown when ready."""
    from spacemissionstudio.gui import model_view_widget

    dialog = _editor(qtbot)
    before = dialog.view.figure
    monkeypatch.setattr(model_view_widget, "BACKGROUND_TRIANGLES", 0)
    dialog.view.show_model(dialog.shown, "mast")
    assert dialog.view.drawing and dialog.view.figure is before
    qtbot.waitUntil(lambda: not dialog.view.drawing, timeout=10000)
    assert dialog.view.figure is not before
    assert [t.name for t in dialog.view.figure.data][:2] == ["bus", "mast"]


def test_a_model_of_many_parts_is_checked_in_a_worker_and_written_as_the_figure(qtbot):
    """240 parts have few triangles, but comparing each with its neighbours
    took 0.3 s, and Plotly's objects made each click take as long. The page
    gets the numbers that the figure would have given."""
    import base64
    import json

    import numpy as np

    from spacemissionstudio.gui import model_view_widget

    def plain(value):
        if isinstance(value, dict) and "bdata" in value:
            return np.frombuffer(base64.b64decode(value["bdata"]), dtype=value["dtype"]).tolist()
        if isinstance(value, dict):
            return {key: plain(v) for key, v in value.items()}
        return [plain(v) for v in value] if isinstance(value, list) else value

    model = SpacecraftModelConfig(parts=[
        ModelPartConfig(name=f"unit {k}", shape="box", dimensions_m={"x": 0.1, "y": 0.1, "z": 0.1},
                        position_b_m=[0.05 * k, 0.0, 0.0], mass_kg=1.0) for k in range(41)])
    dialog = _editor(qtbot, model)
    tab = dialog.check_tab
    tab.show_model(dialog.derived, None, model.parts)
    assert tab.busy
    qtbot.waitUntil(lambda: not tab.busy, timeout=10000)
    assert any("overlap" in warning for warning in tab.warnings)

    spec = model_view_widget.model_spec(dialog.derived, "unit 3")
    assert plain(json.loads(model_view_widget._page_json(spec))) == \
        plain(json.loads(model_view_widget.plotly_figure(spec).to_json()))


def test_a_detailed_model_is_checked_and_measured_in_workers(qtbot, monkeypatch):
    """Above BACKGROUND_TRIANGLES the checks and a measurement run in
    workers and still find the overlap."""
    from spacemissionstudio.gui import model_check_tabs

    dialog = _editor(qtbot)
    dialog._model.parts[1].position_b_m = [0.0, 0.0, 0.6]  # into the bus: an overlap
    dialog.recompute_now()
    monkeypatch.setattr(model_check_tabs, "BACKGROUND_TRIANGLES", 0)
    tab = dialog.check_tab
    tab.show_model(dialog.derived, None, dialog._model.parts)
    assert tab.busy and tab.checking_label.isVisibleTo(tab)
    tab.part_a.setCurrentIndex(tab.part_a.findData("bus"))
    tab.part_b.setCurrentIndex(tab.part_b.findData("mast"))
    assert tab.distance_sheet.note_label.text() == "Measuring…"
    qtbot.waitUntil(lambda: not tab.busy, timeout=10000)
    assert not tab.checking_label.isVisibleTo(tab)
    assert any("overlap" in warning for warning in tab.warnings)
    assert tab.measurement is not None and tab.measurement.distance_m == 0.0
