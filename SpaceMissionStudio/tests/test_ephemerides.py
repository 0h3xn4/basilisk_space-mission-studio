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
"""The planetary ephemeris a run reads (transparency R4-14 to R4-16,
decisions EPH-1 to EPH-5): DE440's download and import, checked against
NAIF's size and SHA-256, the scenario's choice written only when not
DE430, and a run that reads the chosen file and records it."""

import dataclasses
import hashlib
import io
import json
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import ephemerides
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema import migrations
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION
from spacemissionstudio.schema.scenario import (GravityConfig, OrbitIC, Scenario, ScenarioValidationError,
                                                SimSettings, SpacecraftConfig)

_KERNEL = b"DAF/SPK " + bytes(range(256)) * 40  # a stand-in SPK: the header and 10 kB


@pytest.fixture
def fake(monkeypatch):
    """DE440 as a 10 kB stand-in, so that no test moves 114 MiB."""
    ephemeris = dataclasses.replace(ephemerides.DE440, size_bytes=len(_KERNEL),
                                    sha256=hashlib.sha256(_KERNEL).hexdigest())
    monkeypatch.setitem(ephemerides.DOWNLOADABLE, "DE440", ephemeris)
    return ephemeris


def _serve(monkeypatch, payload: bytes, seen: list):
    @contextmanager
    def open_url(url, purpose, *, timeout_s, headers=None):
        seen.append((url, purpose))
        yield io.BytesIO(payload)

    monkeypatch.setattr(ephemerides.network, "open_url", open_url)


def test_de440_is_downloaded_checked_and_installed(tmp_path, fake, monkeypatch):
    """DE440 is downloaded from NAIF, checked and installed with a manifest
    entry, and no partial file stays (EPH-2)."""
    seen = []
    _serve(monkeypatch, _KERNEL, seen)
    found = ephemerides.fetch("DE440", tmp_path)
    assert seen == [(ephemerides.DE440.url, "planetary_ephemeris")]
    assert Path(found.path) == tmp_path / "de440.bsp" and Path(found.path).read_bytes() == _KERNEL
    assert (found.sha256, found.source) == (fake.sha256, ephemerides.DE440.url)
    assert ephemerides.installed("DE440", tmp_path) == found
    assert not (tmp_path / "de440.bsp.part").exists()
    entries = json.loads((tmp_path / "manifest.json").read_text())
    assert [entry["name"] for entry in entries] == ["DE440"]


@pytest.mark.parametrize("payload, words", [
    (_KERNEL + b"x", "is larger than"),
    (_KERNEL[:-1], "has 10247 bytes"),
    (b"NOT/SPK " + _KERNEL[8:], "no DAF/SPK header"),
    (_KERNEL[:-1] + b"x", "its SHA-256 differs"),
])
def test_a_file_that_is_not_nasas_is_refused_and_nothing_is_installed(tmp_path, fake, monkeypatch, payload, words):
    """A file of another size, header or hash is refused with the reason,
    and nothing is left installed (EPH-2)."""
    _serve(monkeypatch, payload, [])
    with pytest.raises(ephemerides.EphemerisError, match=words):
        ephemerides.fetch("DE440", tmp_path)
    assert ephemerides.installed("DE440", tmp_path) is None
    assert sorted(path.name for path in tmp_path.iterdir()) == []


def test_a_copy_on_disk_is_imported_and_checked_the_same_way(tmp_path, fake):
    """A copy on disk is imported with the same checks as a download."""
    copy = tmp_path / "media" / "de440.bsp"
    copy.parent.mkdir()
    copy.write_bytes(_KERNEL)
    found = ephemerides.import_file(copy, "DE440", tmp_path / "installed")
    assert found.source == str(copy) and ephemerides.installed("DE440", tmp_path / "installed") == found
    copy.write_bytes(_KERNEL[:-1] + b"x")
    with pytest.raises(ephemerides.EphemerisError, match="its SHA-256 differs"):
        ephemerides.import_file(copy, "DE440", tmp_path / "other")


