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

"""Plot views in other frames (slices TR-R4-17, TR-R4-18): a state vector
recorded in N shown Earth-fixed (ECEF) or on the orbit frame (RTN)."""

from spacemissionstudio.engine import plot_frames

_EPOCH = "2026-03-01T00:00:00Z"
_MU = 3.986004418e14  # [m^3/s^2]


def _series(name, t, data, units="m"):
    from spacemissionstudio.engine.results import TimeSeries

    return TimeSeries(name, t, ("x", "y", "z"), data, units=units)


def _circular_orbit(t, radius_m=7.0e6):
    """Position [m] and velocity [m/s] of an equatorial circular orbit."""
    import numpy as np

    rate = (_MU / radius_m ** 3) ** 0.5  # [rad/s]
    position = radius_m * np.column_stack([np.cos(rate * t), np.sin(rate * t), np.zeros_like(t)])
    velocity = radius_m * rate * np.column_stack([-np.sin(rate * t), np.cos(rate * t), np.zeros_like(t)])
    return position, velocity


def test_plot_frame_names_say_the_frame_and_skip_series_not_in_n():
    """A vector in N is shown as ..._ECEF or ..._RTN; other series and the
    recorded view have no framed name."""
    assert plot_frames.plot_frame_name("sat.position_N", "ecef") == "sat.position_ECEF"
    assert plot_frames.plot_frame_name("sat.velocity_N", "rtn") == "sat.velocity_RTN"
    assert plot_frames.plot_frame_name("sat.impulsive_burn.delta_v_N", "rtn") == "sat.impulsive_burn.delta_v_RTN"
    assert plot_frames.plot_frame_name("sat.position_N", "recorded") is None
    assert plot_frames.plot_frame_name("sat.body_rate_omega_BN_B", "ecef") is None
    assert plot_frames.plot_frame_name("sat.orbit_elements.sma", "rtn") is None
    assert plot_frames.PLOT_FRAMES == ("recorded", "ecef", "rtn")


def test_the_fast_earth_fixed_frame_matches_the_runs_earth_orientation():
    """The hourly-interpolated ITRS is within 1e-10 of ERFA's c2t06a
    (operations.geometry.earth_dcm) over 30 days."""
    import numpy as np

    from spacemissionstudio.operations import geometry

    t = np.arange(0.0, 30 * 86400.0, 600.0)  # [s]
    fast = plot_frames.earth_fixed_dcm(_EPOCH, t)
    assert np.abs(fast - geometry.earth_dcm(_EPOCH, t)).max() < 1e-10
    assert np.allclose(np.einsum("nij,nkj->nik", fast, fast), np.eye(3), atol=1e-12)


def test_without_iers_files_the_earth_fixed_frame_is_iau_earth(monkeypatch):
    """No IERS files covering the run: IAU_EARTH, as the run then flies in."""
    import numpy as np

    from spacemissionstudio.engine import earth_orientation
    from spacemissionstudio.operations import geometry

    monkeypatch.setattr(earth_orientation, "covering", lambda *_args: [])
    t = np.arange(0.0, 86400.0, 600.0)  # [s]
    assert np.array_equal(plot_frames.earth_fixed_dcm(_EPOCH, t), geometry.iau_earth_dcm(_EPOCH, t))
    assert plot_frames.earth_fixed_dcm(_EPOCH, np.zeros(0)).shape == (0, 3, 3)


def test_a_point_fixed_on_the_earth_stands_still_in_ecef():
    """A geostationary point, recorded in N, is a constant position and a
    zero velocity in the Earth-fixed view (the omega x r term)."""
    import numpy as np

    from spacemissionstudio.operations import geometry

    t = np.arange(0.0, 2 * 86400.0, 60.0)  # [s]
    fixed = np.array([42164.0e3, 0.0, 0.0])  # [m]
    dcm = geometry.earth_dcm(_EPOCH, t)
    position = np.einsum("nji,j->ni", dcm, fixed)
    step_s = 30.0  # [s] round-off and truncation of the difference each under 1e-5 m/s
    rate = (geometry.earth_dcm(_EPOCH, t + step_s, t.max() + step_s)
            - geometry.earth_dcm(_EPOCH, t - step_s, t.max() + step_s)) / (2.0 * step_s)
    velocity = np.einsum("nji,j->ni", rate, fixed)
    assert np.linalg.norm(velocity, axis=1).min() > 3000.0  # [m/s] it moves in N
    series = {"geo.position_N": _series("geo.position_N", t, position),
              "geo.velocity_N": _series("geo.velocity_N", t, velocity, "m/s")}
    shown_position = plot_frames.in_plot_frame(series, "geo.position_N", "ecef", epoch_utc=_EPOCH)
    shown_velocity = plot_frames.in_plot_frame(series, "geo.velocity_N", "ecef", epoch_utc=_EPOCH)
    assert shown_position.name == "geo.position_ECEF" and shown_position.units == "m"
    assert np.abs(shown_position.data - fixed).max() < 0.01  # [m]
    assert np.abs(shown_velocity.data).max() < 1e-4  # [m/s]
    assert shown_velocity.columns == ("x", "y", "z")


