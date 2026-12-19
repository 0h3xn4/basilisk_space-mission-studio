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
"""The model analyses after a run (``analyses/run_geometry.py``,
``blinding.py``, ``shading.py``, ``exposure.py``, ``brightness.py``) on
geometry built by hand: blinding cones, a ray to a station through a
panel, array shading, atomic oxygen on a ram plate and sun hours on a
Sun-pointing face, and the brightness of a diffuse sphere and a flat plate
against Hostetler and Cowardin's Lambert sphere and a hand calculation."""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.analyses import blinding, brightness, exposure, shading
from spacemissionstudio.analyses.run_geometry import RunGeometry, mrp_to_dcm, run_geometry
from spacemissionstudio.config import registry
from spacemissionstudio.config.registry import Configuration
from spacemissionstudio.constants import ASTRONOMICAL_UNIT_M, EARTH_EQUATORIAL_RADIUS_M, SOLAR_FLUX_1AU_W_M2
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.model3d.equipment import MountedItem
from spacemissionstudio.model3d.geometry import rotation_matrix
from spacemissionstudio.model3d.raycast import Scene, ScenePart
from spacemissionstudio.schema.scenario import FacetConfig

R = EARTH_EQUATORIAL_RADIUS_M  # [m]
H = 500.0e3  # [m] altitude


def _geometry(sun_direction, n=1, sunlight=1.0, moon_n=None):
    """A spacecraft H above the point (R, 0, 0), attitude identity, the Sun
    1 AU away along ``sun_direction``."""
    t = np.arange(n, dtype=float)
    u = np.asarray(sun_direction, float) / np.linalg.norm(sun_direction)
    position = np.tile([R + H, 0.0, 0.0], (n, 1))
    return RunGeometry("sc", t, position, np.tile(np.eye(3), (n, 1, 1)), np.zeros((n, 3)), R,
                       np.tile(u * ASTRONOMICAL_UNIT_M + position[0], (n, 1)), moon_n, np.full(n, sunlight))


def _item(name, kind="star_tracker", boresight=(0, 0, 1), **kw):
    return MountedItem(name=name, kind=kind, source="equipment", part=kw.pop("part", ""),
                       position_b_m=np.asarray(kw.pop("position", (0.0, 0.0, 0.0)), float),
                       boresight_b=np.asarray(boresight, float), **kw)


def test_mrps_give_basilisks_direction_cosines():
    """sigma = tan(phi/4) e: 90 deg about z maps inertial x to body -y."""
    dcm = mrp_to_dcm(np.array([[0.0, 0.0, math.tan(math.pi / 8.0)]]))[0]
    assert dcm @ np.array([1.0, 0.0, 0.0]) == pytest.approx([0.0, -1.0, 0.0], abs=1e-12)
    assert dcm @ dcm.T == pytest.approx(np.eye(3), abs=1e-12)


def test_a_tracker_is_blinded_inside_its_cones_and_not_in_umbra():
    """Boresight +y; the Sun 29.6 deg off it (inside 30 deg plus its own
    0.27 deg radius) blinds, 30.4 deg does not; in umbra it does not. The
    Earth (centre along -x) 90 deg off +y blinds only with an exclusion
    over 90 deg minus its angular radius; two trackers, one blinded, are
    not all blinded."""
    tracker = _item("st-1", boresight=(0, 1, 0), exclusion_sun_deg=30.0)
    for angle, expected in ((29.6, 1.0), (30.4, 0.0)):
        a = math.radians(angle)
        series, _ = blinding.blinding_series(_geometry([math.sin(a), math.cos(a), 0.0]), [tracker])
        assert series[0].data[0, 0] == expected, angle
    a = math.radians(10.0)
    series, _ = blinding.blinding_series(_geometry([math.sin(a), math.cos(a), 0.0], sunlight=0.0), [tracker])
    assert series[0].data[0, 0] == 0.0
    earth_radius = math.asin(R / (R + H))  # [rad] 68.0 deg
    for exclusion, expected in ((89.0 - math.degrees(earth_radius), 0.0), (91.0 - math.degrees(earth_radius), 1.0)):
        limb = _item("st-2", boresight=(0, 1, 0), exclusion_earth_deg=exclusion)
        series, _ = blinding.blinding_series(_geometry([0, 0, 1]), [limb])
        assert series[0].data[0, 1] == expected, exclusion
    second = _item("st-3", boresight=(0, -1, 0), exclusion_sun_deg=30.0)
    series, notes = blinding.blinding_series(_geometry([0.1, 1.0, 0.0]), [tracker, second])
    by_name = {s.name: s for s in series}
    assert by_name["sc.blinding.st-1"].data[0, 3] == 1.0 and by_name["sc.blinding.all_star_trackers"].data[0, 0] == 0
    assert notes == []
    one = _item("st-4", boresight=(0, 0, 1), exclusion_moon_deg=5.0)
    assert "does not track the Moon" in blinding.blinding_series(_geometry([1, 0, 0]), [one])[1][0]


