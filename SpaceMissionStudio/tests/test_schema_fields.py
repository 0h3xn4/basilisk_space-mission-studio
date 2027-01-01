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

"""What the scenario file can hold at each place (``schema/fields.py``,
decisions JE-04 to JE-06): the field help file is what its script writes;
the record at a path; every list of every template holds the record
:data:`LIST_ITEMS` says; the fixed choices are the validation's; the
names a field refers to."""

import dataclasses
import importlib.util
import json
from pathlib import Path

import pytest

from spacemissionstudio.schema import fields, load_scenario
from spacemissionstudio.schema import scenario as schema
from spacemissionstudio.schema.scenario import scenario_text

_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATES = sorted((_ROOT / "spacemissionstudio" / "scenarios" / "templates").glob("*.json"))


def _builder():
    spec = importlib.util.spec_from_file_location("build_field_help", _ROOT / "scripts" / "build_field_help.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_help_file_is_what_its_script_writes():
    """``field_help.json`` is regenerated whenever a record's comments
    change (python scripts/build_field_help.py)."""
    assert fields.HELP_FILE.read_text(encoding="utf-8") == _builder().text()


def test_a_comment_runs_on_in_lower_case_and_stops_at_a_new_sentence():
    """``epoch_utc``'s end-of-line comment goes on over two lower-case
    lines; ``simulation_mode`` takes the block that starts with a capital."""
    help_ = json.loads(fields.HELP_FILE.read_text(encoding="utf-8"))["Scenario"]
    assert help_["epoch_utc"].startswith("ISO 8601") and help_["epoch_utc"].endswith("out of sync with epoch_utc.")
    assert help_["simulation_mode"].startswith("Chosen up front")
    assert json.loads(fields.HELP_FILE.read_text(encoding="utf-8"))["MountConfig"]["boresight"].startswith("[-]")


def test_the_record_at_a_path():
    assert fields.record_at(()) is schema.Scenario
    assert fields.record_at(("spacecraft", 0)) is schema.SpacecraftConfig
    assert fields.record_at(("spacecraft", 2, "sensors", 0, "mount")) is schema.MountConfig
    assert fields.record_at(("spacecraft", 0, "model", "equipment", 1, "mount")) is schema.MountConfig
    assert fields.record_at(("spacecraft", 0, "power")) is schema.PowerConfig  # an optional record
    assert fields.record_at(("monte_carlo", "dispersions", 0)) is schema.DispersionConfig
    assert fields.record_at(("spacecraft",)) is None  # the list, not an item
    assert fields.record_at(("spacecraft", 0, "sensors", 0, "params")) is None  # free keys
    assert fields.record_at(("mission_sequence", 0)) is fields.record("Command")  # a mission step
    assert fields.record_at(("mission_sequence", 0, "children", 2)) is fields.record("Command")
    assert fields.record_at(("mission_sequence", 0, "params")) is None  # free keys: they depend on its kind
    assert fields.record_at(("nope",)) is None and fields.record_at(("spacecraft", "x")) is None


def test_every_list_field_with_records_is_listed():
    """Each list field of a record whose comment or name says it holds
    records is in LIST_ITEMS, and each LIST_ITEMS entry names real fields
    and records."""
    for (owner, name), item in fields.LIST_ITEMS.items():
        cls = fields.record(owner)
        assert cls is not None and name in {f.name for f in dataclasses.fields(cls)}, (owner, name)
        assert fields.record(item) is not None, item
    help_ = json.loads(fields.HELP_FILE.read_text(encoding="utf-8"))
    for owner, comments in help_.items():
        for name, text in comments.items():
            if text.startswith("list[") and text[5:].split("]")[0].endswith(("Config", "Record", "Mark")):
                assert (owner, name) in fields.LIST_ITEMS, (owner, name, text)


@pytest.mark.parametrize("path", _TEMPLATES, ids=lambda p: p.stem)
def test_every_object_of_every_template_fits_its_record(path):
    """In each template's saved text, every object at a path with a record
    has only that record's fields."""
    data = json.loads(scenario_text(load_scenario(path)))
    checked = 0

    def walk(value, where):
        nonlocal checked
        if isinstance(value, dict):
            cls = fields.record_at(where)
            if cls is not None:
                names = {f.name for f in fields.fields(cls)}
                assert set(value) <= names, (where, set(value) - names)
                checked += 1
            for key, item in value.items():
                walk(item, where + (key,))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, where + (i,))

    walk(data, ())
    assert checked >= 5


