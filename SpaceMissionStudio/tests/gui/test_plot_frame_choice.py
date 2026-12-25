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

"""The plots' frame choice (slice TR-R4-19): a state vector recorded in N
shown Earth-fixed (ECEF) or on the orbit frame (RTN), for the plots only."""

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_EPOCH = "2026-03-01T00:00:00Z"
_RADIUS_M = 7.0e6  # [m]
_RATE = (3.986004418e14 / _RADIUS_M ** 3) ** 0.5  # [rad/s]


def _orbit_result():
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.arange(0.0, 6000.0, 60.0)  # [s]
    position = _RADIUS_M * np.column_stack([np.cos(_RATE * t), np.sin(_RATE * t), np.zeros_like(t)])
    velocity = _RADIUS_M * _RATE * np.column_stack([-np.sin(_RATE * t), np.cos(_RATE * t), np.zeros_like(t)])
    result = ResultSet(scenario_name="demo")
    result.add(TimeSeries("sat-1.position_N", t, ("x", "y", "z"), position, units="m"))
    result.add(TimeSeries("sat-1.velocity_N", t, ("x", "y", "z"), velocity, units="m/s"))
    result.add(TimeSeries("sat-1.battery_charge", t, ("charge",), np.ones((len(t), 1)), units="W*hr"))
    return result


@pytest.fixture
def widget(qtbot):
    from spacemissionstudio.gui.results_widget import ResultsWidget

    w = ResultsWidget()
    qtbot.addWidget(w)
    return w


def _choose(widget, frame):
    widget.frame_combo.setCurrentIndex(widget.frame_combo.findData(frame))


def test_the_frame_choice_lists_recorded_earth_fixed_and_orbit_frame(widget):
    """Three choices, "As recorded" first and chosen."""
    combo = widget.frame_combo
    assert [combo.itemData(i) for i in range(combo.count())] == ["recorded", "ecef", "rtn"]
    assert widget.plot_frame() == "recorded"
    assert "exports stay as recorded" in combo.toolTip()


def test_a_velocity_on_the_orbit_frame_is_along_track(widget):
    """RTN: the velocity of a circular orbit is all along-track; the title
    and the legend say the frame."""
    widget.set_result(_orbit_result(), _EPOCH)
    widget.show_series("sat-1.velocity_N")
    _choose(widget, "rtn")
    figure = widget.figure
    assert "Orbit Frame (RTN)" in figure.layout.title.text
    names = [trace.name for trace in figure.data]
    assert names == ["Radial (R)", "Along-track (T)", "Normal (N)"]
    along = np.asarray(figure.data[1].y)
    assert np.allclose(along, _RADIUS_M * _RATE, rtol=1e-12)
    assert np.allclose(np.asarray(figure.data[0].y), 0.0, atol=1e-6)


def test_earth_fixed_needs_the_epoch_and_otherwise_stays_as_recorded(widget):
    """ECEF with the run's epoch turns the plot; without one, and for a
    series that is not a vector in N, the plot stays as recorded."""
    widget.set_result(_orbit_result(), _EPOCH)
    widget.show_series("sat-1.position_N")
    _choose(widget, "ecef")
    assert "Earth-fixed (ECEF)" in widget.figure.layout.title.text
    radius = np.linalg.norm([np.asarray(trace.y) for trace in widget.figure.data], axis=0)
    assert np.allclose(radius, _RADIUS_M, rtol=1e-9)  # turning keeps the length
    widget.show_series("sat-1.battery_charge")
    assert "Earth-fixed" not in widget.figure.layout.title.text
    widget.set_result(_orbit_result(), None)
    widget.show_series("sat-1.position_N")
    assert "Inertial Position (EME2000)" in widget.figure.layout.title.text


def test_a_plot_in_another_frame_reads_out_its_own_values_without_a_trace(widget):
    """The readout shows the framed values and says the frame; Why this
    value? is off for them (computed for the plot, not recorded)."""
    from spacemissionstudio.gui.time_cursor import TimeCursor

    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    widget.set_result(_orbit_result(), _EPOCH)
    widget.show_series("sat-1.velocity_N")
    _choose(widget, "rtn")
    cursor.set_time(600.0)
    widget._update_readout()
    assert widget.plot_explanation() is None
    assert all(point is None for point in widget._readout_points)
    _choose(widget, "recorded")
    widget._update_readout()
    assert any(point is not None for point in widget._readout_points)
