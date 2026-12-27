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
"""How far apart a spacecraft is in two runs (engine.trajectory_difference,
``compare --trajectory``), GMAT review GM-08."""

from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import run_store
from spacemissionstudio.engine import trajectory_difference as trajectories
from spacemissionstudio.engine.results import ResultSet, TimeSeries

A_M = 7.0e6  # [m]
N = np.sqrt(EARTH_GM_M3_S2 / A_M ** 3)  # [rad/s]
SCENARIO = {"name": "t", "epoch_utc": "2030-01-01T00:00:00", "gravity": {"central_body": "earth"},
            "sim_settings": {"duration_days": 0.1}}


def _run(times, ahead_rad=0.0, name="sat") -> ResultSet:
    """A circular orbit ``ahead_rad`` in front of the plain one."""
    times = np.asarray(times, dtype=float)
    u, i = N * times + ahead_rad, np.radians(60.0)
    r = A_M * np.column_stack([np.cos(u), np.sin(u) * np.cos(i), np.sin(u) * np.sin(i)])
    v = A_M * N * np.column_stack([-np.sin(u), np.cos(u) * np.cos(i), np.cos(u) * np.sin(i)])
    result = ResultSet("t")
    result.add(TimeSeries(f"{name}.position_N", times, ("x", "y", "z"), r, "m"))
    result.add(TimeSeries(f"{name}.velocity_N", times, ("x", "y", "z"), v, "m/s"))
    return result


def test_a_spacecraft_ahead_on_the_same_orbit_is_along_track():
    """1 mrad ahead: 7 km along-track, 3.5 m down, nothing across; the
    velocity difference points down (it is the inertial one)."""
    t = np.arange(0.0, 6000.0, 60.0)
    found = trajectories.difference(SCENARIO, _run(t), SCENARIO, _run(t, 1e-3), "sat")
    assert not found.interpolated and found.notes == []
    assert found.position_m == pytest.approx(np.tile([-3.5, 7000.0, 0.0], (len(t), 1)), abs=0.01)
    assert found.velocity_m_s[:, 0] == pytest.approx(-A_M * N * 1e-3, rel=1e-5)
    radial, along, cross, distance = found.figures()
    assert radial.largest < 0.0 and along.rms == pytest.approx(7000.0, abs=0.01) and abs(cross.last) < 1e-3
    assert distance.last == pytest.approx(7000.0, abs=0.01)
    assert trajectories.rows(found)[1][:2] == ("Along-track position", "m")


def test_other_sample_times_are_interpolated_to_a_millimetre():
    """The other run sampled every 47 s, the base every 60 s: the same orbit
    differs by less than 1 mm, and a note says that it is interpolated."""
    t = np.arange(0.0, 6000.0, 60.0)
    found = trajectories.difference(SCENARIO, _run(t), SCENARIO, _run(np.arange(0.0, 6100.0, 47.0)), "sat")
    assert found.interpolated and "interpolated" in found.notes[0]
    assert found.distance_m.max() < 1e-3 and found.speed_m_s.max() < 1e-5


def test_runs_with_other_epochs_compare_at_the_same_dates():
    """The other run starts 600 s later, on the same orbit: no difference,
    over the time both have. With no time in common: refused."""
    t = np.arange(0.0, 6000.0, 60.0)
    later = {**SCENARIO, "epoch_utc": "2030-01-01T00:10:00"}
    found = trajectories.difference(SCENARIO, _run(t), later, _run(t, N * 600.0), "sat")
    assert found.time_s[0] == 600.0 and found.time_s[-1] == t[-1]
    assert found.distance_m.max() < 1e-3 and "time both runs have" in found.notes[0]
    with pytest.raises(trajectories.TrajectoryDifferenceError, match="no time in common"):
        trajectories.difference(SCENARIO, _run(t), {**SCENARIO, "epoch_utc": "2031-01-01T00:00:00"}, _run(t), "sat")


def test_what_cannot_be_compared_is_said():
    """Another central body; a run without the spacecraft's velocity."""
    t = np.arange(0.0, 600.0, 60.0)
    moon = {**SCENARIO, "gravity": {"central_body": "moon"}}
    with pytest.raises(trajectories.TrajectoryDifferenceError, match="earth and moon"):
        trajectories.difference(SCENARIO, _run(t), moon, _run(t), "sat")
    with pytest.raises(trajectories.TrajectoryDifferenceError, match="no states of other"):
        trajectories.difference(SCENARIO, _run(t), SCENARIO, _run(t), "sat", "other")


def test_the_pairs_are_the_same_names_or_the_only_ones():
    """An opened ephemeris names its object as it likes: with one
    spacecraft in each run they are compared all the same."""
    t = [0.0, 60.0]
    one, renamed, two = _run(t), _run(t, name="ISS"), _run(t)
    for series in _run(t, name="b").series.values():
        two.add(series)
    assert trajectories.pairs(one, renamed) == [("sat", "ISS")]
    assert trajectories.pairs(two, one) == [("sat", "sat")] and trajectories.pairs(two, renamed) == []


def test_the_command_prints_and_writes_the_difference(tmp_path, capsys):
    """``compare 1 2 --trajectory --csv DIR`` on two saved runs."""
    from spacemissionstudio.cli import main

    t = np.arange(0.0, 6000.0, 60.0)
    for number, ahead in ((1, 0.0), (2, 1e-3)):
        run_store.save(tmp_path / "runs", number, SCENARIO, _run(t, ahead), SCENARIO["epoch_utc"],
                       datetime(2026, 10, 14, 9, number))
    args = ["compare", "1", "2", "--store", str(tmp_path / "runs")]
    assert main(args) == 0
    assert "Along-track" not in capsys.readouterr().out
    assert main([*args, "--trajectory", "--csv", str(tmp_path / "csv")]) == 0
    assert "Along-track position" in capsys.readouterr().out
    lines = (tmp_path / "csv" / "sat.trajectory_difference.csv").read_text(encoding="utf-8").splitlines()
    assert lines[1].startswith("time_s,radial_m") and len(lines) == 2 + len(t)
    assert float(lines[2].split(",")[2]) == pytest.approx(7000.0, abs=0.01)


def test_the_command_compares_a_run_with_an_ephemeris_file(tmp_path, capsys):
    """``compare FILE.oem 1 --trajectory``: the file's states are the base.
    A file that cannot be read is an error with the reason."""
    from spacemissionstudio.cli import main
    from spacemissionstudio.engine.ccsds_odm import oem_from_result

    t = np.arange(0.0, 6000.0, 60.0)
    path = tmp_path / "other_tool.oem"
    path.write_text(oem_from_result(_run(t, name="ISS"), "2030-01-01T00:00:00Z", "earth", ["ISS"])["ISS"], encoding="utf-8")
    run_store.save(tmp_path / "runs", 1, SCENARIO, _run(t, 1e-3), SCENARIO["epoch_utc"], datetime(2026, 10, 14, 9, 1))
    args = ["--store", str(tmp_path / "runs"), "--trajectory", "--csv", str(tmp_path / "csv")]
    assert main(["compare", str(path), "1", *args]) == 0
    assert "ISS: run 1 from other_tool.oem" in capsys.readouterr().out
    lines = (tmp_path / "csv" / "ISS.trajectory_difference.csv").read_text(encoding="utf-8").splitlines()
    assert float(lines[2].split(",")[2]) == pytest.approx(7000.0, abs=0.01)
    assert main(["compare", str(tmp_path / "none.oem"), "1", *args]) == 1
    assert "none.oem" in capsys.readouterr().err
