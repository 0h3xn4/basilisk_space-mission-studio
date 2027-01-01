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
"""Trace inputs at this time (slice TR-R1b-16, decision TR-62): the Trace
panel's deep trace runs in a worker with progress and cancel, and shows the
sample and each upstream payload as value sheets."""

from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_NAME = "sat-1.position_N"


def _scenario():
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("01_*.json")))
    scenario.sim_settings.duration_days = 0.02  # [day] a short run
    return scenario


def _fake_result():
    """A run with one recorded position, as a ResultSet holds it."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name="two body")
    data = np.array([[7.0e6, 0.0, 0.0], [6.9e6, 1.0e6, 0.0], [6.8e6, 2.0e6, 0.0]])  # [m]
    result.add(TimeSeries(_NAME, [0.0, 30.0, 60.0], ("x", "y", "z"), data, "m"))
    return result


def _explanation(result, name=_NAME, **where):
    from spacemissionstudio.engine import lineage, point_trace
    from spacemissionstudio.gui.calculation_panel import Explanation

    trace = point_trace.at(result, name, 0, **where)
    return Explanation("Series", [trace], lineage.lineage_of(name, units="m"))


def _found(agrees=True):
    """A deep trace as engine.deep_trace gives it."""
    from spacemissionstudio.engine.deep_trace import DeepTrace, PayloadField, UpstreamMessage

    earth = UpstreamMessage("SpiceInterfaceData", "planetStateOutMsgs[0]", "SpicePlanetStateMsgPayload",
                            ("sat-1.gravField.gravBodies[0].planetBodyInMsg",),
                            (PayloadField("PlanetName", "earth"), PayloadField("PositionVector", [0.0, 0.0, 0.0]),
                             PayloadField("handle", "<object>", "an uncommon type (object): shown as its repr")))
    again = (6.9e6, 1.0e6, 0.0) if agrees else (6.9e6, 1.1e6, 0.0)
    return DeepTrace(_NAME, "sat-1", 30.0, 1, ("x", "y", "z"), (6.9e6, 1.0e6, 0.0), again, 7.0e6, "m",
                     (earth,), ("a note",))


@pytest.fixture
def panel(qtbot):
    from spacemissionstudio.gui.calculation_panel import CalculationPanel

    widget = CalculationPanel()
    qtbot.addWidget(widget)
    widget.resize(320, 900)  # [px] the dock's width
    return widget


def test_the_action_is_offered_for_a_recorded_sample_of_the_run_shown(panel):
    """Trace inputs at this time is under the lineage of a recorded sample
    of a Basilisk series of the run shown; not without a run, not for an
    interpolated value, not for a series computed after the run, and not
    when another run is shown."""
    result = _fake_result()
    panel.explain(_explanation(result, index=1))
    assert panel.deep_box.isHidden()  # no run set
    panel.set_run(_scenario(), result)
    assert not panel.deep_box.isHidden() and panel.deep_button.isEnabled()
    assert panel.deep_trace_target()[1] == 1
    assert panel.deep_progress.isHidden() and panel.deep_cancel_button.isHidden()

    panel.explain(_explanation(result, time_s=45.0))  # between two samples: the readout's interpolation
    assert panel.deep_box.isHidden()

    other = _fake_result()
    other.series[_NAME].data[1, 0] = 1.0  # [m] another run, with another value at the sample
    panel.explain(_explanation(other, index=1))
    assert panel.deep_box.isHidden()

    from spacemissionstudio.engine.results import TimeSeries

    result.add(TimeSeries("sat-1.navigation_error.attitude", [0.0, 30.0, 60.0], ("error",),
                          np.full((3, 1), 0.01), "deg"))
    panel.explain(_explanation(result, "sat-1.navigation_error.attitude", index=1))
    assert panel.deep_box.isHidden()


def test_a_deep_trace_is_shown_as_value_sheets(panel):
    """The sample (recorded, run again, agreement) is one value sheet; each
    upstream message is one, field by field, a field's note on the line
    under it; Copy JSON holds the deep trace."""
    import json

    from PySide6.QtWidgets import QApplication

    result = _fake_result()
    panel.explain(_explanation(result, index=1))
    panel.set_run(_scenario(), result)
    panel._deep_for = panel.trace.id
    panel._show_deep_trace(_found())
    assert panel.deep_summary_sheet.value("Agreement") == "agrees, within 1e-06 of the scale"
    assert panel.deep_summary_sheet.value("Time") == "30"
    assert panel.deep_summary_sheet.value("y, run again") == "1000000"
    assert panel.deep_summary_sheet.value("x, recorded") == "6900000"
    assert panel.deep_warnings.isHidden()
    (sheet,) = panel.deep_sheets
    assert sheet.title_label.text() == "SpiceInterfaceData.planetStateOutMsgs[0]"
    assert sheet.value("PlanetName") == "earth" and sheet.value("PositionVector") == "0\n0\n0"
    assert sheet.source("Payload") == "read by sat-1.gravField.gravBodies[0].planetBodyInMsg"
    assert sheet.source("handle").startswith("an uncommon type")
    assert panel.deep_notes.text() == "- a note"
    panel.copy_json()
    record = json.loads(QApplication.clipboard().text())
    assert record["deep_trace"]["upstream"][0]["fields"][0] == {"name": "PlanetName", "value": "earth", "note": ""}

    panel._show_deep_trace(_found(agrees=False))
    assert panel.deep_summary_sheet.value("Agreement").startswith("differs")
    assert not panel.deep_warnings.isHidden()


@pytest.mark.requires_basilisk
def test_trace_inputs_runs_in_a_worker_and_shows_the_payloads(panel, qtbot):
    """Template 01: the button starts the run again in a worker, the
    progress bar and Cancel show while it runs, and at the end the sample
    agrees and the Earth's state that feeds the hub is shown."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario()
    result = SimulationService(scenario).run()
    panel.explain(_explanation(result, index=20))
    panel.set_run(scenario, result)
    panel.deep_button.click()
    assert not panel.deep_button.isEnabled()
    assert not panel.deep_progress.isHidden() and not panel.deep_cancel_button.isHidden()
    qtbot.waitUntil(lambda: panel.deep_trace_result is not None, timeout=120000)  # [ms]
    assert panel.deep_button.isEnabled() and panel.deep_progress.isHidden()
    assert panel.deep_summary_sheet.value("Agreement").startswith("agrees")
    sheets = {sheet.title_label.text(): sheet for sheet in panel.deep_sheets}
    assert sheets["SpiceInterfaceData.planetStateOutMsgs[0]"].value("PlanetName") == "earth"


