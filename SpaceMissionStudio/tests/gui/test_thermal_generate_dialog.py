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
"""The Generate dialog of the thermal model editor (decision TG-01): its
preview follows the choices in a worker, Generate is enabled only for a
current preview, a bad number names its cell, and the preview figure
shows each element in its node's colour within the GUI thread's 50 ms."""

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from spacemissionstudio.gui.thermal_generate_dialog import (CONDUCTIVITY, ELEMENT, INCLUDE, NODE, PART,
                                                            PREVIEW_DELAY_MS, GenerateThermalDialog)
from spacemissionstudio.schema import load_scenario

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from timing import best_of  # noqa: E402

pytestmark = pytest.mark.requires_gui

_SIMPLE = Path(__file__).resolve().parents[1] / "data" / "simple_satellites"  # template 33 as six plain parts
_GUI_THREAD_MS = 50.0  # [ms] CLAUDE.md "Never freeze"


@pytest.fixture
def dialog(qtbot):
    spacecraft = load_scenario(next(_SIMPLE.glob("33_*.json"))).spacecraft[0]
    made = GenerateThermalDialog(spacecraft, materials=["aluminium_6061_t6", "white_paint_z93"])
    qtbot.addWidget(made)
    _settled(qtbot, made)
    return made


def _settled(qtbot, dialog):
    qtbot.waitUntil(lambda: not dialog.busy(), timeout=60000)


def _row(dialog, part: str) -> int:
    table = dialog.parts_table
    return next(r for r in range(table.rowCount()) if table.item(r, PART).text() == part)


def test_the_preview_shows_the_default_model(dialog):
    """With nothing changed: six nodes, the auto size, every element drawn
    in its node's colour, Generate enabled, and no part choice kept."""
    made = dialog.generated
    assert [n.name for n in made.thermal.nodes] == ["bus", "array +y", "array -y", "radiator", "battery",
                                                    "avionics"]
    assert dialog.generate_button.isEnabled()
    assert dialog.options().parts == {} and dialog.options().element_size_m == "auto"
    assert dialog.summary_label.text().startswith("6 nodes, ")
    mesh = dialog.preview.figure.data[0]
    assert len(set(mesh.facecolor)) == 6  # one colour per node


def test_the_preview_follows_the_choices(qtbot, dialog):
    """A part left out, two parts in one node and a typed size each make
    the preview again; until it is back, Generate waits."""
    table = dialog.parts_table
    table.item(_row(dialog, "radiator"), INCLUDE).setCheckState(Qt.CheckState.Unchecked)
    assert not dialog.generate_button.isEnabled()
    table.item(_row(dialog, "battery"), NODE).setText("core")
    table.item(_row(dialog, "avionics"), NODE).setText("core")
    dialog.auto_size_check.setChecked(False)
    dialog.size_field.setValue(0.2)
    _settled(qtbot, dialog)
    names = [n.name for n in dialog.generated.thermal.nodes]
    assert names == ["bus", "array +y", "array -y", "core"]
    assert dialog.generated.thermal.nodes[0].mesh.element_size_m == 0.2
    assert dialog.generate_button.isEnabled()


def test_a_bad_number_names_its_cell(qtbot, dialog):
    """Text in a number cell is named in the summary, and Generate stays
    off until it is fixed."""
    dialog.parts_table.item(_row(dialog, "bus"), CONDUCTIVITY).setText("lots")
    qtbot.waitUntil(lambda: "not a number" in dialog.summary_label.text(), timeout=5000)
    assert "bus, Shell k [W/(m·K)]" in dialog.summary_label.text()
    assert not dialog.generate_button.isEnabled()
    dialog.parts_table.item(_row(dialog, "bus"), CONDUCTIVITY).setText("")
    dialog.parts_table.item(_row(dialog, "bus"), ELEMENT).setText("0.2")
    _settled(qtbot, dialog)
    assert dialog.generate_button.isEnabled()


def test_typed_contact_coefficient(qtbot, dialog):
    """The Typed preset frees the coefficient field, and its value goes on
    the contact conductors."""
    assert not dialog.contact_field.isEnabled()
    dialog.contact_combo.setCurrentIndex(dialog.contact_combo.count() - 1)
    assert dialog.contact_field.isEnabled()
    dialog.contact_field.setValue(500.0)
    _settled(qtbot, dialog)
    assert {c.contact_coefficient_w_m2_k for c in dialog.generated.thermal.conductors} == {500.0}


def test_the_preview_is_shown_within_the_gui_threads_budget(qtbot, dialog):
    """The preview of the default model (about 2500 elements) is drawn and
    turned into JSON in the worker; showing it takes the GUI thread under
    50 ms. Switching the edges off draws it again, without them."""
    made = dialog.generated
    assert len(made.mesh.elements) > 1000 and made.mesh.drawing is not None
    assert best_of(dialog._show_preview) * 1000.0 < _GUI_THREAD_MS
    dialog.edges_check.setChecked(False)
    _settled(qtbot, dialog)
    assert [t.name for t in dialog.preview.figure.data] == ["elements"]


@pytest.mark.parametrize("close", ["reject", "accept"])
def test_closing_starts_and_shows_no_preview_after_it(qtbot, dialog, close):
    """A change just before Cancel or Generate left the preview's timer
    running: its preview started in the closed dialog (decision K44-14).
    After the close nothing is started, waiting or wanted."""
    started = []
    dialog._worker.request = lambda job: started.append(job)
    dialog.edges_check.setChecked(False)  # a worker job for the drawing, still wanted
    dialog.contacts_check.setChecked(False)  # the timer runs
    assert dialog.busy()
    getattr(dialog, close)()
    assert not dialog.busy()
    qtbot.wait(2 * PREVIEW_DELAY_MS)
    assert started == [] and not dialog.busy()
