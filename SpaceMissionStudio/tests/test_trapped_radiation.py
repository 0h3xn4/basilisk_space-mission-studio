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
"""The trapped radiation along a run's orbit (analyses.trapped_radiation),
idea I42-15: made-up runs on known orbits, so no Basilisk is needed."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio.analyses import trapped_radiation as belts
from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine import radiation_belts
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema.scenario import (GravityConfig, OrbitIC, Scenario, SimSettings, SpacecraftConfig)

RADIUS_M = 6378137.0  # [m]


def _scenario(epoch="2026-03-20T12:00:00") -> Scenario:
    return Scenario(name="belts", epoch_utc=epoch, gravity=GravityConfig(central_body="earth"),
                    spacecraft=[SpacecraftConfig(name="sat", orbit=OrbitIC(
                        type="classical_elements", semi_major_axis_km=6878.0, eccentricity=0.0, inclination_deg=51.6,
                        raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))],
                    sim_settings=SimSettings(duration_days=1.0))


def _run(altitude_km=500.0, inclination_deg=51.6, days=1.0, step_s=60.0, name="sat") -> ResultSet:
    """A circular two-body orbit in place of a simulation."""
    t = np.arange(0.0, days * 86400.0 + 0.5 * step_s, step_s)
    a = RADIUS_M + altitude_km * 1e3
    angle = math.sqrt(EARTH_GM_M3_S2 / a ** 3) * t
    i = math.radians(inclination_deg)
    data = a * np.column_stack([np.cos(angle), np.sin(angle) * math.cos(i), np.sin(angle) * math.sin(i)])
    result = ResultSet(scenario_name="belts")
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"), data, "m"))
    return result


@pytest.fixture(scope="module")
def low_orbit(tmp_path_factory):
    """A day at 500 km, without AE8 (made before a test's own isolation of the user's folders)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(radiation_belts, "DEFAULT_DIR", tmp_path_factory.mktemp("no_ae8"))
        return belts.trapped_radiation(_run(), _scenario(), "sat")


def test_a_low_orbit_meets_protons_over_the_south_atlantic(low_orbit):
    """At 500 km, protons above 30 MeV are met for a few percent of a day,
    and only over South America and the South Atlantic. Published AP8 MIN
    means for the space station's orbit are of the order of 10 per cm^2 and
    second."""
    protons = low_orbit.belts["proton"]
    k = protons.column(30.0)
    assert protons.map_key == "ap8min" and protons.field_name == "IGRF-14 at 1960.0"
    assert 0.02 < protons.time_share[k] < 0.15
    assert 3.0 < protons.mean_flux[k] < 100.0
    met = low_orbit.track_deg[protons.flux[:, k] > 1.0]
    assert len(met) and met[:, 0].min() > -52.0 and met[:, 0].max() < 5.0
    assert met[:, 1].min() > -100.0 and met[:, 1].max() < 40.0


def test_means_and_fluences_agree(low_orbit):
    """The fluence of the run is its mean flux times its length, that of a
    year the mean times a year, and the flux falls with the energy."""
    protons = low_orbit.belts["proton"]
    t, flux = low_orbit.time_s, protons.flux
    assert protons.mean_flux * 86400.0 == pytest.approx(np.trapezoid(flux, t, axis=0), rel=1e-9)
    assert protons.fluence == pytest.approx(protons.mean_flux * 86400.0)
    assert protons.fluence_per_year == pytest.approx(protons.mean_flux * 86400.0 * 365.25)
    assert np.all(np.diff(protons.mean_flux) <= 0.0) and np.all(protons.peak_flux >= protons.mean_flux)
    assert low_orbit.mean_altitude_km == pytest.approx(507.0, abs=8.0)


def test_without_ae8_the_protons_stay_and_the_notes_say_electrons_are_missing(low_orbit):
    """AE8 is not installed: no electrons, and the first note says so."""
    assert list(low_orbit.belts) == ["proton"]
    assert low_orbit.notes[0] == radiation_belts.MISSING_ELECTRONS


def test_todays_field_moves_the_anomaly_west_and_raises_the_flux(low_orbit):
    """With the field of the run's date the anomaly is farther west and the
    low-orbit flux higher (why it is not the default)."""
    now = belts.trapped_radiation(_run(), _scenario(), "sat", field_choice="date")
    k = now.belts["proton"].column(30.0)
    centres = []
    for found in (low_orbit, now):
        flux = found.belts["proton"].flux[:, k]
        centres.append(float(found.track_deg[:, 1] @ flux / flux.sum()))
    assert -35.0 < centres[1] - centres[0] < -8.0
    assert now.belts["proton"].mean_flux[k] > 1.3 * low_orbit.belts["proton"].mean_flux[k]
    assert any("run's date" in note for note in now.notes)


