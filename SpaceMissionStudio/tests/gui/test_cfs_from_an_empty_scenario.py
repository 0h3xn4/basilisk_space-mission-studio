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
"""The example for NASA cFS is made again from an empty scenario, with the
forms of the app only (the owner, 2026-12-30: each feature and setting of an
example must be recreatable by the user from scratch in a new scenario).

The test clicks and types in the window as a user does: File › New scenario,
then page by page. No JSON is typed. The body, with a 3D model of 154
parts, its mass, its inertia and its facets, is taken from the satellite
gallery.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from field_probe import diff  # noqa: E402 -- the folder is on the path only now

from typed_scenario import (cells, choose_body, general_and_environment, new_window, show,  # noqa: E402
                            spacecraft, type_in)

from spacemissionstudio import api  # noqa: E402

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def window(qtbot, monkeypatch):
    return new_window(qtbot, monkeypatch)


def _station(form, want) -> None:
    form.name_edit.setText(want.name)
    for box, value in ((form.lat_deg, want.latitude_deg), (form.lon_deg, want.longitude_deg),
                       (form.alt_km, want.altitude_m / 1.0e3), (form.min_elev_deg, want.min_elevation_deg),
                       (form.rx_antenna_gain_dbi, want.rx_antenna_gain_dbi),
                       (form.system_noise_temp_k, want.system_noise_temp_k)):
        type_in(box, value)


def _modes(page, want) -> None:
    for mode in want.modes:
        page.modes.add_button.click()
        cells(page.modes.table, page.modes.table.row_count() - 1, name=mode.name, fsw_mode=mode.fsw_mode)
    for change in want.transitions:
        page.transitions.add_button.click()
        cells(page.transitions.table, page.transitions.table.row_count() - 1, from_mode=change.from_mode,
              to_mode=change.to_mode, signal=change.signal, test=change.test, value=change.value, hold_s=change.hold_s)
    assert page.apply(), page.bar.message.text()


def _messages(page, want, qtbot) -> None:
    """The messages are chosen from the list that the app offers: no name has to be known."""
    page.list_button.click()
    qtbot.waitUntil(lambda: page._worker is None, timeout=120_000)
    for message in want.messages:
        assert message.message in page._names(), page.bar.message.text()
        page.messages.add_button.click()
        cells(page.messages.table, page.messages.table.row_count() - 1, message=message.message,
              interval_s="" if message.interval_s is None else message.interval_s, sent="yes" if message.sent else "no")
    assert page.apply(), page.bar.message.text()


def test_template_56_is_made_again_from_an_empty_scenario(window, qtbot, monkeypatch):
    """Each value of the template is there again, bit for bit."""
    want = api.load(api.template("56_flight_software_modes_with_cfs"))
    editor, craft = window.scenario_editor, want.spacecraft[0]
    modes, bus = window.software_workspace.modules_page.body, editor.cfs_editor.body
    for body in (modes, bus, editor.ground_link_editor.body):
        assert not body.isEnabled() and "needs a spacecraft first" in body.waits.text(), "the page says what it waits for"
        assert body.waits.isEnabled() and not body.waits.isHidden()
    general_and_environment(editor, want)
    show(editor, editor.ground_station_item)
    editor.ground_station_list.add_button.click()
    editor.show_station(0)
    _station(editor._station_nodes[0].form, want.ground_stations[0])
    show(editor, editor.spacecraft_item)
    editor.spacecraft_list.add_button.click()
    assert not modes.isEnabled() and "give one its FSW mode" in modes.waits.text()
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    spacecraft(form, craft)
    editor.flush_forms()
    choose_body(form, monkeypatch, "56")
    qtbot.waitUntil(lambda: editor.spacecraft_list.to_list()[0].dry_mass_kg == craft.dry_mass_kg, timeout=5000)
    window._show_page(window.software_workspace)
    _modes(window.software_workspace.modules_page, craft.flight_software)
    show(editor, editor.cfs_item)
    assert modes.waits.isHidden() and bus.waits.isHidden()
    _messages(editor.cfs_editor, craft.cfs, qtbot)
    made = editor.to_scenario()
    left = [(path, old, new) for _record, _field, path, old, new in diff(made, want) if path not in ("scenario_id", "presets")]  # what the app notes on its own
    assert left == []