def test_a_ray_to_the_station_through_a_panel_is_obstructed():
    """The station straight below (-x); a panel across -x blocks the
    antenna's ray; outside the passes nothing is computed (0)."""
    geometry = _geometry([0, 0, 1], n=3)
    result = ResultSet(scenario_name="t")
    result.add(TimeSeries("gs.access_to_sc.has_access", geometry.time_s, ("has_access",), [[1.0], [0.0], [1.0]]))
    result.add(TimeSeries("gs.station.position_N", geometry.time_s, ("x", "y", "z"), np.tile([R, 0, 0], (3, 1))))
    panel = Scene([ScenePart("panel", "panel", {"width": 2.0, "length": 2.0, "thickness": 0.01},
                             rotation_matrix([0.0, 90.0, 0.0]), np.array([-1.0, 0.0, 0.0]))])
    antenna = _item("antenna", kind="antenna", boresight=(-1, 0, 0))
    series = blinding.obstruction_series(result, geometry, antenna, panel, ["gs"])
    assert series[0].data[:, 0].tolist() == [1.0, 0.0, 1.0]
    clear = Scene([ScenePart("panel", "panel", {"width": 2.0, "length": 2.0, "thickness": 0.01}, np.eye(3),
                             np.array([0.0, 0.0, 3.0]))])
    assert blinding.obstruction_series(result, geometry, antenna, clear, ["gs"])[0].data[:, 0].tolist() == [0, 0, 0]


def _box_and_shade():
    """A 1 m cube whose +z face carries cells, and a 1 x 0.5 m panel 1 m
    above half of it (the ray-casting test's configuration)."""
    scene = Scene([ScenePart("bus", "box", {"x": 1.0, "y": 1.0, "z": 1.0}, np.eye(3), np.zeros(3)),
                   ScenePart("shade", "panel", {"width": 0.5, "length": 1.0, "thickness": 0.01}, np.eye(3),
                             np.array([0.25, 0.0, 1.5]))])
    facets = [FacetConfig("bus: +z", 1.0, [0.0, 0.0, 1.0], [0.0, 0.0, 0.5], diffuse_coeff=0.5),
              FacetConfig("bus: -x", 1.0, [-1.0, 0.0, 0.0], [-0.5, 0.0, 0.0], diffuse_coeff=0.5)]
    return shading.FacetLight(scene, facets, 4096)


def test_array_shading_and_its_power_follow_the_hand_calculation():
    """The Sun straight above the cells (+z): half shaded, so 0.3 efficient
    cells of 1 m^2 give S x 0.3 x 0.5 with S at 1 AU; at 60 deg the shadow
    moves off and the power is S x 0.3 x cos 60."""
    light = _box_and_shade()
    cells = _item("cells", kind="solar_cell", part="bus", boresight=(0, 0, 1))
    for sun, shaded, power in (([0, 0, 1], 0.5, SOLAR_FLUX_1AU_W_M2 * 0.3 * 0.5),
                               ([math.sin(math.radians(60)), 0, math.cos(math.radians(60))], 0.0,
                                SOLAR_FLUX_1AU_W_M2 * 0.3 * 0.5)):
        series, notes = shading.shading_series(_geometry(sun), light, [cells], 0.3)
        assert series[0].data[0, 0] == pytest.approx(shaded, abs=0.02)
        assert series[1].data[0, -1] == pytest.approx(power, rel=0.04) and notes == []
    assert shading.shading_series(_geometry([0, 0, 1]), light, [cells], None)[1] == [
        "array shading: no power budget (cell efficiency): the power is not computed"]


