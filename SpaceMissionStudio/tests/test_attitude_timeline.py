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
"""Tests for the attitude timeline (``fsw_mode: "attitudeTimeline"``,
schema 11, engine.attitude_timeline; decisions AT-1 to AT-8)."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import (
    AttitudeEntryConfig,
    AttitudeTargetConfig,
    Scenario,
    attitude_timeline_errors,
)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _entry(name="nadir", start="time", time_s=0.0, primary=([-1.0, 0.0, 0.0], "nadir"),
           secondary=([0.0, 0.0, 1.0], "orbit_normal"), ground_station=None):
    def target(spec):
        kind, _, name = spec.partition(":")
        if kind == "inertial":
            return AttitudeTargetConfig(kind=kind, vector_n=[float(c) for c in name.split(",")])
        return AttitudeTargetConfig(kind=kind, name=name or None)

    return AttitudeEntryConfig(name=name, start=start, time_s=time_s if start == "time" else None,
                               primary_axis_b=list(primary[0]), primary_target=target(primary[1]),
                               secondary_axis_b=list(secondary[0]), secondary_target=target(secondary[1]),
                               ground_station=ground_station)


def _scenario(entries, duration_s=600.0, step_s=0.1, stations=()):
    """Template 06 (one spacecraft, idealized actuation, Sun and Moon
    tracked) flying ``entries``."""
    data = json.loads((_TEMPLATES / "06_attitude_pointing_basic.json").read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = duration_s / 86400.0  # [d]
    data["sim_settings"]["dynamics_task_rate_s"] = step_s  # [s]
    data["ground_stations"] = [{"name": name, "latitude_deg": lat, "longitude_deg": lon, "altitude_m": 0.0,
                                "min_elevation_deg": 5.0} for name, lat, lon in stations]
    scenario = Scenario.from_dict(data)
    sc = scenario.spacecraft[0]
    sc.fsw_mode = "attitudeTimeline"
    sc.attitude_timeline = list(entries)
    return scenario


# -- the schema -----------------------------------------------------------------------------------------------

def test_a_timeline_round_trips_and_is_left_out_when_empty():
    """The entries are written and read back as they were; a spacecraft
    without a timeline writes no ``attitude_timeline`` key (older readers
    see the file they know)."""
    scenario = _scenario([_entry(), _entry("sun", "eclipse_exit", primary=([0.0, 0.0, 1.0], "sun"),
                                           secondary=([1.0, 0.0, 0.0], "nadir"))])
    scenario.validate()
    again = Scenario.from_dict(json.loads(json.dumps(scenario.to_dict())))
    assert again.spacecraft[0].attitude_timeline == scenario.spacecraft[0].attitude_timeline
    plain = Scenario.from_dict(json.loads((_TEMPLATES / "06_attitude_pointing_basic.json").read_text("utf-8")))
    assert "attitude_timeline" not in plain.to_dict()["spacecraft"][0]


@pytest.mark.parametrize("entries, message", [
    ([], "at least one attitude_timeline entry"),
    ([_entry(time_s=10.0)], "time_s 0"),
    ([_entry(), _entry()], "unique"),
    ([_entry(secondary=([-1.0, 0.0, 0.5e-2], "orbit_normal"))], "1 deg"),
    ([_entry(), _entry("pass", "pass_start")], "ground_station"),
    ([_entry(primary=([0.0, 0.0, 0.0], "nadir"))], "primary_axis_b"),
    ([_entry(primary=([1.0, 0.0, 0.0], "body"))], "name"),
    ([_entry(primary=([1.0, 0.0, 0.0], "inertial:0,0,0"))], "vector_n"),
])
def test_a_wrong_timeline_is_refused_with_what_is_wrong(entries, message):
    """Each mistake is refused, and the message names it."""
    scenario = _scenario(entries)
    sc = scenario.spacecraft[0]
    errors = attitude_timeline_errors(sc)
    assert any(message in error for error in errors), errors
    with pytest.raises(ScenarioValidationError):
        scenario.validate()


def test_entries_without_the_mode_are_refused():
    """``attitude_timeline`` is only flown with its mode, so entries on
    another mode are refused rather than silently ignored."""
    scenario = _scenario([_entry()])
    scenario.spacecraft[0].fsw_mode = "hillPoint"
    with pytest.raises(ScenarioValidationError, match="attitude_timeline"):
        scenario.validate()


def test_a_target_or_start_the_scenario_lacks_is_refused():
    """A station, a body or a spacecraft named by an entry must be in the
    scenario; a station pass start needs the station."""
    with pytest.raises(ScenarioValidationError, match="Kiruna"):
        _scenario([_entry(primary=([0.0, 1.0, 0.0], "ground_station:Kiruna"))]).validate()
    with pytest.raises(ScenarioValidationError, match="mars"):
        _scenario([_entry(primary=([0.0, 1.0, 0.0], "body:mars barycenter"))]).validate()
    with pytest.raises(ScenarioValidationError, match="sat-9"):
        _scenario([_entry(primary=([0.0, 1.0, 0.0], "spacecraft:sat-9"))]).validate()
    with pytest.raises(ScenarioValidationError, match="Kiruna"):
        _scenario([_entry(), _entry("pass", "pass_start", ground_station="Kiruna")]).validate()
    _scenario([_entry(), _entry("pass", "pass_start", ground_station="Kiruna")],
              stations=[("Kiruna", 67.86, 20.96)]).validate()


# -- the reference's mathematics ------------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_triad_puts_the_primary_axis_on_its_target_and_the_secondary_in_its_plane():
    """[RN] maps the primary body axis exactly onto the primary target, and
    the secondary axis into the plane of the two targets, on the secondary
    target's side."""
    from spacemissionstudio.engine.attitude_timeline import triad_dcm, unit

    rng = np.random.default_rng(7)
    for _ in range(50):
        p_b, s_b, p_n, s_n = (unit(rng.normal(size=3)) for _ in range(4))
        dcm = triad_dcm(p_b, s_b, p_n, s_n)
        assert dcm @ dcm.T == pytest.approx(np.eye(3), abs=1e-12)
        assert np.linalg.det(dcm) == pytest.approx(1.0)
        assert dcm.T @ p_b == pytest.approx(p_n, abs=1e-12)
        s_in_n = dcm.T @ s_b
        normal = unit(np.cross(p_n, s_n))
        assert float(s_in_n @ normal) == pytest.approx(0.0, abs=1e-12)
        assert float(np.cross(p_n, s_in_n) @ normal) >= 0.0


