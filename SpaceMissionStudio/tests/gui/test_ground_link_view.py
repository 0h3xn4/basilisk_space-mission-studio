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
"""The tables of a run's ground link: while it goes on, and in Results ›
Ground Link after it (docs/models/ground-link.md)."""

from dataclasses import replace

import pytest

from spacemissionstudio.ground_link.report import CommandSeen, LinkReport, PacketSeen

pytestmark = pytest.mark.requires_gui

_REPORT = LinkReport(
    "sat-1", 10015, 1234, 0, 0, 0, commands_accepted=1, commands_refused=1, record="50 SET_MODE 1 2\n", transport="tcp",
    state="connected", packets=(PacketSeen(0x201, "WHEELS", 1.0, 1200, 1199.0), PacketSeen(0x301, "EVENT", None, 0),
                                PacketSeen(0x202, "POWER", 0.0, 34, 3.4)),
    commands=(CommandSeen(52.0, "SET_MODE", ("MODE SAFE",)), CommandSeen(60.0, "SET_MODE", ("MODE 9",), "MODE is 9, allowed A to B")))


class _Session:
    """What the live view asks of a session."""

    def __init__(self, *reports):
        self.shown, self.started = list(reports), False

    def reports(self):
        return self.shown

    def values(self, _spacecraft, apid):
        return [] if apid != 0x201 else [(type("V", (), {"name": "speed_0", "unit": "rad/s", "text": "Speed"}), "12.5")]

    def start_now(self):
        self.started = True


def _texts(table) -> list[list[str]]:
    return [list(row.cells) for row in table.model.rows]


def _notes(view) -> str:
    from PySide6.QtWidgets import QLabel

    return " ".join(label.text() for label in view.notes.findChildren(QLabel))


def test_the_live_view_follows_the_link(qtbot):
    """Each look shows the counters, the packets, the values of the one chosen and the commands."""
    from spacemissionstudio.gui.ground_link_view import GroundLinkLive

    live = GroundLinkLive()
    qtbot.addWidget(live)
    session = _Session(replace(_REPORT, state="waiting", packets=(PacketSeen(0x201, "WHEELS", 1.0, 0),), commands=()))
    live.start(session)
    live.look()
    assert live.view.state_badge.text() == "Waiting" and "port 10015, TCP" in live.view.state_label.text()
    live.view.start_button.click()
    assert session.started
    session.shown = [_REPORT]
    live.look()
    assert live.view.state_badge.text() == "Connected" and not live.view.start_button.isVisibleTo(live)
    assert _texts(live.view.packets) == [["0x201", "WHEELS", "1 s", "1,200", "1,199.0"],
                                         ["0x301", "EVENT", "when there is one", "0", "-"],
                                         ["0x202", "POWER", "each step", "34", "3.4"]]
    assert _texts(live.view.values) == [["speed_0", "12.5", "rad/s", "Speed"]]
    assert [row[3] for row in _texts(live.view.commands)] == ["Accepted", "Refused: MODE is 9, allowed A to B"]
    live.view.packets.view.selectRow(1)
    live.look()
    assert live.view.packets.chosen_row() == 1 and live.view.values_label.text() == "Last EVENT, APID 0x301"
    live.stop()
    assert live.session is None and not live._timer.isActive() and not live.isVisibleTo(None)


@pytest.mark.parametrize("change, words", [
    ({}, "The ground tool closed the connection at 1199 s"),
    ({"closed_slow": 1}, "read more slowly than the run sends"),
    ({"closed_invalid": 1}, "sent bytes that are no space packet")])
def test_a_ground_tool_that_goes_is_said_with_its_reason(qtbot, change, words):
    """The note stays when the tool comes back."""
    from spacemissionstudio.gui.ground_link_view import GroundLinkLive

    live = GroundLinkLive()
    qtbot.addWidget(live)
    session = _Session(_REPORT)
    live.start(session)
    live.look()
    session.shown = [replace(_REPORT, state="waiting", **change)]
    live.look()
    session.shown = [replace(_REPORT, **change)]
    live.look()
    assert words in _notes(live.view)
    live.stop()


def test_results_show_each_spacecraft_and_offer_to_repeat(qtbot, tmp_path):
    """A choice of the spacecraft, the notes of its link, and the records of all of them for the next run."""
    from spacemissionstudio.gui.ground_link_view import GroundLinkResults

    page = GroundLinkResults()
    qtbot.addWidget(page)
    assert page.empty.isVisibleTo(page) and not page.body.isVisibleTo(page)
    other = replace(_REPORT, spacecraft="sat-2", port=10016, record="", closed_slow=2, commands=())
    page.set_run([_REPORT, other], "Run 4", str(tmp_path))
    assert page.record_label.text().startswith("1 command took part in Run 4.")
    assert page.folder_button.isVisibleTo(page)
    page.view.spacecraft_combo.setCurrentText("sat-2")
    assert page.view.report is other and "closed the connection 2 time(s)" in _notes(page.view)
    asked = []
    page.repeat_requested.connect(lambda records, name: asked.append((records, name)))
    page.repeat_button.click()
    assert asked == [([("sat-1", _REPORT.record)], "Run 4")]
    page.set_run([other], "Run 5")
    assert not page.repeat_button.isVisibleTo(page) and "No command took part" in page.record_label.text()