def test_atomic_oxygen_on_a_ram_plate_and_sun_hours_on_a_sun_facing_face():
    """A ram-facing 1 m^2 face (-x here, flying along -x) for 3600 s at
    7.6 km/s relative to the air, in 1e-12 kg/m^3 of oxygen: a fluence of
    rho / m_O x v x 3600 s, in 1/cm^2; the Sun straight on +z, unshaded:
    one sun hour on it, none on -x. (No Earth rotation here: the central
    body is not the Earth.)"""
    light = _box_and_shade()
    light.scene = Scene([light.scene.parts[0]])  # no shade
    t = np.linspace(0.0, 3600.0, 61)
    geometry = _geometry([0, 0, 1], n=len(t))
    geometry.time_s = t
    result = ResultSet(scenario_name="t")
    result.add(TimeSeries("sc.atmosphere.density", t, ("density",), np.full((len(t), 1), 1e-12)))
    result.add(TimeSeries("sc.velocity_N", t, ("x", "y", "z"), np.tile([-7600.0, 0.0, 0.0], (len(t), 1))))
    series, notes = exposure.exposure_series(result, geometry, light, "moon")
    for one in series:
        result.add(one)
    rows = {row["face"]: row for row in exposure.totals(result, SimpleNamespace(name="sc"),
                                                        {"bus: -x": ("kapton_h", 3.0e-24)})}
    fluence = 1e-12 / exposure.OXYGEN_ATOM_KG * 7600.0 * 3600.0 * 1e-4  # [1/cm^2]
    assert rows["bus: -x"]["ao_fluence_cm2"] == pytest.approx(fluence, rel=1e-9)
    assert rows["bus: +z"]["ao_fluence_cm2"] == 0.0
    assert rows["bus: -x"]["erosion_um"] == pytest.approx(fluence * 3.0e-24 * 1e4)
    assert rows["bus: +z"]["sun_hours"] == pytest.approx(1.0, rel=1e-9)
    assert rows["bus: -x"]["sun_hours"] == 0.0 and "erosion_um" not in rows["bus: +z"]


class _Unshaded(shading.FacetLight):
    """A convex body: no facet shades another."""

    def shaded(self, direction_b, which=None):
        return np.zeros(len(self.facets) if which is None else len(list(which)))


def _site_result(geometry):
    result = ResultSet(scenario_name="t")
    result.add(TimeSeries("site.station.position_N", geometry.time_s, ("x", "y", "z"),
                          np.tile([R, 0.0, 0.0], (len(geometry.time_s), 1))))
    return result


def _dark_sun(depression_deg):
    """The Sun ``depression_deg`` below the site's horizon (the site's up is
    +x), so the phase angle at the spacecraft overhead is 90 - depression."""
    e = math.radians(depression_deg)
    return [-math.sin(e), math.cos(e), 0.0]


def test_a_diffuse_sphere_is_as_bright_as_the_lambert_sphere():
    """20 000 facets of a 2 m sphere with diffuse coefficient 0.3, the Sun
    10 deg below the horizon (phase 80 deg), 500 km overhead: the magnitude
    of Hostetler and Cowardin's Lambert sphere, within 0.01 mag."""
    count = 20000
    k = np.arange(count) + 0.5
    z = 1.0 - 2.0 * k / count
    phi = math.pi * (1.0 + math.sqrt(5.0)) * k
    normals = np.column_stack([np.sqrt(1 - z * z) * np.cos(phi), np.sqrt(1 - z * z) * np.sin(phi), z])
    facets = [FacetConfig(f"ball: f{i}", 4.0 * math.pi / count, n.tolist(), n.tolist(), diffuse_coeff=0.3)
              for i, n in enumerate(normals)]
    light = _Unshaded(None, facets, 1)
    geometry = _geometry(_dark_sun(10.0))
    series, notes = brightness.brightness_series(_site_result(geometry), geometry, light, [("site", 10.0)], 0.0)
    expected = brightness.lambert_sphere_magnitude(2.0, 0.3, H, math.radians(80.0))
    assert series[0].data[0, 0] == pytest.approx(expected, abs=0.01) and notes == []


