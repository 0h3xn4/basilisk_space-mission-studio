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
"""Tests for spacemissionstudio.schema.migrations -- no Basilisk import,
runs anywhere. The v1->v2 migration exists because removing "celestrak"
as a valid SpaceWeatherConfig.source (see engine.spaceweather's own
"Closed-off/offline policy" docstring) would otherwise strand every
scenario file saved before that change: "celestrak" was the v1 DEFAULT,
so essentially all of them have it, and load_scenario() would start
raising ScenarioValidationError for files that used to load fine.
"""

import json
from pathlib import Path

import pytest

from spacemissionstudio.schema import CURRENT_SCHEMA_VERSION, ScenarioValidationError, load_scenario
from spacemissionstudio.schema.migrations import MIGRATIONS, migrate


def _v1_scenario(space_weather: dict | None = None) -> dict:
    data = {
        "schema_version": 1,
        "name": "v1 scenario",
        "epoch_utc": "2030-01-01T00:00:00",
        "spacecraft": [
            {
                "name": "sat-1",
                "orbit": {
                    "type": "classical_elements", "semi_major_axis_km": 7000.0, "eccentricity": 0.001,
                    "inclination_deg": 51.6, "raan_deg": 0.0, "arg_periapsis_deg": 0.0, "true_anomaly_deg": 0.0,
                },
            }
        ],
    }
    if space_weather is not None:
        data["space_weather"] = space_weather
    return data


def test_migrate_bumps_schema_version_to_current():
    """Migrating a schema 1 file brings it to the current schema version."""
    data = migrate(_v1_scenario())
    assert data["schema_version"] == CURRENT_SCHEMA_VERSION


def test_migrate_rewrites_celestrak_source_to_bundled():
    """v1 "celestrak" became v2 "synthetic", which became v3 "bundled"
    (real CelesTrak data shipped with the app)."""
    data = migrate(_v1_scenario({"source": "celestrak"}))
    assert data["space_weather"]["source"] == "bundled"


def test_migrate_rewrites_a_v2_synthetic_source_to_bundled():
    """The synthetic profile was removed: real space weather only."""
    data = _v1_scenario({"source": "synthetic", "activity_level": "nominal"})
    data["schema_version"] = 2
    data = migrate(data)
    assert data["space_weather"]["source"] == "bundled" and data["schema_version"] == CURRENT_SCHEMA_VERSION


def test_migrate_downgrades_conservative_celestrak_to_nominal_bundled():
    """v1 -> v2 already made a conservative "celestrak" file nominal; it
    stays nominal (the 50th percentile default)."""
    data = migrate(_v1_scenario({"source": "celestrak", "activity_level": "conservative",
                                  "activity_percentile": 95.0}))
    assert data["space_weather"]["source"] == "bundled"
    assert "activity_level" not in data["space_weather"] and "activity_percentile" not in data["space_weather"]
    assert "forecast_percentile" not in data["space_weather"]


def test_migrate_leaves_local_file_source_untouched():
    """Migration keeps a local_file space-weather source and its path."""
    data = migrate(_v1_scenario({"source": "local_file", "local_file_path": "/some/file.csv"}))
    assert data["space_weather"]["source"] == "local_file"
    assert data["space_weather"]["local_file_path"] == "/some/file.csv"


def test_migrate_turns_conservative_into_msfcs_95th_percentile():
    """v3 -> v4: "conservative" (a constant percentile of the historical
    record) becomes ESA AD10's conservative case, MSFC's 95th percentile;
    the source is kept."""
    data = migrate(_v1_scenario({"source": "local_file", "local_file_path": "/some/file.csv",
                                  "activity_level": "conservative", "activity_percentile": 97.7}))
    assert data["space_weather"] == {"source": "local_file", "local_file_path": "/some/file.csv",
                                     "forecast_percentile": 95.0}


