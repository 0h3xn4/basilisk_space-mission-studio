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
"""The links, the power and the coverage (cases LNK-02 to LNK-05, PWR-01,
COV-01 and COV-02): the app against TAT-C, CS Group's Orekit and ITU-Rpy."""

from datetime import datetime, timedelta

import numpy as np
import pytest
from external_cases import BUDGETS, COVERAGE, CROSSLINK, ENERGY, GASES, OUTAGE, PAYLOAD_COVERAGE, STATION
from external_check import agrees, at, cartesian, fly, reference, scenario, series, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


def test_link_budgets_agree_with_tat_c():
    """LNK-02: free-space loss, C/N0, Eb/N0 and the margin."""
    from spacemissionstudio.engine.link_budget import link_budget_breakdown
    from spacemissionstudio.schema.scenario import GroundStationConfig, RFLinkConfig

    ours = []
    for case in BUDGETS:
        link = RFLinkConfig(case["power_w"], case["frequency_hz"], case["rate_bps"], case["tx_gain_dbi"],
                            implementation_loss_db=0.0, required_ebno_db=0.0)
        station = GroundStationConfig("station", 0.0, 0.0, rx_antenna_gain_dbi=case["rx_gain_dbi"],
                                      system_noise_temp_k=case["noise_k"])
        found = link_budget_breakdown(case["range_m"], link, station)
        ours.append([found.fspl_db, found.cn0_db_hz, found.ebno_db])
        assert found.margin_db == pytest.approx(found.ebno_db)
    theirs = reference("tatc_links")["results"]["rows"]
    for k, what in enumerate(("free-space loss", "carrier to noise density", "energy per bit to noise density")):
        agrees("LNK-02", what, worst(np.array(ours)[:, k], np.array(theirs)[:, k]), 1e-3, "dB")


def test_the_loss_in_the_air_agrees_with_itu_rpy(real_itu_part1):
    """LNK-03: ITU-R P.676-13, Annex 2, in two programs."""
    from spacemissionstudio.engine import gaseous_attenuation as gases

    part1 = gases.load_part1()
    rows = np.array(reference("itur_gases")["results"]["rows"])
    ours = np.array([[gases.slant_path_db(gases.zenith(f * 1e9, gases.Surface(*row[:3]), part1), row[3])
                      for f in GASES["frequencies_ghz"]] for row in rows])
    agrees("LNK-03", "loss in the gases of the air (relative)", np.abs(ours / rows[:, 4:] - 1.0).max(), 1e-6, "-")