def test_the_solar_choice_picks_the_map():
    """The worst case is AP8 MIN and AE8 MAX; the others take one kind of both."""
    assert [belts.map_key(p, "worst") for p in belts.PARTICLES] == ["ap8min", "ae8max"]
    assert [belts.map_key(p, "minimum") for p in belts.PARTICLES] == ["ap8min", "ae8min"]
    assert [belts.map_key(p, "maximum") for p in belts.PARTICLES] == ["ap8max", "ae8max"]


def test_a_geostationary_orbit_has_no_hard_protons():
    """At 35,786 km over the equator L is 6 to 7: no protons above 10 MeV, many above 0.1 MeV."""
    found = belts.trapped_radiation(_run(35786.0, 0.0, step_s=600.0), _scenario(), "sat")
    protons = found.belts["proton"]
    assert np.all((protons.l_shell > 6.0) & (protons.l_shell < 7.5))
    assert protons.peak_flux[protons.column(10.0)] == 0.0 and protons.mean_flux[0] > 1e4


def test_thinning_keeps_the_time_and_does_not_fall_in_step():
    """Of many samples, one a group; the weights add up to the run's time,
    and a signal in step with the groups still averages out."""
    t = np.arange(0.0, 1000.0)
    indices, weights = belts.thinned(t, most=100)
    assert len(indices) == 100 and np.all(np.diff(indices) > 0) and weights.sum() == pytest.approx(999.0)
    signal = np.cos(2.0 * np.pi * t / 10.0)  # one turn per group: the same place in each group would give one value
    assert abs(weights @ signal[indices]) / weights.sum() < 0.02
    indices, weights = belts.thinned(np.array([0.0, 1.0, 3.0]), most=3)
    assert list(indices) == [0, 1, 2] and list(weights) == [0.5, 1.5, 1.0]
    assert list(belts.thinned(np.array([5.0]), most=3)[1]) == [1.0]


def test_a_thinned_run_has_nearly_the_same_mean(low_orbit, monkeypatch):
    """A third of the samples gives the mean flux within 10 %."""
    monkeypatch.setattr(belts, "MAX_SAMPLES", 480)
    found = belts.trapped_radiation(_run(), _scenario(), "sat")
    k = found.belts["proton"].column(10.0)
    assert len(found.time_s) == 480
    assert found.belts["proton"].mean_flux[k] == pytest.approx(low_orbit.belts["proton"].mean_flux[k], rel=0.10)


def test_the_notes_name_a_short_and_a_coarse_run():
    """A run shorter than a day, and one with few samples an orbit, say so."""
    notes = " ".join(belts.trapped_radiation(_run(days=0.25, step_s=600.0), _scenario(), "sat").notes)
    assert "covers 6 h" in notes and "a sample every 10 min" in notes
    assert not any("covers" in note or "a sample every" in note
                   for note in belts.trapped_radiation(_run(), _scenario(), "sat").notes)


def test_what_it_cannot_do_is_an_error_with_the_reason():
    """Another central body, an unknown spacecraft or choice, and a date IGRF does not cover."""
    scenario, result = _scenario(), _run(days=0.1)
    mars = _scenario()
    mars.gravity.central_body = "mars barycenter"
    assert belts.spacecraft_names(mars, result) == [] and belts.spacecraft_names(None, None) == []
    with pytest.raises(belts.TrappedRadiationError, match="about the Earth"):
        belts.trapped_radiation(result, mars, "sat")
    with pytest.raises(belts.TrappedRadiationError, match="recorded positions"):
        belts.trapped_radiation(result, scenario, "other")
    with pytest.raises(belts.TrappedRadiationError, match="solar activity"):
        belts.trapped_radiation(result, scenario, "sat", solar="quiet")
    with pytest.raises(belts.TrappedRadiationError, match="magnetic field"):
        belts.trapped_radiation(result, scenario, "sat", field_choice="dipole")
    late = _scenario("2040-01-01T00:00:00")
    with pytest.raises(belts.TrappedRadiationError, match="the maps' own magnetic field"):
        belts.trapped_radiation(result, late, "sat", field_choice="date")
    assert belts.trapped_radiation(result, late, "sat").belts["proton"].field_name == "IGRF-14 at 1960.0"