@pytest.mark.requires_basilisk
def test_cancel_and_a_refusal_say_so(panel, qtbot, monkeypatch):
    """Cancel stops the worker at its next part and shows nothing; a
    refused deep trace shows the reason."""
    from spacemissionstudio.engine import deep_trace

    def wait_for_cancel(*_args, should_cancel, **_kwargs):
        while not should_cancel():
            pass
        raise deep_trace.DeepTraceCancelled("cancelled")

    result = _fake_result()
    panel.explain(_explanation(result, index=1))
    panel.set_run(_scenario(), result)
    monkeypatch.setattr(deep_trace, "inputs_at", wait_for_cancel)
    assert panel.trace_inputs()
    assert not panel.trace_inputs()  # one at a time
    panel.cancel_deep_trace()
    qtbot.waitUntil(lambda: panel.deep_button.isEnabled(), timeout=30000)  # [ms]
    assert panel.deep_status_label.text() == "Cancelled: nothing was traced."
    assert panel.deep_trace_result is None and not panel.deep_sheets

    def refuse(*_args, **_kwargs):
        raise deep_trace.DeepTraceError("a reason")

    monkeypatch.setattr(deep_trace, "inputs_at", refuse)
    assert panel.trace_inputs()
    qtbot.waitUntil(lambda: panel.deep_button.isEnabled(), timeout=30000)  # [ms]
    assert panel.deep_status_label.text() == "No deep trace: a reason"