@pytest.mark.requires_basilisk
def test_the_rate_of_a_steady_rotation_is_found():
    """A frame turning at a steady rate about a fixed axis gives that rate
    (in N) from two of its DCMs."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    from spacemissionstudio.engine.attitude_timeline import rate_from_dcms

    omega_n = np.array([0.01, -0.02, 0.005])  # [rad/s]
    start = np.asarray(rbk.MRP2C([0.1, 0.2, -0.3]))
    span = 1.0  # [s]
    # d[RN]/dt = -[RN][omega_N x], so over the span [RN] gains the DCM of the principal rotation omega_N * span.
    after = start @ np.asarray(rbk.PRV2C(list(omega_n * span)))
    assert rate_from_dcms(start, after, span) == pytest.approx(omega_n, rel=1e-6, abs=1e-12)


@pytest.mark.requires_basilisk
def test_events_start_their_entries_and_the_last_started_is_in_force():
    """Eclipse and pass edges start their entries, a time entry starts once,
    and nothing starts on the first step (there is no edge yet)."""
    from types import SimpleNamespace

    from spacemissionstudio.engine import attitude_timeline

    class Feed:
        def __init__(self, **values):
            self.payload = SimpleNamespace(**values)

        def isLinked(self):
            return True

        def isWritten(self):
            return True

        def __call__(self):
            return self.payload

    entries = [_entry(), _entry("night", "eclipse_entry"), _entry("day", "eclipse_exit"),
               _entry("pass", "pass_start", ground_station="Kiruna"), _entry("late", "time", 30.0)]
    module = attitude_timeline.AttitudeTimelineReference("probe", entries, 3.986e14)
    eclipse, access = Feed(shadowFactor=1.0), Feed(hasAccess=0)
    module.eclipseInMsg = eclipse
    module.accessInMsgs = {"Kiruna": access}
    state = attitude_timeline._State([7.0e6, 0.0, 0.0], [0.0, 7.5e3, 0.0], [0.0] * 3, [0.0] * 3)
    steps = []
    for t, shadow, seen in ((0.0, 0.0, 0), (10.0, 0.0, 0), (20.0, 1.0, 0), (25.0, 1.0, 1), (30.0, 1.0, 1),
                            (40.0, 0.2, 1)):
        eclipse.payload.shadowFactor, access.payload.hasAccess = shadow, seen
        module._update_active(t, state)
        steps.append(entries[module.active].name)
    assert steps == ["nadir", "nadir", "day", "pass", "late", "night"]


# -- runs -----------------------------------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_nadir_with_the_orbit_normal_flies_as_hill_pointing():
    """-X at nadir and +Z toward the orbit normal is the Hill frame: the
    run's attitude is hillPoint's to 1e-5 (the reference's rate comes
    from a central difference, hillPoint's from its formula)."""
    from spacemissionstudio.engine.service import SimulationService

    timeline = _scenario([_entry()], duration_s=600.0)
    hill = _scenario([_entry()], duration_s=600.0)
    hill.spacecraft[0].fsw_mode, hill.spacecraft[0].attitude_timeline = "hillPoint", []
    a, b = (SimulationService(s).run() for s in (hill, timeline))
    sigma_a, sigma_b = a.series["sat-1.attitude_sigma_BN"].data, b.series["sat-1.attitude_sigma_BN"].data
    assert np.max(np.abs(sigma_a - sigma_b)) < 1e-5
    error = b.series["sat-1.attitude_timeline.primary_error_deg"].data[:, 0]
    assert error[0] > 10.0 and error[-1] < 0.5  # [deg] it starts tipped (template 06) and settles


@pytest.mark.requires_basilisk
def test_eclipse_entries_switch_where_the_eclipse_events_are():
    """Over one orbit, the night entry is in force from eclipse entry to
    eclipse exit, the spans the Events tab shows for the eclipse, within
    one step; each switch is a mode event of its own."""
    from spacemissionstudio.engine import events
    from spacemissionstudio.engine.service import SimulationService

    step = 1.0  # [s]
    entries = [_entry("day", primary=([0.0, 0.0, 1.0], "sun"), secondary=([1.0, 0.0, 0.0], "nadir")),
               _entry("night", "eclipse_entry"),
               _entry("day again", "eclipse_exit", primary=([0.0, 0.0, 1.0], "sun"),
                      secondary=([1.0, 0.0, 0.0], "nadir"))]
    result = SimulationService(_scenario(entries, duration_s=6000.0, step_s=step)).run()
    found = events.extract_events(result)
    eclipses = [e for e in found if e.kind == events.ECLIPSE and e.end_s < 6000.0 - step]
    nights = [e for e in found if e.kind == events.MODE and e.label == "attitude entry 2"]
    assert eclipses and len(nights) == len(eclipses)
    for eclipse, night in zip(eclipses, nights):
        assert night.start_s == pytest.approx(eclipse.start_s, abs=2.0 * step)
        assert night.end_s == pytest.approx(eclipse.end_s, abs=2.0 * step)
    day = result.series["sat-1.attitude_timeline.primary_error_deg"]
    entry = result.series["sat-1.attitude_timeline.entry"].data[:, 0]
    settled = (day.time_s > 900.0) & (entry == 1.0)  # [s] after the first slew
    assert settled.any() and np.nanmax(day.data[settled, 0]) < 1.0  # [deg] +Z on the Sun


def test_renaming_a_station_or_spacecraft_renames_it_in_the_timeline():
    """A station or spacecraft an entry names is a reference: it blocks a
    delete and follows a rename."""
    from spacemissionstudio.schema import references

    scenario = _scenario([_entry(), _entry("pass", "pass_start", ground_station="Kiruna",
                                           primary=([0.0, 1.0, 0.0], "ground_station:Kiruna"))],
                         stations=[("Kiruna", 67.86, 20.96)])
    paths = [r.path for r in references.find_ground_station_references(scenario, "Kiruna")]
    assert paths == ["spacecraft[0] ('sat-1').attitude_timeline[1].ground_station",
                     "spacecraft[0] ('sat-1').attitude_timeline[1].primary_target.name"]
    assert references.rename_ground_station(scenario, "Kiruna", "Esrange") == 2
    entry = scenario.spacecraft[0].attitude_timeline[1]
    assert entry.ground_station == entry.primary_target.name == "Esrange"
    scenario.validate()