def test_a_link_between_two_spacecraft_agrees_with_orekit():
    """LNK-04: range, travel time, change of the frequency, and when the Earth is in the way."""
    import copy

    from spacemissionstudio.schema.links import LinkConfig

    made = scenario(epoch_utc=CROSSLINK["epoch_utc"], **cartesian(*CROSSLINK["first"]),
                    **{"sim_settings.duration_days": CROSSLINK["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": 10.0})
    other = copy.deepcopy(made.spacecraft[0])
    other.name = "sat-2"
    other.orbit.position_km, other.orbit.velocity_km_s = (list(x) for x in CROSSLINK["second"])
    made.spacecraft.append(other)
    made.links = [LinkConfig("across", "sat-1", "sat-2", CROSSLINK["frequency_hz"], 20.0, 20.0, 30.0)]
    result, theirs = fly(made), reference("orekit_crosslink")["results"]
    rows = np.array(theirs["rows"])
    for k, (name, tolerance, unit) in enumerate((("light_time", 1e-8, "s"), ("range", 1.0, "m"), ("doppler", 0.01, "Hz"))):
        times, values = series(result, f"link.across.{name}")
        agrees("LNK-04", f"{name.replace('_', ' ')} between two spacecraft",
               worst(np.ravel(at(times, values, rows[:, 0])), rows[:, k + 1]), tolerance, unit)
    times, seen = series(result, "link.across.in_view")
    change = np.flatnonzero(np.diff(np.ravel(seen)))
    wanted = np.array(theirs["view"])
    assert np.array_equal(np.ravel(seen)[change + 1], wanted[:, 1])
    agrees("LNK-04", "start and end of the view between two spacecraft", worst(times[change + 1], wanted[:, 0]), 10.1, "s")
    times, volume = series(result, "link.across.data_volume")
    edges = np.concatenate([[0.0], wanted[:, 0]])
    in_view_s = sum(b - a for a, b in zip(edges[::2], edges[1::2], strict=True))
    agrees("LNK-04", "data sent between two spacecraft (relative to the rate times the view)",
           abs(float(volume[-1, 0]) / (made.links[0].data_rate_bps * in_view_s) - 1.0), 0.005, "-")


def test_the_data_sent_to_the_ground_agrees_with_orekits_passes(real_earth_orientation):
    """LNK-06: the data that arrives at a station, and the data that stays on board."""
    from spacemissionstudio.schema.scenario import (
        DataHandlingConfig,
        GroundStationConfig,
        InstrumentConfig,
        RFLinkConfig,
    )

    made = scenario(**{"epoch_utc": STATION["epoch_utc"], **cartesian(STATION["r_km"], STATION["v_km_s"]),
                       "sim_settings.duration_days": STATION["hours"] / 24.0, "sim_settings.dynamics_task_rate_s": 10.0})
    made.ground_stations = [GroundStationConfig("berlin", STATION["latitude_deg"], STATION["longitude_deg"],
                                                STATION["height_m"], STATION["min_elevation_deg"],
                                                rx_antenna_gain_dbi=45.0, system_noise_temp_k=150.0)]
    made.spacecraft[0].rf_link = RFLinkConfig(5.0, STATION["frequency_hz"], 1e7, 10.0)
    made.spacecraft[0].data_handling = DataHandlingConfig(1000.0, [InstrumentConfig("camera", 1e6, 0.0, 100.0)])
    result = fly(made)
    passes = np.array(reference("orekit_station")["results"]["passes"])
    wanted = 1e7 * np.diff(passes).sum()
    sent = float(series(result, "sat-1.data_handling.data_downlinked")[1][-1, 0])
    agrees("LNK-06", "data sent to the ground (relative to the rate times the passes)", abs(sent / wanted - 1.0), 0.01, "-")
    stored = float(series(result, "sat-1.data_handling.stored")[1][-1, 0])
    left = 100e9 + 1e6 * STATION["hours"] * 3600.0 - wanted
    agrees("LNK-06", "data left on board (relative)", abs(stored / left - 1.0), 0.01, "-")


def test_sun_outages_agree_with_orekit(real_earth_orientation):
    """LNK-05: the days and the times of the outages of a geostationary satellite."""
    from spacemissionstudio.analyses.sun_outage import of_geostationary
    from spacemissionstudio.schema.scenario import GroundStationConfig

    stations = [GroundStationConfig(name, *place, rx_antenna_gain_dbi=40.0) for name, place in OUTAGE["stations"].items()]
    found = of_geostationary(stations, OUTAGE["longitude_deg"], OUTAGE["epoch_utc"], OUTAGE["days"],
                             angle_deg=OUTAGE["angle_deg"])
    theirs = reference("orekit_outages")["results"]
    for station in stations:
        ours = np.array([[x.start_s, x.end_s, x.angle_deg] for x in found.outages if x.station == station.name])
        wanted = np.array(theirs[station.name])
        agrees("LNK-05", "start and end of Sun outages", worst(ours[:, :2], wanted[:, :2]), 1.0, "s")
        agrees("LNK-05", "smallest angle to the Sun", worst(ours[:, 2], wanted[:, 2]), 0.01, "deg")


def _sgp4_run(case):
    """The path of a case's TLE each minute, as a run has it."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.engine.tle import state_at

    times = np.arange(0.0, case["days"] * 86400.0 + 1.0, 60.0)
    start = datetime.fromisoformat(case["epoch_utc"])
    states = [state_at(*case["tle"], (start + timedelta(seconds=float(t))).isoformat()) for t in times]
    return ResultSet("coverage", {name: TimeSeries(name, times, ("x", "y", "z"), np.array(data), units=unit)
                                  for name, data, unit in (("sat-1.position_N", [s.r_m for s in states], "m"),
                                                           ("sat-1.velocity_N", [s.v_m_s for s in states], "m/s"))})


def test_coverage_agrees_with_tat_c(real_earth_orientation):
    """COV-01: each access of 46 places, on the same path of the spacecraft (SGP4, ORB-20)."""
    from spacemissionstudio.analyses.coverage import Look, Region, of_run

    made, result = scenario(epoch_utc=COVERAGE["epoch_utc"]), _sgp4_run(COVERAGE)
    found = of_run(result, made, Look(elevation_deg=COVERAGE["elevation_deg"]), Region(cell_deg=COVERAGE["cell_deg"]))
    rows = reference("tatc_coverage")["results"]["rows"]
    spans = [np.reshape(row[2], (-1, 2)) for row in rows]
    assert np.allclose(found.cells.latitude_deg, [r[0] for r in rows]) and np.allclose(found.cells.longitude_deg, [r[1] for r in rows])
    gaps = [s[1:, 0] - s[:-1, 1] for s in spans]
    ends = COVERAGE["days"] * 86400.0
    agrees("COV-01", "number of accesses of each place", np.abs(found.accesses - [len(s) for s in spans]).max(), 0.0, "-")
    agrees("COV-01", "time in view of each place in 5 days", worst(found.in_view_s, [np.diff(s).sum() for s in spans]), 5.0, "s")
    agrees("COV-01", "mean gap of each place", worst(found.mean_gap_s, [g.mean() for g in gaps]), 2.0, "s")
    longest = [max(g.max(), s[0, 0], ends - s[-1, 1]) for g, s in zip(gaps, spans, strict=True)]
    agrees("COV-01", "longest gap of each place", worst(found.longest_gap_s, longest), 2.0, "s")


def _payload(name: str, case: dict):
    """A payload of COV-02 as Scenario › Payloads has it."""
    from spacemissionstudio.schema import payloads as schema

    made = schema.PayloadConfig(name, boresight_b=list(case["look"]), along_b=list(case["along"]))
    if "beam_deg" in case:
        made.kind, made.receiver = "receiver", schema.ReceiverConfig(beam_deg=case["beam_deg"], min_elevation_deg=case["elevation_deg"])
    elif "length_m" in case:
        made.kind, made.radar = "radar", schema.RadarConfig(frequency_ghz=case["frequency_ghz"], antenna_length_m=case["length_m"],
                                                            antenna_height_m=case["height_m"])
    else:
        across, along = case["pixels"]
        camera = {"scan": "line" if along == 1 else "frame", "integration_ms": 1.0, "pixels_across": across, "pixels_along": along,
                  "pixel_pitch_um": case["pitch_um"], "focal_length_mm": case["focal_mm"]}
        if "sun_deg" in case:
            made.optical = schema.OpticalConfig(min_sun_elevation_deg=case["sun_deg"], **camera)
        else:
            made.kind, made.infrared = "infrared", schema.InfraredConfig(**camera)
    return made


def test_payload_coverage_agrees_with_orekit(real_earth_orientation):
    """COV-02: each access of 17 places in ten days by two cameras, a radar and a receiver that look in several
    directions. The body's z axis points to the centre of the Earth, as Orekit's attitude has it."""
    from spacemissionstudio.analyses.coverage import Look, Region, of_run
    from spacemissionstudio.engine.attitude import dcm_to_mrp
    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.schema.payloads import PayloadsConfig

    case = PAYLOAD_COVERAGE
    made, result = scenario(epoch_utc=case["epoch_utc"]), _sgp4_run(case)
    r, v = (result.series[f"sat-1.{part}_N"].data for part in ("position", "velocity"))
    down = -r / np.linalg.norm(r, axis=1)[:, None]
    right = np.cross(down, v)
    right /= np.linalg.norm(right, axis=1)[:, None]
    turns = np.stack([np.cross(right, down), right, down], axis=1)
    result.add(TimeSeries("sat-1.attitude_sigma_BN", result.series["sat-1.position_N"].time_s, ("1", "2", "3"),
                          np.array([dcm_to_mrp(turn) for turn in turns]), "-"))
    made.payloads = PayloadsConfig(items=[_payload(name, one) for name, one in case["payloads"].items()])
    made.validate()
    worst_of = {"first": [], "view": [], "mean": [], "longest": []}
    missed = 0
    for name, rows in reference("orekit_payloads")["results"].items():
        found = of_run(result, made, Look(case["elevation_deg"], payload=name), Region(*case["region"], case["cell_deg"]))
        assert np.allclose(found.cells.latitude_deg, [row[0] for row in rows]) and np.allclose(found.cells.longitude_deg, [row[1] for row in rows])
        spans = [np.reshape(row[2], (-1, 2)) for row in rows]
        missed += int(np.abs(found.accesses - [len(s) for s in spans]).sum())
        for k, s in enumerate(spans):
            if len(s) != found.accesses[k] or not len(s):
                continue
            gaps = s[1:, 0] - s[:-1, 1]
            worst_of["first"].append(found.first_s[k] - s[0, 0])
            worst_of["view"].append(found.in_view_s[k] - np.diff(s).sum())
            worst_of["longest"].append(found.longest_gap_s[k] - max(gaps.max(initial=0.0), s[0, 0], case["days"] * 86400.0 - s[-1, 1]))
            if len(gaps):
                worst_of["mean"].append(found.mean_gap_s[k] - gaps.mean())
    agrees("COV-02", "accesses missed or too many, of all places and payloads", missed, 0.0, "-")
    for key, quantity in (("first", "first access of each place"), ("view", "time in view of each place in 10 days"),
                          ("mean", "mean gap of each place"), ("longest", "longest gap of each place")):
        agrees("COV-02", quantity, np.abs(worst_of[key]).max(), 2.0, "s")


def test_the_battery_agrees_with_tat_c():
    """PWR-01: panel, load and battery through eight eclipses; a battery that gets full."""
    from spacemissionstudio.operations.geometry import erfa_sun
    from spacemissionstudio.schema.scenario import PowerConfig

    line1, line2 = ENERGY["tle"]
    made = scenario(epoch_utc=ENERGY["epoch_utc"], **{"sim_settings.duration_days": ENERGY["hours"] / 24.0,
                       "sim_settings.dynamics_task_rate_s": 10.0, "sat.orbit.type": "tle", "sat.orbit.tle_line1": line1, "sat.orbit.tle_line2": line2,
                       "gravity.central_body_degree": 2, "gravity.third_body_perturbers": ["sun"]})
    sun = np.ravel(erfa_sun(ENERGY["epoch_utc"], np.array([ENERGY["hours"] * 1800.0])))
    made.spacecraft[0].power = PowerConfig(ENERGY["area_m2"], ENERGY["efficiency"], list(sun / np.linalg.norm(sun)),
                                           ENERGY["load_w"], ENERGY["battery_wh"], ENERGY["initial"])
    result, theirs = fly(made), reference("tatc_energy")
    rows = np.array(theirs["results"]["states"])
    times, charge = series(result, "sat-1.battery_charge")
    unit = result.series["sat-1.battery_charge"].units
    share = np.ravel(charge) / {"W*hr": 1.0, "J": 3600.0, "W*s": 3600.0}[unit] / ENERGY["battery_wh"]
    ours = np.interp(rows[:, 0], times, share)
    agrees("PWR-01", "charge of the battery over 12 hours (share of its capacity)", worst(ours, rows[:, 1]), 0.01, "-")
