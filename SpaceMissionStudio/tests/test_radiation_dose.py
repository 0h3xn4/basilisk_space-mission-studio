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
"""The dose of the trapped radiation behind aluminium (analyses.radiation_dose)
and the command ``radiation-dose``."""

import json

import numpy as np
import pytest

from spacemissionstudio.analyses import radiation_dose
from spacemissionstudio.analyses import trapped_radiation as belts
from spacemissionstudio.engine import radiation_belts, shielding_dose

from test_trapped_radiation import _run, _scenario

YEAR = 365.25 * 86400.0  # [s]


def _found(electrons: bool) -> belts.TrappedRadiation:
    """Belts of made-up spectra, falling with the energy as the maps' do."""
    found = {}
    for particle, key, energies, scale in (("proton", "ap8min", np.array([0.1, 1.0, 10.0, 50.0, 100.0, 400.0]), 40.0),
                                           ("electron", "ae8max", np.array([0.04, 0.1, 0.5, 1.0, 3.0, 5.0, 7.0]), 0.5)):
        if particle == "electron" and not electrons:
            continue
        mean = (100.0 if particle == "proton" else 1e5) * np.exp(-energies / scale)
        zero = np.zeros(1)
        found[particle] = belts.BeltFlux(particle, key, "IGRF-14 at 1960.0", energies, mean[None, :], mean, mean,
                                         np.ones(len(energies)), zero, zero, 86400.0)
    notes = ([] if electrons else [radiation_belts.MISSING_ELECTRONS]) + ["The run covers 6 h.", belts.MAP_LIMITS]
    return belts.TrappedRadiation("sat", "worst", "map", "2026-03-20T12:00:00", np.zeros(1), np.zeros(1),
                                  np.zeros((1, 2)), found, 500.0, notes)


def test_the_dose_is_of_the_mean_flux_over_the_years():
    """A year's fluence through the tables; five years give five times that; the total is the sum of the parts."""
    found = _found(electrons=True)
    dose = radiation_dose.dose(found, years=5.0)
    protons = found.belts["proton"]
    year = shielding_dose.depth_dose("proton", protons.energies_mev, protons.mean_flux * YEAR)
    parts = dose.parts_gy([1.0, 4.0])
    assert parts["proton"] == pytest.approx(5.0 * year.at([1.0, 4.0])[0])
    assert dose.complete and parts["total"] == pytest.approx(parts["proton"] + parts["electron"] + parts["x_ray"])
    assert np.all(parts["electron"] > 0.0) and np.all(parts["x_ray"] > 0.0)
    assert dose.of_years(10.0).parts_gy(1.0)["total"][0] == pytest.approx(2.0 * parts["total"][0])


def test_without_electrons_there_is_no_total_and_it_says_so_first():
    """Protons alone: no total anywhere, and the first notes say why."""
    dose = radiation_dose.dose(_found(electrons=False))
    assert not dose.complete and list(dose.parts_gy(2.0)) == ["proton"]
    assert "Total" not in " ".join(radiation_dose.table_headers(dose))
    assert dose.notes[:2] == [radiation_dose.NOT_THE_TOTAL, radiation_belts.MISSING_ELECTRONS]
    assert "not the total dose" in dose.notes[0]


def test_the_notes_say_what_is_left_out_and_keep_those_of_the_run():
    """Solar particles, cosmic rays, other shields, nuclear reactions; then the run's own note. Nothing twice."""
    notes = radiation_dose.dose(_found(electrons=True)).notes
    text = " ".join(notes)
    for words in ("Solar particle events and cosmic rays are not in it", "aluminium only", "nuclear reactions",
                  "factor of 2", "covers 6 h"):
        assert text.count(words) == 1, words
    assert radiation_dose.NOT_THE_TOTAL not in notes


def test_the_table_shows_krad():
    """1 krad is 10 Gy; a column per part, a row per thickness, also in g/cm^2."""
    dose = radiation_dose.dose(_found(electrons=True))
    assert radiation_dose.table_headers(dose) == (
        "Aluminium [mm]", "Aluminium [g/cm²]", "Protons [krad]", "Electrons [krad]", "X-rays [krad]", "Total [krad]")
    rows = radiation_dose.table_rows(dose, [2.0, 3.7])
    assert [row[:2] for row in rows] == [("2", "0.54"), ("3.7", "0.999")]
    assert float(rows[0][-1]) == pytest.approx(dose.parts_gy(2.0)["total"][0] / 10.0, rel=0.01)
    assert len(radiation_dose.table_rows(dose)) == len(radiation_dose.TABLE_THICKNESS_MM)


