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
"""Tests for the scenario editor's Links page (gui/link_editor.py, schema
11, decision XL-1): every link field is a form row, and a template's
links come back unchanged from the editor."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
             / "49_relay_crosslinks_and_doppler.json")


@pytest.fixture
def editor(qtbot):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.from_scenario(load_scenario(_TEMPLATE))
    return widget


def test_every_link_field_has_a_widget():
    """Each LinkConfig field is edited by a widget of the link form (a
    vector's components by one widget each, ``field[i]``)."""
    from dataclasses import fields

    from spacemissionstudio.gui.link_editor import FIELD_WIDGETS
    from spacemissionstudio.schema.links import LinkConfig

    assert {field.name for field in fields(LinkConfig)} == {path.split("[")[0] for path in FIELD_WIDGETS.values()}


def test_the_templates_links_round_trip_through_the_editor(editor):
    """Template 49's four links show in the list and come back equal."""
    from spacemissionstudio.schema import load_scenario

    assert editor.link_list.list_widget.count() == 4
    assert editor.to_scenario().links == load_scenario(_TEMPLATE).links


def test_editing_a_link_in_its_form_changes_the_scenario(editor, qtbot):
    """Selecting a link opens its form; a new frequency, data rate and
    occulting body reach the scenario; the kind follows the ends."""
    from PySide6.QtCore import Qt

    links = editor.link_list
    links.list_widget.setCurrentRow(0)
    form = links.inline.form
    assert form is not None and form.kind_label.text().lower().startswith("crosslink")
    form.frequency_ghz.setValue(23.0)
    form.data_rate_mbps.setValue(20.0)
    moon = next(form.occulting_list.item(i) for i in range(form.occulting_list.count())
                if form.occulting_list.item(i).data(Qt.ItemDataRole.UserRole) == "moon")
    moon.setCheckState(Qt.CheckState.Unchecked)
    links.flush()
    first = editor.to_scenario().links[0]
    assert first.frequency_hz == pytest.approx(23.0e9)
    assert first.data_rate_bps == pytest.approx(20.0e6)
    assert first.occulting_bodies == []


def test_add_and_remove_a_link(editor):
    """Add makes a new link between two terminals; Remove takes it away;
    the scenario stays valid."""
    links = editor.link_list
    links.add_button.click()
    added = editor.to_scenario()
    assert len(added.links) == 5 and added.links[-1].transmitter != added.links[-1].receiver
    added.validate()
    links.list_widget.setCurrentRow(4)
    links.remove_button.click()
    assert len(editor.to_scenario().links) == 4


def test_renaming_a_spacecraft_renames_its_link_ends(editor):
    """The editor's rename of a spacecraft carries over to every link
    end that named it."""
    from spacemissionstudio.schema import references

    scenario = editor.to_scenario()
    references.rename_spacecraft(scenario, "eo-sat", "imager")
    editor.from_scenario(scenario)
    ends = {(link.transmitter, link.receiver) for link in editor.to_scenario().links}
    assert ("imager", "relay-geo") in ends and ("berlin-gs", "imager") in ends