def test_a_circular_orbit_in_rtn_is_radius_and_along_track_speed():
    """Position (r, 0, 0) and velocity (0, v, 0) on the orbit frame; a burn
    along the velocity is all along-track."""
    import numpy as np

    t = np.arange(0.0, 6000.0, 10.0)  # [s]
    position, velocity = _circular_orbit(t)
    burns_t = t[::100]
    delta_v = 2.0 * velocity[::100] / np.linalg.norm(velocity[::100], axis=1, keepdims=True)  # [m/s] 2 m/s prograde
    series = {"sat.position_N": _series("sat.position_N", t, position),
              "sat.velocity_N": _series("sat.velocity_N", t, velocity, "m/s"),
              "sat.impulsive_burn.delta_v_N": _series("sat.impulsive_burn.delta_v_N", burns_t, delta_v, "m/s"),
              "sat.impulsive_burn.position_at_burn_N": _series("sat.impulsive_burn.position_at_burn_N", burns_t,
                                                               position[::100]),
              "sat.impulsive_burn.velocity_before_burn_N": _series("sat.impulsive_burn.velocity_before_burn_N",
                                                                   burns_t, velocity[::100], "m/s")}
    speed = np.linalg.norm(velocity[0])  # [m/s]
    rtn_position = plot_frames.in_plot_frame(series, "sat.position_N", "rtn")
    rtn_velocity = plot_frames.in_plot_frame(series, "sat.velocity_N", "rtn")
    rtn_burn = plot_frames.in_plot_frame(series, "sat.impulsive_burn.delta_v_N", "rtn")
    assert rtn_position.columns == ("r", "t", "n")
    assert np.allclose(rtn_position.data, [7.0e6, 0.0, 0.0], atol=1e-6)
    assert np.allclose(rtn_velocity.data, [0.0, speed, 0.0], atol=1e-9)
    assert rtn_burn.name == "sat.impulsive_burn.delta_v_RTN"
    assert np.allclose(rtn_burn.data, [0.0, 2.0, 0.0], atol=1e-12)


def test_a_frame_that_does_not_apply_gives_no_series():
    """ECEF needs an Earth-centred run with an epoch; RTN needs the
    spacecraft's velocity at the same samples; a velocity in ECEF needs the
    position at the same samples."""
    import numpy as np

    t = np.arange(0.0, 600.0, 10.0)  # [s]
    position, velocity = _circular_orbit(t)
    series = {"sat.position_N": _series("sat.position_N", t, position),
              "sat.velocity_N": _series("sat.velocity_N", t[:-1], velocity[:-1], "m/s"),
              "berlin.station.position_N": _series("berlin.station.position_N", t, position)}
    assert plot_frames.in_plot_frame(series, "sat.position_N", "ecef", epoch_utc=_EPOCH, central_body="mars") is None
    assert plot_frames.in_plot_frame(series, "sat.position_N", "ecef", epoch_utc=None) is None
    assert plot_frames.in_plot_frame(series, "sat.velocity_N", "ecef", epoch_utc=_EPOCH) is None  # other samples
    assert plot_frames.in_plot_frame(series, "sat.position_N", "rtn") is None  # velocity at other samples
    assert plot_frames.in_plot_frame(series, "berlin.station.position_N", "rtn") is None  # no velocity
    assert plot_frames.in_plot_frame(series, "berlin.station.position_N", "ecef", epoch_utc=_EPOCH) is not None
    assert plot_frames.in_plot_frame(series, "sat.position_N", "recorded") is None
    assert plot_frames.in_plot_frame(series, "missing.position_N", "rtn") is None


def test_a_framed_csv_says_its_frame_and_where_it_came_from():
    """The CSV of a plot in another frame names itself, drops the recorded
    frame line and says it was computed for the plot."""
    comments = ["SpaceMissionStudio result series sat.position_N, unit m", "time_s: TDB seconds since t0",
                "frame: N (inertial)"]
    lines = plot_frames.plot_frame_comments(comments, "sat.position_N", "sat.position_RTN", "rtn")
    assert lines[0] == "SpaceMissionStudio plot series sat.position_RTN, unit m"
    assert not any(line.startswith("frame: N") for line in lines)
    assert lines[-1].startswith("frame: H (orbit frame RTN") and lines[-1].endswith("from sat.position_N")


def test_a_state_vector_in_another_frame_has_its_own_title_and_columns():
    """Plot frames (slice TR-R4-19): ..._ECEF and ..._RTN series say their
    frame in the title; RTN columns are radial, along-track and normal."""
    import numpy as np

    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.plot_categories import categorize

    def display(name, columns=("x", "y", "z")):
        return categorize(name, TimeSeries(name, np.zeros(1), columns, np.zeros((1, 3)), units="m"))

    ecef = display("sat.position_ECEF")
    assert ecef.title == "Position, Earth-fixed (ECEF)" and ecef.unit == "m" and ecef.columns["x"] == "X"
    rtn = display("sat.velocity_RTN", ("r", "t", "n"))
    assert rtn.title == "Velocity, Orbit Frame (RTN)" and rtn.unit == "m/s"
    assert rtn.columns == {"r": "Radial (R)", "t": "Along-track (T)", "n": "Normal (N)"}
    assert display("sat.impulsive_burn.delta_v_RTN").title == "Impulsive Burn Delta-V, Orbit Frame (RTN)"
    assert display("berlin.station.position_ECEF").title == "Station Position, Earth-fixed (ECEF)"
    assert display("ephemeris.moon.position_ECEF").standalone_title