def test_a_flat_plate_s_brightness_is_the_hand_calculation():
    """A 1 m^2 plate facing the site (-x), diffuse 0.5, the Sun 10 deg below
    the horizon: ratio = 0.5 x 1 x sin 10 deg x 1 / (pi H^2)."""
    light = _Unshaded(None, [FacetConfig("plate: +z", 1.0, [-1.0, 0.0, 0.0], [0, 0, 0], diffuse_coeff=0.5)], 1)
    geometry = _geometry(_dark_sun(10.0))
    series, _ = brightness.brightness_series(_site_result(geometry), geometry, light, [("site", 10.0)], 0.0)
    ratio = 0.5 * math.sin(math.radians(10.0)) / (math.pi * H ** 2)
    assert series[0].data[0, 0] == pytest.approx(brightness.SUN_MAGNITUDE - 2.5 * math.log10(ratio), abs=1e-9)


def test_the_depression_angle_sets_when_a_site_is_dark():
    """The Sun 10 deg below the horizon: dark by the default (0 deg,
    geometric sunset), not by 12 deg (set in a project configuration); a
    spacecraft in umbra or below the minimum elevation is not seen."""
    name = "analyses.observer_sun_depression_deg"
    light = _Unshaded(None, [FacetConfig("plate: +z", 1.0, [-1.0, 0.0, 0.0], [0, 0, 0], diffuse_coeff=0.5)], 1)
    geometry = _geometry(_dark_sun(10.0))
    result = _site_result(geometry)

    def seen(scenario=None, min_elevation=10.0, geometry=geometry):
        depression = registry.value(name, scenario)
        series, _ = brightness.brightness_series(result, geometry, light, [("site", min_elevation)], depression)
        return bool(np.isfinite(series[0].data[0, 0]))

    assert registry.default(name) == 0.0 and seen()
    assert not seen(SimpleNamespace(configuration=Configuration({name: 12.0})))
    assert seen(SimpleNamespace(configuration=Configuration({name: 8.0})))
    assert not seen(geometry=_geometry(_dark_sun(10.0), sunlight=0.0))
    assert brightness.brightness_series(result, geometry, light, [("nowhere", 0.0)], 0.0)[1] == [
        "brightness: no position recorded for nowhere"]


def test_a_run_without_attitude_has_no_geometry():
    """No attitude series: no run geometry (the analyses say so)."""
    result = ResultSet(scenario_name="t")
    result.add(TimeSeries("sc.position_N", [0.0], ("x", "y", "z"), [[R + H, 0.0, 0.0]]))
    assert run_geometry(result, "sc", "earth") is None