def test_the_world_map_shows_the_anomaly():
    """The grid at 500 km: the most protons above 30 MeV are over the South
    Atlantic, and 180 E is 180 W."""
    grid = belts.belt_map(_scenario(), "proton", 500.0, step_deg=10.0)
    assert grid.flux.shape == (19, 37, 20) and np.all(grid.flux[:, 0] == grid.flux[:, -1])
    k = int(np.argmin(np.abs(grid.energies_mev - 30.0)))
    row, column = np.unravel_index(int(grid.flux[:, :, k].argmax()), grid.flux.shape[:2])
    assert -45.0 <= grid.latitudes_deg[row] <= -15.0 and -60.0 <= grid.longitudes_deg[column] <= -10.0


def test_the_record_holds_the_files_and_the_spectrum(low_orbit):
    """The JSON record: the choices, the spectrum, the map's and the field's files with their SHA-256."""
    from spacemissionstudio.engine import analysis_records

    record = json.loads(json.dumps(analysis_records._plain(belts.record(low_orbit, _scenario()))))
    assert record["kind"] == "trapped_radiation"
    assert record["inputs"] == {"solar_activity": "worst", "magnetic_field": "map"}
    assert record["results"]["belts"]["proton"]["map"] == "AP8 MIN"
    assert len(record["results"]["belts"]["proton"]["mean_flux_cm2_s"]) == 20
    files = record["provenance"]["data_files"]
    assert files["ap8min"]["sha256"] == radiation_belts.MAPS["ap8min"].sha256 and "igrf14" in files
    rows = belts.spectrum_rows(low_orbit.belts["proton"])
    assert len(rows) == 20 and len(rows[0]) == len(belts.SPECTRUM_HEADERS) and rows[0][0] == "0.1"


# -- the command line -----------------------------------------------------------------------------------

def test_the_command_reads_a_saved_run(tmp_path, monkeypatch, capsys):
    """``radiation-belts --run N``: the table per energy, the note that
    electrons are missing, and the record; a run or a body it cannot use is an error."""
    from spacemissionstudio import cli
    from spacemissionstudio.commands import analyses
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.schema.scenario import scenario_text

    path, out = tmp_path / "belts.json", tmp_path / "out.json"
    path.write_text(scenario_text(_scenario()), encoding="utf-8")
    entry = type("Entry", (), {"number": 3})()
    monkeypatch.setattr(analyses, "_saved_runs", lambda _root: (tmp_path, [entry]))
    monkeypatch.setattr(run_store, "load_result", lambda _root, _entry: _run(days=0.1))
    assert cli.main(["radiation-belts", str(path), "--run", "3", "--solar", "maximum", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "protons (AP8 MAX, IGRF-14 at 1970.0):" in printed and "NOTE: Electrons are missing" in printed
    assert json.loads(out.read_text(encoding="utf-8"))["kind"] == "trapped_radiation"
    assert cli.main(["radiation-belts", str(path), "--run", "4"]) == 1
    assert "no saved run 4" in capsys.readouterr().err
    assert cli.main(["radiation-belts", str(path), "--run", "3", "--spacecraft", "other"]) == 1
    assert "recorded positions" in capsys.readouterr().err
    mars = _scenario()
    mars.gravity.central_body = "mars barycenter"
    path.write_text(scenario_text(mars), encoding="utf-8")
    assert cli.main(["radiation-belts", str(path), "--run", "3"]) == 1
    assert "of the Earth only" in capsys.readouterr().err


def test_the_command_runs_the_scenario(tmp_path, monkeypatch, capsys):
    """Without ``--run`` the scenario runs first, and its warnings are shown; a run that fails is an error."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api, cli
    from spacemissionstudio.schema.scenario import scenario_text

    path = tmp_path / "belts.json"
    path.write_text(scenario_text(_scenario()), encoding="utf-8")
    result = _run(days=0.1)
    result.warnings.append("a warning of the run")
    monkeypatch.setattr(api, "run", lambda _scenario: result)
    assert cli.main(["radiation-belts", str(path)]) == 0
    printed = capsys.readouterr()
    assert "Running 'belts'" in printed.out and "protons (AP8 MIN" in printed.out
    assert "a warning of the run" in printed.out + printed.err

    def fails(_scenario):
        raise RuntimeError("no such thing")

    monkeypatch.setattr(api, "run", fails)
    assert cli.main(["radiation-belts", str(path)]) == 3
    assert "run failed: no such thing" in capsys.readouterr().err
