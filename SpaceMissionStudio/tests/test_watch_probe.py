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
"""The watch probe of a debug run (``engine.watch_probe``; slices TR-R5-08
and TR-R5-09): the watched field as text, the read of one number of a
payload, the samples kept per step, and, with Basilisk, that the probe
keeps each step's value of a watched field, reads nothing without
watches, and refuses a message that is not linked."""

import threading
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine import watch_probe
from spacemissionstudio.engine.watch_probe import WatchError, WatchField, WatchSamples, field_value


def test_a_watched_field_goes_to_text_and_back():
    """A watched field's key reads back as the same field, with and without an element."""
    for watch in (WatchField("sat-1", "scStateOutMsg", "r_BN_N", 2),
                  WatchField("eclipse", "eclipseOutMsgs[0]", "shadowFactor")):
        assert WatchField.from_key(watch.key) == watch
    assert WatchField("sat-1", "scStateOutMsg", "r_BN_N", 2).label == "sat-1.scStateOutMsg.r_BN_N[2]"
    for text in ("sat-1/scStateOutMsg", "a/b/c[x]", "a//c", "a/b/1c"):
        with pytest.raises(WatchError):
            WatchField.from_key(text)


def test_one_number_of_a_payload_is_read_as_a_float():
    """A number, an element of a list, an element of a column (SWIG's
    Eigen vector), a flag; a list without an index, a missing field or a
    text are refused with the reason."""
    payload = SimpleNamespace(shadowFactor=0.25, r_BN_N=[1.0, 2.0, 3.0], omega=[[4.0], [5.0], [6.0]],
                              hasAccess=True, name="sat")
    assert field_value(payload, "shadowFactor", None) == 0.25
    assert field_value(payload, "r_BN_N", 1) == 2.0
    assert field_value(payload, "omega", 2) == 6.0
    assert field_value(payload, "hasAccess", None) == 1.0
    for field, index, reason in (("r_BN_N", None, "not a number"), ("r_BN_N", 3, "not an element"),
                                 ("missing", None, "no field"), ("name", None, "not a number")):
        with pytest.raises(WatchError, match=reason):
            field_value(payload, field, index)


def test_samples_are_kept_each_step_then_thinned_to_their_limit():
    """Every value up to the limit; past it every second one is dropped and
    the stride doubles, so the span from the first step stays."""
    samples = WatchSamples(max_samples=100)
    for n in range(1000):
        samples.append("x", float(n), 2.0 * n)
    t, value = samples.get("x")
    assert len(t) <= 100 and t[0] == 0.0 and t[-1] > 900.0
    np.testing.assert_array_equal(value, 2.0 * t)
    assert np.all(np.diff(t) > 0.0) and samples.last("x") == value[-1]
    assert samples.get("missing")[0].size == 0 and np.isnan(samples.last("missing"))


def test_samples_are_appended_on_one_thread_and_copied_on_another():
    """Samples appended by the run's thread can be copied at the same time by another thread."""
    samples = WatchSamples()

    def push():
        for n in range(20000):
            samples.append("x", float(n), float(n))

    thread = threading.Thread(target=push)
    thread.start()
    while thread.is_alive():
        t, value = samples.get("x")
        assert len(t) == len(value)
    thread.join()
    assert len(samples.get("x")[0]) == 20000


class _Unlinked:
    def isLinked(self):  # noqa: N802 -- Basilisk's name
        return False


def test_a_message_that_is_not_linked_is_not_read():
    """A read of an unlinked output links it and can change the run
    (engine.pipeline.read_payload's rule): refused, as is a C message
    without a payload and no message at all."""
    for msg in (_Unlinked(), SimpleNamespace(payloadPointer=None), None):
        with pytest.raises(WatchError):
            watch_probe.check_linked(msg, "m")


@pytest.mark.requires_basilisk
def test_the_probe_keeps_each_step_s_value_of_a_watched_field():
    """Template 22 (30 s step, every step recorded): the watched x of the
    spacecraft's position has one value per step, each the run's own
    position_N at that time; a field of an unlinked message is refused
    with the reason; a debug run without watches reads nothing."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.run_control import DebugSession
    from spacemissionstudio.engine.service import SimulationService

    scenario = api.load(api.template("22_starter_first_leo_satellite"))
    scenario.sim_settings.duration_days = 0.02  # [day]
    watch = WatchField("my-sat", "scStateOutMsg", "r_BN_N", 0)
    missing = WatchField("my-sat", "noSuchOutMsg", "x")
    session = DebugSession(stop_at_start=False, watches=[watch, missing])
    service = SimulationService(scenario)
    service.debug = session
    result = service.run_live(lambda _p, _f: None, should_cancel=session.should_cancel)
    t, x = session.samples.get(watch.key)
    position = result.series["my-sat.position_N"]
    np.testing.assert_array_equal(t, position.time_s)
    np.testing.assert_array_equal(x, position.data[:, 0])
    assert "not a message of this run" in session.refused[missing.key]
    assert session.probe.readers and session.probe.steps == len(t)

    quiet = DebugSession(stop_at_start=False)
    service = SimulationService(scenario)
    service.debug = quiet
    service.run_live(lambda _p, _f: None, should_cancel=quiet.should_cancel)
    assert quiet.probe.readers == [] and quiet.samples.keys() == []