def test_the_choices_are_the_validation_s():
    """Each fixed choice is a constant of the schema; a template's value of
    such a field is one of its choices."""
    for (owner, name), constant in fields.CHOICES.items():
        assert isinstance(fields.constant(constant), (tuple, list, dict)) and fields.constant(constant), constant
        info = fields.field(fields.record(owner), name)
        assert info is not None and info.choices, (owner, name)
    sensor = fields.field(schema.SensorConfig, "kind")
    assert sensor.choices == schema.SUPPORTED_SENSOR_KINDS and sensor.required
    for path in _TEMPLATES:
        scenario = load_scenario(path)
        assert scenario.simulation_mode in fields.field(schema.Scenario, "simulation_mode").choices
        for sc in scenario.spacecraft:
            assert sc.orbit.type in fields.field(schema.OrbitIC, "type").choices


def test_a_field_is_described_with_its_type_default_choices_and_help():
    info = fields.field(schema.Scenario, "simulation_mode")
    assert (info.kind, info.default, info.required) == ("string", '"full_attitude"', False)
    text = info.describe()
    assert text.startswith('simulation_mode: string, default "full_attitude"')
    assert "One of: full_attitude, orbit_only" in text and "Chosen up front" in text
    mount = fields.field(schema.SensorConfig, "mount")
    assert (mount.kind, mount.record, fields.empty_value(mount)) == ("object", "MountConfig", "{}")
    part = fields.field(schema.MountConfig, "part")
    assert part.refers == "part" and "The name of a part of this scenario" in part.describe()
    assert fields.empty_value(fields.field(schema.SpacecraftConfig, "dry_mass_kg")) == "100.0"
    assert fields.empty_value(fields.field(schema.SensorConfig, "name")) == '""'
    assert "configuration" not in {f.name for f in fields.fields(schema.Scenario)}


def test_the_names_a_field_refers_to():
    data = {"spacecraft": [{"name": "a", "model": {"parts": [{"name": "bus"}, {"name": "wing"}],
                                                     "materials": [{"name": "Al"}]}}, {"name": "b"}],
            "ground_stations": [{"name": "Kiruna"}, {"bad": 1}]}
    assert fields.names(data, "spacecraft") == ["a", "b"]
    assert fields.names(data, "ground_station") == ["Kiruna"]
    assert fields.names(data, "part", ("spacecraft", 0, "sensors", 0, "mount")) == ["bus", "wing"]
    assert fields.names(data, "material", ("spacecraft", 0, "model", "parts", 1)) == ["Al"]
    assert fields.names(data, "part", ("spacecraft", 1, "sensors", 0)) == []
    assert fields.names(None, "spacecraft") == [] and fields.names(data, "part") == []


def test_the_step_params_are_those_the_validation_reads():
    """Each mission step kind's params in COMMAND_PARAMS are exactly the
    names its validation method reads from ``self.params``; every kind
    has an entry."""
    import inspect
    import re

    from spacemissionstudio.schema import command

    methods = {"propagate": "_validate_propagate", "maneuver": "_validate_maneuver",
               "lambert_transfer": "_validate_lambert_transfer", "assignment": "_validate_assignment",
               "report": "_validate_report", "if": "_validate_conditional", "while": "_validate_conditional",
               "script_block": "_validate_script_block"}
    assert set(fields.COMMAND_PARAMS) == set(command.SUPPORTED_COMMAND_KINDS) == set(methods)
    for kind, method in methods.items():
        source = inspect.getsource(getattr(command.Command, method))
        if kind == "maneuver":  # a finite burn's own (schema 38)
            source += inspect.getsource(command.Command._validate_finite_burn)
        read = set(re.findall(r'self\.params\.get\("(\w+)"', source)) | set(re.findall(r'"(\w+)" in self\.params',
                                                                                        source))
        if kind == "propagate":  # the value of an event that has one (schema 38)
            read |= {key for key, _low, _high in command.EVENT_VALUES.values()}
        assert {f.name for f in fields.command_params(kind)} == read, kind
    assert fields.command_params("nope") is None
    frame = next(f for f in fields.command_params("maneuver") if f.name == "frame")
    assert frame.choices == command.SUPPORTED_MANEUVER_FRAMES and frame.describe().startswith(
        'frame: string, default "inertial"')
    days = next(f for f in fields.command_params("propagate") if f.name == "duration_days")
    assert days.describe().startswith("duration_days: number, optional") and "[day]" in days.describe()


# -- the field-usage map (slice TR-R2-19, decision TR-98) ---------------------------------------------