def test_the_analyses_series_give_timeline_events_with_their_traces():
    """A tracker blinded by the Sun for samples 2-4 (and so all trackers),
    the antenna obstructed for 1-2, the spacecraft visible for 5-6 at 4.2
    then 3.9 mag: one event each, found again from its trace, the
    brightest magnitude carried."""
    from spacemissionstudio.engine import events

    result = ResultSet(scenario_name="t")
    t = np.arange(8.0)
    blinded = np.zeros((8, 4))
    blinded[2:5, 0] = blinded[2:5, 3] = 1.0
    result.add(TimeSeries("sat.blinding.st-1", t, ("sun", "earth", "moon", "blinded"), blinded))
    result.add(TimeSeries("sat.blinding.all_star_trackers", t, ("all_blinded",), blinded[:, 3:]))
    result.add(TimeSeries("gs.access_to_sat.antenna_obstructed", t, ("antenna_obstructed",),
                          [[0], [1], [1], [0], [0], [0], [0], [0]]))
    magnitude = np.full((8, 1), np.nan)
    magnitude[5:7, 0] = [4.2, 3.9]
    result.add(TimeSeries("site.brightness_of_sat.visual_magnitude", t, ("visual_magnitude",), magnitude))
    found = {(e.kind, e.label): e for e in events.extract_events(result)}
    assert set(found) == {("blinding", "st-1 blinded"), ("blinding", "all star trackers blinded"),
                          ("obstruction", "antenna obstructed"), ("visible", "visible")}
    assert found[("blinding", "st-1 blinded")].detail == "by sun"
    assert (found[("obstruction", "antenna obstructed")].start_s, found[("obstruction", "antenna obstructed")].other) \
        == (0.5, "gs")
    assert found[("visible", "visible")].quantity("magnitude") == 3.9
    for event in found.values():
        span = events.trace_of(result, event)[0]
        assert (span.input("t_start"), span.input("t_end")) == (event.start_s, event.end_s)


def test_array_shading_casts_no_rays_in_umbra_and_obstruction_takes_the_nearest_sample():
    """In umbra a cell gives no power whatever shades it, so no ray is cast
    (the shaded fraction is 0 there); and a pass time between two samples
    takes the nearer one's position and attitude."""
    from spacemissionstudio.analyses.run_geometry import nearest_sample

    light = _box_and_shade()
    cast = []
    light.scene.face_shading = lambda *args: cast.append(args)
    cells = _item("cells", kind="solar_cell", part="bus", boresight=(0, 0, 1))
    series, _notes = shading.shading_series(_geometry([0, 0, 1], n=3, sunlight=0.0), light, [cells], 0.3)
    assert cast == [] and series[0].data[:, 0].tolist() == [0.0, 0.0, 0.0]
    assert nearest_sample(np.array([0.0, 10.0, 20.0]), np.array([0.0, 4.0, 6.0, 14.0, 20.0])).tolist() == [
        0, 0, 1, 1, 2]


# -- the traces of Results › Model Analyses (TR-R1b-08) -----------------------------------------------------------

def _analysed_run(orbits: float = 2.0):
    """The synthetic run of ``test_disturbance_torques`` (a torque about x
    and z, two wheels) with a blinding, an obstruction and passes, a
    shaded array, exposure on two faces and a site that sees the
    spacecraft for part of the run."""
    from test_disturbance_torques import _synthetic

    from spacemissionstudio.schema.scenario import ActuatorConfig

    period = 6000.0  # [s]
    result, sc = _synthetic(lambda t: np.column_stack([1e-5 * np.sin(2 * np.pi * t / period), 0 * t,
                                                       1e-5 + 0 * t]), period, orbits)
    sc.model = None
    sc.actuators = [ActuatorConfig("reaction_wheel", "rw-z", {"gsHat_B": [0.0, 0.6, 0.8], "maxMomentum": 0.2}),
                    ActuatorConfig("reaction_wheel", "rw-x", {"gsHat_B": [1.0, 0.0, 0.0], "maxMomentum": 0.1})]
    t = result.series["sc.position_N"].time_s
    n = len(t)
    phase = (np.arange(n) % 7).astype(float)
    result.add(TimeSeries("sc.blinding.st", t, ("blinded",), (phase < 2)[:, None].astype(float)))
    result.add(TimeSeries("gs.access_to_sc.has_access", t, ("has_access",), (phase < 4)[:, None].astype(float)))
    result.add(TimeSeries("gs.access_to_sc.antenna_obstructed", t, ("obstructed",), (phase == 1)[:, None].astype(float)))
    result.add(TimeSeries("sc.shading.cells", t, ("shaded",), (phase / 10.0)[:, None]))
    result.add(TimeSeries("sc.exposure.ao_flux", t, ("bus: +x", "bus: -x"),
                          np.column_stack([1e13 + 0 * t, 2e12 * phase])))
    result.add(TimeSeries("sc.exposure.sun_factor", t, ("bus: +x", "bus: -x"), np.column_stack([phase / 6.0, 0 * t])))
    magnitude = np.where(phase < 3, 4.0 + phase, np.nan)  # [mag]
    result.add(TimeSeries("site.brightness_of_sc.visual_magnitude", t, ("magnitude",), magnitude[:, None]))
    return result, sc