def test_migrate_drops_a_nominal_activity_level():
    """Migration drops the old activity level and percentile, keeping the
    forecast percentile."""
    data = _v1_scenario({"source": "bundled", "activity_level": "nominal", "activity_percentile": 95.0,
                         "forecast_percentile": 5.0})
    data["schema_version"] = 3
    assert migrate(data)["space_weather"] == {"source": "bundled", "forecast_percentile": 5.0}


def test_migrate_handles_a_file_with_no_space_weather_block_at_all():
    """space_weather is optional (defaults via dataclass field) -- a v1
    file that never set it explicitly must migrate cleanly, not crash on
    a missing key.
    """
    data = migrate(_v1_scenario())
    assert "space_weather" not in data or data["space_weather"] is None
    assert data["schema_version"] == CURRENT_SCHEMA_VERSION


def test_load_scenario_migrates_an_old_celestrak_file_end_to_end(tmp_path):
    """The real regression this migration exists to prevent: a v1 file
    with the old default source must still load_scenario()+validate()
    successfully, not raise ScenarioValidationError.
    """
    path = tmp_path / "old.json"
    path.write_text(json.dumps(_v1_scenario({"source": "celestrak"})))

    scenario = load_scenario(path)

    assert scenario.space_weather.source == "bundled"
    assert scenario.schema_version == CURRENT_SCHEMA_VERSION


def test_load_scenario_migrates_an_old_conservative_celestrak_file_end_to_end(tmp_path):
    """An old file with a conservative celestrak source loads as bundled space
    weather at the 50th percentile."""
    path = tmp_path / "old_conservative.json"
    path.write_text(json.dumps(_v1_scenario({
        "source": "celestrak", "activity_level": "conservative", "activity_percentile": 95.0,
    })))

    scenario = load_scenario(path)

    assert scenario.space_weather.source == "bundled"
    assert scenario.space_weather.forecast_percentile == 50.0


def test_migrate_rejects_a_version_with_no_registered_step(monkeypatch):
    """A schema version without a migration step is refused."""
    import spacemissionstudio.schema.migrations as migrations_module

    monkeypatch.setattr(migrations_module, "MIGRATIONS", {})
    with pytest.raises(ScenarioValidationError, match="no migration registered"):
        migrate(_v1_scenario())


@pytest.mark.parametrize("version", [0, -3])
def test_a_version_below_one_is_named_as_a_bad_file(version):
    """Audit L29: schema_version 0 reported "a bug in SpaceMissionStudio";
    it is a file this tool never wrote, and the message says so."""
    data = _v1_scenario()
    data["schema_version"] = version
    with pytest.raises(ScenarioValidationError, match="scenario versions start at 1") as raised:
        migrate(data)
    assert "bug" not in str(raised.value)


def test_what_loading_an_older_file_changes_is_recorded(tmp_path):
    """Transparency audit, Phase 2c: an older file was brought up to date
    silently. ``migrate`` now lists each value a step changed, added or
    removed, and the file's record (``output_provenance.scenario_file_record``)
    carries them; a current file has none."""
    from spacemissionstudio import output_provenance

    changes: list = []
    migrate(_v1_scenario({"source": "celestrak", "activity_level": "conservative"}), changes)
    assert changes == [
        {"step": "1 -> 2", "path": "space_weather.activity_level", "before": "conservative", "after": "nominal"},
        {"step": "1 -> 2", "path": "space_weather.source", "before": "celestrak", "after": "synthetic"},
        {"step": "2 -> 3", "path": "space_weather.source", "before": "synthetic", "after": "bundled"},
        {"step": "3 -> 4", "path": "space_weather.activity_level", "before": "nominal"},
    ]
    path = tmp_path / "old.json"
    path.write_text(json.dumps(_v1_scenario({"source": "celestrak"})))
    record = output_provenance.scenario_file_record(path)
    assert record["scenario_file"] == "old.json" and len(record["scenario_file_sha256"]) == 64
    assert [c["path"] for c in record["scenario_file_migrations"]] == ["space_weather.source"] * 2
    load_scenario(path).save(path)
    assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