def test_a_file_cut_short_after_its_install_is_no_longer_installed(tmp_path, fake, monkeypatch):
    """An installed file that was cut short later counts as not installed."""
    _serve(monkeypatch, _KERNEL, [])
    found = ephemerides.fetch("DE440", tmp_path)
    Path(found.path).write_bytes(_KERNEL[:100])
    assert ephemerides.installed("DE440", tmp_path) is None


def test_the_recorded_file_is_nasas_de440():
    """The size, hash and span are those of NAIF's de440.bsp of 2020-12-21
    (aa_summaries.txt: 1549 DEC 31 to 2650 JAN 25)."""
    assert ephemerides.DE440.url == "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440.bsp"
    assert ephemerides.DE440.size_bytes == 119799808
    assert ephemerides.DE440.sha256 == "a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5"
    assert ephemerides.DE440.covers == "1549-12-31/2650-01-25"


def _scenario(ephemeris="DE430"):
    """An Earth orbit pulled by the Sun and the Moon, ten minutes long."""
    return Scenario(
        name="ephemeris", epoch_utc="2030-01-01T00:00:00",
        gravity=GravityConfig(central_body="earth", central_body_degree=0, third_body_perturbers=["sun", "moon"]),
        sim_settings=SimSettings(duration_days=600.0 / 86400.0, dynamics_task_rate_s=10.0, ephemeris=ephemeris),
        spacecraft=[SpacecraftConfig(name="sat-1", dry_mass_kg=100.0,
                                     orbit=OrbitIC(type="classical_elements", semi_major_axis_km=26560.0,
                                                   eccentricity=0.01, inclination_deg=55.0, raan_deg=0.0,
                                                   arg_periapsis_deg=0.0, true_anomaly_deg=0.0))])


def test_the_choice_is_written_only_when_it_is_not_de430(tmp_path):
    """The ephemeris is saved only when it is not DE430, reads back, and
    another name is refused with its rule (EPH-1)."""
    assert "ephemeris" not in _scenario().to_dict()["sim_settings"]
    chosen = _scenario("DE440")
    chosen.save(tmp_path / "s.json")
    saved = json.loads((tmp_path / "s.json").read_text())
    assert saved["sim_settings"]["ephemeris"] == "DE440" and saved["schema_version"] == CURRENT_SCHEMA_VERSION
    assert load_scenario(tmp_path / "s.json").sim_settings.ephemeris == "DE440"
    with pytest.raises(ScenarioValidationError, match="sim_settings.ephemeris 'DE421' must be one of") as info:
        SimSettings(ephemeris="DE421").validate()
    assert info.value.finding.rule_id == "schema.ephemeris"


def test_the_step_from_27_to_28_only_sets_the_version():
    """The migration from 27 to 28 sets only the version and reports no
    change."""
    data = {"schema_version": 27, "name": "x", "sim_settings": {"duration_days": 1.0}}
    assert migrations.MIGRATIONS[27](json.loads(json.dumps(data))) == {**data, "schema_version": 28}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION >= 28


def test_a_run_outside_the_span_names_the_ephemeris_chosen():
    """A run outside the chosen ephemeris's span is refused, naming DE440."""
    scenario = _scenario("DE440")
    scenario.epoch_utc = "2700-01-01T00:00:00"
    with pytest.raises(ScenarioValidationError, match=r"the planetary ephemeris \(DE440\) that gives moon, sun"):
        scenario.validate()


def test_explain_names_de440_and_leaves_de430_as_before():
    """Explain names DE440 where it is chosen and shows DE430 scenarios as
    before."""
    from spacemissionstudio.engine import scenario_explainer

    assert scenario_explainer._third_bodies("Sun, Moon", "DE430") == "Sun, Moon: point masses"
    assert scenario_explainer._third_bodies("Sun, Moon", "DE440") == "Sun, Moon: point masses, DE440"
    assert scenario_explainer._third_bodies("", "DE440") == "Off"
    rows = scenario_explainer._simulation_settings(_scenario("DE440"))
    assert ("Ephemeris", "DE440", "") in rows
    assert not any(row[0] == "Ephemeris" for row in scenario_explainer._simulation_settings(_scenario()))


