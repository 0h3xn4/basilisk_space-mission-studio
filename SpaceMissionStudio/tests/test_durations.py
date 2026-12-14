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
"""One format for every length of time shown (audit 2026-12 CQ-12)."""

import pytest

from spacemissionstudio.durations import duration_text


@pytest.mark.parametrize("seconds, text", [
    (0.0, "0 s"), (4.24, "4.2 s"), (6.0, "6 s"), (9.96, "10 s"), (45.0, "45 s"),
    (125.0, "2 min 5 s"), (5400.0, "1 h 30 min"), (7200.0, "2 h"), (274000.0, "3 d 4 h"),
    (110 * 86400.0, "110 d"), (-90.0, "-1 min 30 s"),
])
def test_a_length_reads_as_its_two_largest_units(seconds, text):
    """The largest unit and the next one down; a zero second part is left
    out and tenths are kept only under 10 s."""
    assert duration_text(seconds) == text


@pytest.mark.parametrize("seconds, text", [(59.6, "1 min"), (3599.6, "1 h"), (86000.0, "1 d"), (12.5, "13 s")])
def test_rounding_carries_into_the_larger_unit(seconds, text):
    """Rounding to the smaller unit never shows "60 s" or "24 h"; halves
    round up."""
    assert duration_text(seconds) == text


def test_every_page_uses_the_one_format():
    """The run's length, Run › History, the event timeline and Gantt, the
    mission sequence and the scenario explainer all show 90 min alike."""
    from spacemissionstudio.engine.scenario_explainer import _duration_label
    from spacemissionstudio.gui import event_timeline_widget, gantt
    from spacemissionstudio.gui.main_window_support import _duration_text
    from spacemissionstudio.gui.mission_sequence_editor import _duration_text as step_duration_text
    from spacemissionstudio.gui.run_history_view import duration_text as history_duration_text

    assert event_timeline_widget.duration_text is duration_text and gantt.duration_text is duration_text
    assert {_duration_text(5400.0), history_duration_text(5400.0), step_duration_text(5400.0 / 86400.0),
            _duration_label(5400.0 / 86400.0)} == {"1 h 30 min"}