_TESTS = Path(__file__).resolve().parent
_RETIRED = {"vizard_model_path": "CUBE", "vizard_model_offset_m": [0.0, 0.0, 0.1],
            "vizard_model_rotation_deg": [0.0, 0.0, 0.0], "vizard_model_scale": [1.0, 1.0, 1.0]}


def test_a_file_with_the_retired_fields_opens_and_says_what_was_dropped(tmp_path):
    """Files saved before 2026-11-10 have a spacecraft's four Vizard model
    fields and the 3D model's ``use_for_vizard``. They open: the fields
    are dropped, nothing else changes, and the file's record lists each
    one as removed (step "retired fields"). The schema version is not
    changed by this."""
    from spacemissionstudio import output_provenance
    from spacemissionstudio.schema.migrations import RETIRED_STEP

    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / "28_octagonal_bus_3d_model.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    assert data["schema_version"] == CURRENT_SCHEMA_VERSION
    data["spacecraft"][0].update(_RETIRED)
    data["spacecraft"][0]["model"]["use_for_vizard"] = True
    path = tmp_path / "old.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    assert load_scenario(path).to_dict() == load_scenario(template).to_dict()
    changes = output_provenance.scenario_file_record(path)["scenario_file_migrations"]
    expected = [*(f"spacecraft[0].{name}" for name in _RETIRED), "spacecraft[0].model.use_for_vizard"]
    assert sorted(c["path"] for c in changes) == sorted(expected)
    assert all(c["step"] == RETIRED_STEP and "before" in c and "after" not in c for c in changes)
    load_scenario(path).save(path)
    saved = path.read_text(encoding="utf-8")
    assert not [name for name in [*_RETIRED, "use_for_vizard"] if f'"{name}"' in saved]
    assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_the_retired_fields_are_dropped_after_the_version_steps():
    """An old version's file: the version steps run first, then the
    retired fields go, recorded last."""
    data = _v1_scenario({"source": "celestrak"})
    data["spacecraft"][0].update(_RETIRED)
    changes: list = []
    migrated = migrate(data, changes)
    assert migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    assert not set(_RETIRED) & set(migrated["spacecraft"][0])
    assert [c["step"] for c in changes][-4:] == ["retired fields"] * 4
    assert [c["step"] for c in changes][0] == "1 -> 2"


def test_a_stored_run_record_with_the_retired_fields_still_opens():
    """A run record written by an earlier version (the bundle's
    scenario_as_run.json, schema 4, with the Vizard model fields) loads,
    from the file and from its dict."""
    from spacemissionstudio.schema import Scenario

    path = _TESTS / "data" / "bundles" / "linux_two_body" / "scenario_as_run.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert "vizard_model_path" in raw["spacecraft"][0]
    assert load_scenario(path).spacecraft[0].name == "sat-1"
    assert Scenario.from_dict(raw).spacecraft[0].name == "sat-1"