def test_reference_data_lists_de440_and_offers_its_download(monkeypatch):
    """Reference data lists DE440 as not downloaded, with its span and the
    download that installs it (EPH-3)."""
    from spacemissionstudio.engine import reference_data

    monkeypatch.setattr(ephemerides, "installed", lambda name=None, directory=None: None)
    rows = [f for f in reference_data.inventory() if f.kind == "planetary ephemeris"]
    assert [(f.name, f.status, f.covers) for f in rows] == [("de440.bsp", "not downloaded", "1549-12-31 to 2650-01-25")]
    assert "Download... > Planetary ephemeris DE440 (JPL, 2020) installs it" in rows[0].note
    download = reference_data.DOWNLOADS["planetary_ephemeris"]
    assert download.files == ["de440.bsp"] and download.approx_size == "114 MiB"


def _run(scenario):
    from spacemissionstudio.engine.service import SimulationService

    scenario.validate()
    service = SimulationService(scenario)
    service.build()
    return service, service.run()


@pytest.mark.requires_basilisk
def test_without_de440_installed_the_build_stops_and_says_how_to_get_it(monkeypatch):
    """Without DE440 installed the build stops and says how to get it
    (EPH-4)."""
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    monkeypatch.setattr(ephemerides, "installed", lambda name=None, directory=None: None)
    with pytest.raises(SimulationServiceError, match=r"DE440 \(de440.bsp\) is not installed -- download it in "
                                                     "Reference data, or run 'spacemissionstudio ephemeris --fetch'"):
        SimulationService(_scenario("DE440")).build()


@pytest.mark.requires_basilisk
def test_a_de440_run_reads_the_installed_file_in_place_of_de430(tmp_path, monkeypatch):
    """The run leaves de430.bsp out and loads the installed file. Stood in
    for by de430.bsp under the name de440.bsp, it gives the DE430 run to
    the bit; the provenance records de440.bsp with its install hash, and
    no de430.bsp."""
    from spacemissionstudio.engine import kernels

    stand_in = tmp_path / "de440.bsp"
    stand_in.symlink_to(kernels.cached_path(kernels.PLANETARY_KERNEL))
    monkeypatch.setattr(ephemerides, "installed", lambda name=None, directory=None: ephemerides.InstalledEphemeris(
        "DE440", str(stand_in), "test", stand_in.stat().st_size, "f" * 64, "2026-12-20T00:00:00+00:00"))
    _service, de430 = _run(_scenario())
    _service, de440 = _run(_scenario("DE440"))
    np.testing.assert_array_equal(de440.series["sat-1.position_N"].data, de430.series["sat-1.position_N"].data)
    files = de440.provenance.to_dict()["data_files"]
    assert "spice:de430.bsp" in de430.provenance.to_dict()["data_files"]
    assert "spice:de430.bsp" not in files and files["spice:de440.bsp"]["installed_sha256"] == "f" * 64


def test_the_command_line_says_what_is_installed_and_how_to_get_it(tmp_path, fake, monkeypatch, capsys):
    """The ephemeris command says what is missing and how to fetch it, and
    imports a copy (EPH-5)."""
    import argparse

    from spacemissionstudio import cli

    monkeypatch.setattr(ephemerides, "DEFAULT_DIR", tmp_path)
    monkeypatch.setattr(ephemerides, "SYSTEM_DIR", tmp_path / "none")
    assert cli.cmd_ephemeris(argparse.Namespace(fetch=False, import_file=None)) == 1
    assert "spacemissionstudio ephemeris --fetch" in capsys.readouterr().out
    copy = tmp_path / "copy.bsp"
    copy.write_bytes(_KERNEL)
    assert cli.cmd_ephemeris(argparse.Namespace(fetch=False, import_file=copy)) == 0
    assert "DE440: de440.bsp" in capsys.readouterr().out