@pytest.mark.parametrize("years", [0.0, -1.0, 1000.0, float("nan")])
def test_a_mission_length_that_makes_no_sense_is_an_error(years):
    """0, less, more than 100 years and not a number."""
    with pytest.raises(shielding_dose.ShieldingDoseError, match="years"):
        radiation_dose.dose(_found(electrons=False), years=years)


@pytest.mark.parametrize("thickness", [0.0, 0.01, 101.0, float("nan")])
def test_a_shield_outside_the_range_is_an_error(thickness):
    """0.05 to 100 mm; one wrong thickness of several is enough."""
    with pytest.raises(shielding_dose.ShieldingDoseError, match="0.05 to 100 mm"):
        radiation_dose.checked_thickness([1.0, thickness])


def test_a_low_orbit_has_a_dose_of_the_right_size(tmp_path, monkeypatch):
    """A day at 500 km and 51.6 deg, behind 4 mm: the protons give some
    0.1 krad a year, not 0.01 or 1."""
    monkeypatch.setattr(radiation_belts, "DEFAULT_DIR", tmp_path)
    dose = radiation_dose.dose(belts.trapped_radiation(_run(step_s=120.0), _scenario(), "sat"))
    assert 0.03 < dose.parts_gy(4.0)["proton"][0] / 10.0 < 0.4


def test_the_record_holds_the_choices_the_dose_and_the_tables():
    """The JSON record: whether it is complete, the parts, and the SHA-256 of NIST's tables that were read."""
    from spacemissionstudio.engine import analysis_records

    found = _found(electrons=False)
    dose = radiation_dose.dose(found, "gallium_arsenide", "slab", 3.0)
    record = json.loads(json.dumps(analysis_records._plain(radiation_dose.record(dose, found, _scenario()))))
    assert record["kind"] == "trapped_dose"
    assert record["inputs"] == {"solar_activity": "worst", "magnetic_field": "map", "material": "gallium_arsenide",
                                "shield_shape": "slab", "mission_years": 3.0}
    results = record["results"]
    assert results["complete"] is False and list(results["dose_gy"]) == ["proton"]
    assert len(results["dose_gy"]["proton"]) == len(results["thickness_mm"]) == len(radiation_dose.TABLE_THICKNESS_MM)
    files = record["provenance"]["data_files"]
    assert "protbas2" in files and "elbrbas2" not in files and len(files["protbas2"]["sha256"]) == 64


# -- the command line -----------------------------------------------------------------------------------

def test_the_command_prints_the_dose_of_a_saved_run(tmp_path, monkeypatch, capsys):
    """``radiation-dose --run N``: the table for the thicknesses asked for,
    the warning that it is not the total, and the record. A choice it
    cannot use is an error before the run is read."""
    from spacemissionstudio import cli
    from spacemissionstudio.commands import analyses
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.schema.scenario import scenario_text

    path, out = tmp_path / "belts.json", tmp_path / "out.json"
    path.write_text(scenario_text(_scenario()), encoding="utf-8")
    entry = type("Entry", (), {"number": 3})()
    read = []
    monkeypatch.setattr(radiation_belts, "DEFAULT_DIR", tmp_path / "no_ae8")
    monkeypatch.setattr(analyses, "_saved_runs", lambda _root: (tmp_path, [entry]))
    monkeypatch.setattr(run_store, "load_result", lambda _root, _entry: read.append(1) or _run(days=0.1))
    command = ["radiation-dose", str(path), "--run", "3"]
    for wrong, words in ((["--years", "0"], "years"), (["--shield", "500"], "0.05 to 100 mm")):
        assert cli.main([*command, *wrong]) == 1
        assert words in capsys.readouterr().err
    assert not read
    assert cli.main([*command, "--shield", "2", "4", "--years", "5", "--material", "silicon-dioxide", "--shape", "slab",
                     "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "in 5 yr, in silicon dioxide, behind a slab of aluminium" in printed
    assert "Protons [krad]" in printed and "Total" not in printed and "NOTE: Protons only." in printed
    record = json.loads(out.read_text(encoding="utf-8"))
    assert record["results"]["thickness_mm"] == [2.0, 4.0] and record["inputs"]["material"] == "silicon_dioxide"
    assert cli.main([*command[:-1], "4"]) == 1


def test_the_command_knows_every_material_and_shape():
    """The command's names are those of the engine, with hyphens."""
    from spacemissionstudio import cli

    parser = cli.build_parser()
    for material in shielding_dose.MATERIALS:
        for shape in shielding_dose.GEOMETRIES:
            args = parser.parse_args(["radiation-dose", "x.json", "--material", material.replace("_", "-"),
                                      "--shape", shape])
            assert (args.material.replace("-", "_"), args.shape) == (material, shape)