def test_the_step_from_4_to_5_only_sets_the_version(tmp_path):
    """Version 5 adds the optional ``budgets`` section of a spacecraft
    (decision B-01). A version 4 file opens as it was: the step sets the
    version and changes nothing else, so the file's record lists no change
    and its scenario is the template's."""
    from spacemissionstudio import output_provenance

    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / "28_octagonal_bus_3d_model.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    data["schema_version"] = 4
    changes: list = []
    assert MIGRATIONS[4](json.loads(json.dumps(data)))["schema_version"] == 5  # the step itself
    migrated = migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION  # and the steps after it
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}
    path = tmp_path / "v4.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_scenario(path).to_dict() == load_scenario(template).to_dict()
    assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_the_step_from_5_to_6_only_sets_the_version(tmp_path):
    """Version 6 adds the optional Monte Carlo ``requirements`` (decision
    MC-4). A version 5 file opens as it was: the step sets the version and
    changes nothing else, so the file's record lists no change and its
    scenario is the template's."""
    from spacemissionstudio import output_provenance

    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / \
        "25_monte_carlo_orbit_and_drag_dispersions.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    data["schema_version"] = 5
    assert MIGRATIONS[5](json.loads(json.dumps(data)))["schema_version"] == 6
    changes: list = []
    migrated = migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION  # and the steps after it
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}
    path = tmp_path / "v5.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_scenario(path).to_dict() == load_scenario(template).to_dict()
    assert load_scenario(path).monte_carlo.requirements == []
    assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_the_step_from_6_to_7_only_sets_the_version(tmp_path):
    """Version 7 adds the optional Monte Carlo batch ``seed`` and the
    thermal Monte Carlo's ``confidence`` (decisions MC-20 and MC-22). A
    version 6 file opens as it was: the step sets the version and changes
    nothing else, so the file's record lists no change, its scenario is the
    template's, and it has no seed and no confidence."""
    from spacemissionstudio import output_provenance

    templates = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates"
    for name in ("25_monte_carlo_orbit_and_drag_dispersions.json", "34_microsat_flexible_thermal.json"):
        template = templates / name
        data = json.loads(template.read_text(encoding="utf-8"))
        data["schema_version"] = 6
        assert MIGRATIONS[6](json.loads(json.dumps(data)))["schema_version"] == 7
        changes: list = []
        migrated = migrate(json.loads(json.dumps(data)), changes)
        assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION  # and the steps after it
        assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
            {k: v for k, v in data.items() if k != "schema_version"}
        path = tmp_path / f"v6_{name}"
        path.write_text(json.dumps(data), encoding="utf-8")
        scenario = load_scenario(path)
        assert scenario.to_dict() == load_scenario(template).to_dict()
        assert scenario.monte_carlo.seed is None
        assert all(sc.thermal is None or sc.thermal.monte_carlo is None or sc.thermal.monte_carlo.confidence is None
                   for sc in scenario.spacecraft)
        assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_a_version_7_file_is_refused_by_a_build_that_reads_version_6(monkeypatch):
    """A file at version 7 does not open in a build whose newest version is
    6 (2.14.1 and earlier), as a version 6 file did not open in 2.13.1: the
    message names both versions."""
    from spacemissionstudio.schema import migrations

    data = {"schema_version": 7}
    monkeypatch.setattr(migrations, "CURRENT_SCHEMA_VERSION", 6)
    with pytest.raises(ScenarioValidationError, match="schema_version 7, but this build of SpaceMissionStudio only "
                                                      "understands up to version 6"):
        migrations.migrate(data)