@pytest.mark.requires_basilisk
def test_the_field_usage_map_is_what_its_script_writes(tmp_path):
    """``field_usage.json`` is rebuilt whenever the build journal's field
    entries change (python scripts/build_field_usage.py). The script runs in
    its own process: it builds each template, with empty data caches."""
    import subprocess
    import sys

    written = tmp_path / "field_usage.json"
    child = subprocess.run([sys.executable, str(_ROOT / "scripts" / "build_field_usage.py"), "--output", str(written)],
                           capture_output=True, text=True, cwd=_ROOT, timeout=600)
    assert child.returncode == 0, child.stderr[-3000:]
    assert written.read_text(encoding="utf-8") == fields.USAGE_FILE.read_text(encoding="utf-8"), (
        "run python scripts/build_field_usage.py")


def test_each_path_of_the_field_usage_map_is_a_field_of_the_scenario():
    """Each key and each ``with`` path names a field (list indices as
    ``[]``); the map lists each template, built or left out with a reason;
    an entry's templates are among those built, and its module, attribute
    and source are not empty."""
    usage = json.loads(fields.USAGE_FILE.read_text(encoding="utf-8"))
    assert sorted(usage["templates"] + list(usage["left_out"])) == [path.stem for path in _TEMPLATES]
    assert all(reason for reason in usage["left_out"].values())
    numbers = {stem.split("_")[0] for stem in usage["templates"]}
    assert len(usage["fields"]) > 100
    for key, entries in usage["fields"].items():
        assert fields.usage_path(key) == key and entries, key
        for path in [key, *(other for entry in entries for other in entry["with"])]:
            assert fields.field_at(path.replace("[]", "[0]")) is not None, (key, path)
        for entry in entries:
            assert set(entry) == {"module", "attribute", "unit", "with", "templates"}, (key, entry)
            assert entry["module"] and entry["attribute"] and key not in entry["with"], (key, entry)
            assert entry["templates"] and set(entry["templates"]) <= numbers, (key, entry)


def test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it():
    """A spacecraft's dry mass sets the hub's mass in every template; a
    vector's component gives its vector's attributes; the orbit's RAAN
    gives what the whole orbit sets; a field that no build uses gives
    nothing."""
    assert fields.usage_path("spacecraft[2].sensors[10].params.nHat_B") == "spacecraft[].sensors[].params.nHat_B"
    mass = fields.used_by("spacecraft[1].dry_mass_kg")
    hub = next(entry for entry in mass if (entry["module"], entry["attribute"]) == ("Spacecraft", "hub.mHub"))
    assert hub["unit"] == "kg" and hub["field"] == "spacecraft[].dry_mass_kg" and len(hub["templates"]) == 56
    inertia = fields.used_by("spacecraft[0].inertia_kg_m2[2]")
    assert ("Spacecraft", "hub.IHubPntBc_B", "kg*m^2", "spacecraft[].inertia_kg_m2") in {
        (entry["module"], entry["attribute"], entry["unit"], entry["field"]) for entry in inertia}
    raan = fields.used_by("spacecraft[0].orbit.raan_deg")
    assert {(entry["attribute"], entry["field"]) for entry in raan} >= {
        ("hub.r_CN_NInit", "spacecraft[].orbit"), ("hub.v_CN_NInit", "spacecraft[].orbit")}
    assert all("gravity.central_body" in entry["with"] for entry in raan if entry["module"] == "Spacecraft")
    assert fields.used_by("spacecraft[0].name") == [] and fields.used_by("") == []


def test_a_path_reads_as_its_words_and_unit():
    """Audit UX-11: Compare › Inputs and the Undo messages name a field by
    its words and unit, not its path in the file; named and numbered list
    items both resolve."""
    assert fields.readable("spacecraft[my-sat].orbit.semi_major_axis_km") == ("Semi-major axis (my-sat › Orbit)",
                                                                              "km")
    assert fields.readable("spacecraft[0].orbit.raan_deg") == ("RAAN (Spacecraft 1 › Orbit)", "deg")
    assert fields.readable("sim_settings.duration_days") == ("Duration (Sim settings)", "day")
    assert fields.readable("ground_stations[Kiruna].min_elevation_deg") == ("Min elevation (Kiruna)", "deg")
    assert fields.readable("spacecraft[0].inertia_kg_m2[2]") == ("Inertia[2] (Spacecraft 1)", "kg·m²")
    # An item's own name stays as the user wrote it (E2E-04: Undo said "Gs-1").
    assert fields.readable("ground_stations[gs-1]")[0] == "gs-1 (Ground stations)"
    assert fields.readable("name") == ("Name", "")
    assert fields.readable("") == ("", "")


def test_each_field_refers_to_a_kind_of_name_or_has_fixed_choices():
    """No constant of choices is in the table of references, and each
    choice field gives values."""
    assert set(fields.REFERENCES.values()) == {"spacecraft", "ground_station", "part", "material"}
    for name, key in fields.CHOICES:
        info = next(f for f in fields.fields(fields.record(name)) if f.name == key)
        assert info.choices and not info.refers, (name, key)