def _vector(trace, symbol):
    return np.array([trace.input(f"{symbol}_{axis}") for axis in "xyz"])


def _again(trace):
    """The figure of ``trace``, computed again from its inputs alone."""
    kind = trace.equation_id
    if kind == "analyses.largest_magnitude":
        return float(np.linalg.norm([q.value for q in trace.inputs]))
    if kind == "analyses.time_average":
        return trace.input("J") / trace.input("T")
    if kind == "analyses.window_average":
        span = trace.input("t_1") - trace.input("t_0")
        return " ".join(f"{v:.6g}" for v in _vector(trace, "J") / span)
    if kind == "analyses.gravity_gradient_worst":
        return 3.0 * trace.input("mu") / (2.0 * trace.input("r") ** 3) * (trace.input("I_max") - trace.input("I_min"))
    if kind == "analyses.srp_worst":
        return trace.input("P") * trace.input("A") * (1.0 + trace.input("q")) * trace.input("L")
    if kind == "analyses.aero_worst":
        return trace.input("F") * trace.input("L")
    if kind == "analyses.dipole_worst":
        return trace.input("m") * trace.input("B")
    if kind == "analyses.momentum_per_orbit":
        return abs(trace.input("H_k") - trace.input("H_0"))
    if kind == "analyses.momentum_over_run":
        return abs(trace.input("H_k"))
    if kind == "analyses.wheel_capacity":
        count = len(trace.inputs) // 2
        return sum(trace.input(f"h_{j}") * abs(trace.input(f"g_{j}")) for j in range(1, count + 1))
    if kind == "analyses.share_on":
        return 100.0 * trace.input("n_on") / trace.input("n")
    if kind == "analyses.time_on":
        return trace.inputs[0].value / 60.0
    if kind == "analyses.mean_percent":
        return 100.0 * trace.input("S") / trace.input("n")
    if kind == "analyses.largest_percent":
        return 100.0 * trace.input("s_k")
    if kind == "analyses.integral":
        return trace.input("J") / trace.input("k")
    if kind == "analyses.erosion":
        return trace.input("F") * trace.input("Y") * 1e4
    if kind == "analyses.smallest_sample":
        return trace.input("m_k")
    if kind == "analyses.secular_torque":
        return (trace.input("H_1") - trace.input("H_0")) / (trace.input("t_1") - trace.input("t_0"))
    if kind == "analyses.cyclic_momentum":
        return (trace.input("H_hi") - trace.input("H_lo")) / 2.0
    if kind == "analyses.secular_dipole":
        return trace.input("|T_sec|") / trace.input("B_min")
    if kind == "analyses.wheel_momentum_needed":
        return (1.0 + trace.input("m")) * trace.input("H_cyc")
    if kind == "analyses.time_between_dumps":
        return max(trace.input("H_w") - trace.input("H_need"), 0.0) / trace.input("|T_sec|") / 3600.0
    raise AssertionError(f"no check for {kind}")


def _check_run_traces(report, result):
    """Each trace gives its figure again from its inputs, names a
    catalogue entry, and each input read at one sample is that sample of
    the series it names."""
    from spacemissionstudio.engine import equations

    for key, trace in report.traces.items():
        assert trace.equation_id in equations.EQUATIONS, key
        assert trace.id == f"analyses/{report.spacecraft}/{key}", key
        again = _again(trace)
        if isinstance(trace.value, str):
            assert again == trace.value, key
        else:
            assert again == pytest.approx(trace.value, rel=1e-12, abs=1e-15), key
        for quantity in trace.inputs:
            link = quantity.link
            if link is not None and link.kind == "series" and link.index is not None:
                data = np.asarray(result.series[link.name].data, dtype=float)
                assert data[link.index, link.column] == quantity.value, (key, quantity.name)


