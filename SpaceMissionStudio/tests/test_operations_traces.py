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
"""The operations plan's resource traces (operations.traces, slice
TR-R1b-10, decision TR-84): the counts, the contact time, the lowest state
of charge and the data figures over the horizon, and the state of charge,
the memory and the time to the next activity at a time, each computed
again from its trace; a plan read from its file has the same traces."""

import pytest

from spacemissionstudio.engine import equations
from spacemissionstudio.operations import traces as plan_traces
from spacemissionstudio.operations.plan import Activity, Plan


def _plan() -> Plan:
    """Two acquisitions and two contacts of one spacecraft, with its
    decimated resource profiles."""
    activities = [
        Activity("A0001", "sat", "image", "acquisition", 1200.0, 1220.0, "2030-01-01T00:20:00.000Z",
                 "2030-01-01T00:20:20.000Z", pointing="target", target="paris"),
        Activity("A0002", "sat", "downlink", "contact", 3100.0, 3500.0, pointing="station", station="gs"),
        Activity("A0003", "sat", "image", "acquisition", 5000.0, 5030.0, pointing="target", target="lyon"),
        Activity("A0004", "sat", "downlink", "contact", 9100.0, 9220.0, pointing="station", station="gs"),
    ]
    resources = {"sat": {"time_s": [0.0, 4000.0, 8000.0, 12000.0], "soc": [0.9, 0.7, 0.8, 0.85],
                         "memory_bit": [0.0, 1e9, 2e8, 6e8], "min_soc": 0.68, "max_memory_bit": 1.1e9,
                         "lost_bit": 0.0, "downlinked_bit": 2.5e9, "capacity_wh": 80.0, "capacity_bit": 4e9}}
    return Plan("2030-01-01T00:00:00", 0.0, 12000.0, activities=activities, resources=resources)


def _again(trace):
    """The figure of ``trace``, computed again from its inputs alone."""
    kind = trace.equation_id
    if kind == "plan.count":
        return sum(q.value for q in trace.inputs)
    if kind == "plan.contact_time":
        return sum(q.value for q in trace.inputs) / 60.0
    if kind == "plan.lowest_soc":
        return 100.0 * trace.input("s_min")
    if kind == "plan.data":
        return trace.input("D") / 1e9
    if kind == "plan.interpolated":
        t, t0, t1, y0, y1 = (trace.input(s) for s in ("t", "t_0", "t_1", "y_0", "y_1"))
        if t1 == t0:
            return trace.input("k") * y0
        t = min(max(t, t0), t1)
        return trace.input("k") * (y0 + (t - t0) / (t1 - t0) * (y1 - y0))
    if kind == "plan.time_to_next":
        return (trace.input("t_a") - trace.input("t")) / 60.0
    raise AssertionError(f"no check for {kind}")


def _check(traces: dict):
    for key, trace in traces.items():
        assert trace.equation_id in equations.EQUATIONS, key
        assert trace.id == f"plan/{key}", key
        assert _again(trace) == pytest.approx(trace.value, rel=1e-12, abs=1e-15), key


def test_the_plans_resource_figures_compute_again_from_their_traces():
    """Two contacts of 400 s and 120 s: 8.67 min of contact; the counts,
    the lowest state of charge and the data figures are the plan's."""
    plan = _plan()
    found = plan_traces.plan_traces(plan)
    _check(found)
    assert found["sat/contacts"].value == 2 and found["sat/activities"].value == 2
    assert found["sat/contact_time"].value == pytest.approx(520.0 / 60.0)
    assert found["sat/min_soc"].value == pytest.approx(68.0)
    assert found["sat/downlinked"].value == pytest.approx(2.5) and found["sat/lost"].value == 0.0
    assert found["sat/max_memory"].value == pytest.approx(1.1)
    assert found["sat/min_soc"].inputs[1].link.name == "power.battery_capacity_wh"
    again = plan_traces.plan_traces(Plan.from_dict(plan.to_dict()))
    assert {key: trace.value for key, trace in again.items()} == {key: trace.value for key, trace in found.items()}


@pytest.mark.parametrize("t, soc, next_in", [(2000.0, 80.0, 1100.0 / 60.0), (4000.0, 70.0, 1000.0 / 60.0),
                                             (13000.0, 85.0, None)])
def test_the_status_at_a_time_interpolates_the_plans_samples(t, soc, next_in):
    """Between two samples the state of charge and the memory are linear;
    past the last sample they hold its value; after the last activity there
    is no next one."""
    found = plan_traces.status_traces(_plan(), "sat", t)
    _check(found)
    assert found["sat/soc_at"].value == pytest.approx(soc)
    if next_in is None:
        assert "sat/next_in" not in found
    else:
        assert found["sat/next_in"].value == pytest.approx(next_in)
    assert found["sat/memory_at"].unit == "[Gbit]"


def test_a_spacecraft_without_resources_has_its_counts_only():
    """A plan without profiles (a spacecraft with no power or data
    handling): its counts and contact time, no resource figure."""
    plan = _plan()
    plan.resources = {}
    found = plan_traces.plan_traces(plan)
    assert set(found) == {"sat/activities", "sat/contacts", "sat/contact_time"}
    assert plan_traces.status_traces(plan, "sat", 0.0).keys() == {"sat/next_in"}