def test_the_step_from_7_to_8_only_sets_the_version(tmp_path):
    """Version 8 adds the Monte Carlo dispersion ``density_scale``, a scale
    on the atmospheric density (decision MC-37). A version 7 file opens as
    it was: the step sets the version and changes nothing else, so the
    file's record lists no change and its scenario is the template's."""
    from spacemissionstudio import output_provenance

    templates = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates"
    for name in ("25_monte_carlo_orbit_and_drag_dispersions.json",
                 "37_monte_carlo_requirements_and_sensitivity.json"):
        template = templates / name
        data = json.loads(template.read_text(encoding="utf-8"))
        data["schema_version"] = 7
        assert MIGRATIONS[7](json.loads(json.dumps(data)))["schema_version"] == 8
        changes: list = []
        migrated = migrate(json.loads(json.dumps(data)), changes)
        assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
        assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
            {k: v for k, v in data.items() if k != "schema_version"}
        path = tmp_path / f"v7_{name}"
        path.write_text(json.dumps(data), encoding="utf-8")
        scenario = load_scenario(path)
        assert scenario.to_dict() == load_scenario(template).to_dict()
        assert all(d.quantity != "density_scale" for d in scenario.monte_carlo.dispersions)
        assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_a_version_8_file_is_refused_by_a_build_that_reads_version_7(monkeypatch):
    """A file at version 8 does not open in a build whose newest version is
    7 (2.15.0 and earlier): the message names both versions. And such a
    build, given the density scale under version 7, refuses the quantity it
    does not know, by name."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema import scenario as scenario_module
    from spacemissionstudio.schema.scenario import DispersionConfig

    monkeypatch.setattr(migrations, "CURRENT_SCHEMA_VERSION", 7)
    with pytest.raises(ScenarioValidationError, match="schema_version 8, but this build of SpaceMissionStudio only "
                                                      "understands up to version 7"):
        migrations.migrate({"schema_version": 8})
    monkeypatch.setattr(scenario_module, "DISPERSION_QUANTITIES",
                        tuple(q for q in scenario_module.DISPERSION_QUANTITIES if q != "density_scale"))
    with pytest.raises(ScenarioValidationError, match="dispersion.quantity 'density_scale' must be one of"):
        DispersionConfig(spacecraft="", quantity="density_scale", kind="uniform", bounds=[0.8, 1.2]).validate()


def test_the_step_from_8_to_9_only_sets_the_version(tmp_path):
    """Version 9 adds the Monte Carlo dispersions ``burn_magnitude_error``
    and ``burn_direction_error``, the execution errors of a spacecraft's
    burns (decision MC-42). A version 8 file opens as it was: the step sets
    the version and changes nothing else, so the file's record lists no
    change and its scenario is the template's."""
    from spacemissionstudio import output_provenance

    templates = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates"
    for name in ("08_mission_sequence_orbit_raise.json", "44_monte_carlo_attitude_inertia_rate_srp_density.json"):
        template = templates / name
        data = json.loads(template.read_text(encoding="utf-8"))
        data["schema_version"] = 8
        assert MIGRATIONS[8](json.loads(json.dumps(data)))["schema_version"] == 9
        changes: list = []
        migrated = migrate(json.loads(json.dumps(data)), changes)
        assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
        assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
            {k: v for k, v in data.items() if k != "schema_version"}
        path = tmp_path / f"v8_{name}"
        path.write_text(json.dumps(data), encoding="utf-8")
        scenario = load_scenario(path)
        assert scenario.to_dict() == load_scenario(template).to_dict()
        assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_a_version_9_file_is_refused_by_a_build_that_reads_version_8(monkeypatch):
    """A file at version 9 does not open in a build whose newest version is
    8 (2.21.0 and earlier): the message names both versions. And such a
    build, given a burn error under version 8, refuses the quantity it does
    not know, by name."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema import scenario as scenario_module
    from spacemissionstudio.schema.scenario import BURN_DISPERSION_QUANTITIES, DispersionConfig

    monkeypatch.setattr(migrations, "CURRENT_SCHEMA_VERSION", 8)
    with pytest.raises(ScenarioValidationError, match="schema_version 9, but this build of SpaceMissionStudio only "
                                                      "understands up to version 8"):
        migrations.migrate({"schema_version": 9})
    monkeypatch.setattr(scenario_module, "DISPERSION_QUANTITIES",
                        tuple(q for q in scenario_module.DISPERSION_QUANTITIES if q not in BURN_DISPERSION_QUANTITIES))
    with pytest.raises(ScenarioValidationError, match="dispersion.quantity 'burn_direction_error' must be one of"):
        DispersionConfig(spacecraft="sat-1", quantity="burn_direction_error", kind="normal",
                         std_deviation=1.0).validate()


def test_monte_carlo_sampling_is_random_in_an_older_file_and_kept_when_set(tmp_path):
    """monte_carlo.sampling (schema 9, decision MC-52): a version 8 file
    opens with "random", Basilisk's draws as before, and saves no key, so
    its hash does not change; "latin_hypercube" saves and opens again; any
    other value is refused, naming the field."""
    templates = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates"
    data = json.loads((templates / "44_monte_carlo_attitude_inertia_rate_srp_density.json").read_text(
        encoding="utf-8"))
    data["schema_version"] = 8
    old = tmp_path / "v8.json"
    old.write_text(json.dumps(data), encoding="utf-8")
    scenario = load_scenario(old)
    assert scenario.monte_carlo.sampling == "random"
    assert "sampling" not in scenario.to_dict()["monte_carlo"]
    scenario.monte_carlo.sampling = "latin_hypercube"
    saved = tmp_path / "lhs.json"
    saved.write_text(json.dumps(scenario.to_dict()), encoding="utf-8")
    assert load_scenario(saved).monte_carlo.sampling == "latin_hypercube"
    data["monte_carlo"]["sampling"] = "sobol"
    old.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(Exception, match="monte_carlo.sampling must be one of"):
        load_scenario(old)


def test_the_step_from_9_to_10_only_sets_the_version(tmp_path):
    """Version 10 adds the optional ``scenario_id`` (audit HF-06). A version
    9 file opens as it was, without an ID: the step sets the version and
    changes nothing else."""
    from spacemissionstudio import output_provenance

    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / "22_starter_first_leo_satellite.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    data["schema_version"] = 9
    assert MIGRATIONS[9](json.loads(json.dumps(data)))["schema_version"] == 10
    changes: list = []
    migrated = migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    path = tmp_path / "v9.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    scenario = load_scenario(path)
    assert scenario.scenario_id == "" and "scenario_id" not in scenario.to_dict()
    assert scenario.to_dict() == load_scenario(template).to_dict()
    assert output_provenance.scenario_file_record(path)["scenario_file_migrations"] == []


def test_the_step_from_12_to_13_only_sets_the_version(tmp_path):
    """Version 13 adds the optional attitude timeline (``fsw_mode``
    ``"attitudeTimeline"`` and ``attitude_timeline``; decision AT-1). A
    version 12 file has neither, so it opens as it was: the step sets the
    version and changes nothing else."""
    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / "06_attitude_pointing_basic.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    data["schema_version"] = 12
    stepped = MIGRATIONS[12](json.loads(json.dumps(data)))
    assert stepped == {**data, "schema_version": 13}
    changes: list = []
    migrated = migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    path = tmp_path / "v12.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    scenario = load_scenario(path)
    assert scenario.spacecraft[0].attitude_timeline == []
    assert "attitude_timeline" not in scenario.to_dict()["spacecraft"][0]
    assert scenario.to_dict() == load_scenario(template).to_dict()


def test_the_step_from_31_to_32_only_sets_the_version():
    """Gravity and magnetic fields beyond the Earth (GF-1 to GF-5) add no
    field to the file: the step changes the version and nothing else, also
    in a file that has a gravity field."""
    data = {**_v1_scenario(), "schema_version": 31,
            "gravity": {"central_body": "mars barycenter", "central_body_degree": 20}}
    assert MIGRATIONS[31](json.loads(json.dumps(data))) == {**data, "schema_version": 32}


def test_a_scenario_id_is_kept_and_left_out_of_the_hash_and_the_diff(tmp_path):
    """The ID is saved and read back, refused when it is not one the app
    writes, and two copies that fly the same have one hash and no input
    difference (audit HF-06)."""
    from spacemissionstudio import output_provenance
    from spacemissionstudio.engine import scenario_diff
    from spacemissionstudio.schema.scenario import new_scenario_id

    template = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates" / "22_starter_first_leo_satellite.json"
    first, second = load_scenario(template), load_scenario(template)
    first.scenario_id, second.scenario_id = new_scenario_id(), new_scenario_id()
    assert len(first.scenario_id) == 32 and first.scenario_id != second.scenario_id
    first.save(tmp_path / "a.json")
    assert load_scenario(tmp_path / "a.json").scenario_id == first.scenario_id
    assert output_provenance.scenario_sha256(first) == output_provenance.scenario_sha256(second) == \
        output_provenance.scenario_sha256(load_scenario(template))
    assert scenario_diff.diff(first.to_dict(), second.to_dict()) == []
    first.scenario_id = "not an id!"
    with pytest.raises(ScenarioValidationError, match="scenario_id"):
        first.validate()