def test_each_model_analysis_figure_computes_again_from_its_trace():
    """Two orbits with a torque about x and z, two wheels, and every table:
    each figure of the page has a trace that gives it again from its
    inputs; the tables' values are the traces' values."""
    from spacemissionstudio.analyses import run_analyses

    result, sc = _analysed_run()
    report = run_analyses.report(result, SimpleNamespace(), sc)
    traces = report.traces
    _check_run_traces(report, result)
    budget = report.disturbances
    for source, summary in budget.sources.items():
        assert traces[f"disturbance/{source}/max"].value == summary.max_n_m
        assert traces[f"disturbance/{source}/mean"].value == summary.mean_n_m
    assert traces["disturbance/gravity_gradient/analytic_worst"].value == \
        budget.sources["gravity_gradient"].analytic_worst_n_m
    for i, axis in enumerate("xyz"):
        assert traces[f"momentum/needed/{axis}"].value == pytest.approx(budget.required_momentum_n_m_s()[i])
        assert traces[f"momentum/wheels/{axis}"].value == pytest.approx(budget.wheel_capacity_n_m_s[i])
    assert traces["momentum/needed/z"].value == pytest.approx(0.06, rel=1e-9)
    assert traces["momentum/max"].value == budget.momentum_max_n_m_s
    assert traces["blinding/st/percent"].value == report.blinding[0]["blinded_percent"]
    assert traces["blinding/st/minutes"].value == report.blinding[0]["blinded_minutes"]
    assert traces["obstruction/gs/pass_minutes"].value == report.obstruction[0]["pass_minutes"]
    assert traces["obstruction/gs/obstructed_minutes"].value == report.obstruction[0]["obstructed_minutes"]
    assert traces["shading/cells/mean"].value == pytest.approx(report.shading[0]["mean_shaded_percent"])
    assert traces["shading/cells/max"].value == pytest.approx(report.shading[0]["max_shaded_percent"])
    faces = {row["face"]: row for row in report.exposure}
    assert traces["exposure/bus: -x/ao_fluence"].value == faces["bus: -x"]["ao_fluence_cm2"]
    assert traces["exposure/bus: +x/sun_hours"].value == faces["bus: +x"]["sun_hours"]
    assert traces["brightness/site/brightest"].value == report.brightness[0]["brightest_mag"] == 4.0
    assert traces["brightness/site/visible_minutes"].value == report.brightness[0]["visible_minutes"]
    shading = traces["shading/cells/max"].inputs[0].link
    assert (shading.kind, shading.name, shading.column) == ("series", "sc.shading.cells", 0)


def test_a_run_shorter_than_an_orbit_traces_the_momentum_over_the_run():
    """Half an orbit: the momentum needed is the largest over the run, and
    the orbit average is over the run."""
    from spacemissionstudio.analyses import run_analyses

    result, sc = _analysed_run(orbits=0.5)
    report = run_analyses.report(result, SimpleNamespace(), sc)
    assert report.traces["momentum/needed/z"].equation_id == "analyses.momentum_over_run"
    _check_run_traces(report, result)


def test_an_eroding_face_traces_its_depth_from_its_fluence():
    """A face whose material has an erosion yield: its depth is the
    fluence times the yield, and the fluence's trace is named."""
    from spacemissionstudio.analyses import run_analyses

    result, sc = _analysed_run()
    report = run_analyses.RunReport("sc", exposure=exposure.totals(result, sc, {"bus: +x": ("kapton", 3.0e-24)}))
    traces = run_analyses._traces(report, result, sc, {"bus: +x": ("kapton", 3.0e-24)})
    erosion = traces["exposure/bus: +x/erosion"]
    assert erosion.value == pytest.approx(report.exposure[0]["erosion_um"]) and erosion.input("Y") == 3.0e-24
    assert erosion.inputs[0].source == "trace: analyses/sc/exposure/bus: +x/ao_fluence"
    assert _again(erosion) == pytest.approx(erosion.value)
