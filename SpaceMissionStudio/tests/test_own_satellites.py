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
"""The satellites that users save into the gallery (``engine.own_satellites``,
decisions OWN-1 to OWN-7): what is saved comes back in any scenario, what
belongs to the mission stays out, and the folder on the disk holds nothing
that a user cannot read, replace or delete."""

import copy
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from spacemissionstudio import scenario_files
from spacemissionstudio.engine import own_satellites as own
from spacemissionstudio.engine import satellite_gallery as gallery
from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.model3d.model import derive
from spacemissionstudio.schema.model import MaterialConfig, MaterialLibraryConfig
from spacemissionstudio.schema.scenario import GravityConfig, Scenario, SimSettings, load_scenario

TEMPLATES = gallery.SCENARIOS / "templates"
SUN = gallery.Setup(gravity=GravityConfig(third_body_perturbers=["sun"]), sim_settings=SimSettings(dynamics_task_rate_s=1.0))
ALL = [(path.name[:2], path) for path in sorted(TEMPLATES.glob("*.json"))]


def _setup(scenario) -> gallery.Setup:
    return gallery.Setup(scenario.simulation_mode == "orbit_only", scenario.gravity, scenario.sim_settings)


def _saved(key="earth-observation-150", name="My satellite", setup=SUN, **values):
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY[key].variants[0], "eo-1")
    return spacecraft, own.save(spacecraft, setup, name, "Earth observation", **values)


def _in_blank(variant):
    """The satellite in a blank scenario with everything the gallery ticks."""
    setup = gallery.set_up(gallery.Setup(orbit_only=True), {gallery.ATTITUDE}, variant)
    made = gallery.new_spacecraft(variant, "new-sat")
    return made, gallery.set_up(setup, gallery.needs(variant, made, setup), variant)


def _scenario(spacecraft, setup) -> Scenario:
    return Scenario(name="made from scratch", epoch_utc="2030-01-01T00:00:00", spacecraft=[spacecraft],
                    simulation_mode="orbit_only" if setup.orbit_only else "full_attitude", gravity=setup.gravity,
                    sim_settings=setup.sim_settings)


def test_nothing_is_saved_at_first():
    """Without the folder there are no satellites and no problems, and listing makes no folder."""
    assert own.listed() == ([], []) and not own.folder().exists()


def test_a_saved_satellite_comes_back_with_all_it_has():
    """Everything but the orbit, the mission and the name is as it was
    saved, its own drag area included, and the one given is not changed."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["earth-observation-150"].variants[0], "eo-1")
    spacecraft.orbit.semi_major_axis_km = 7200.0  # [km]
    spacecraft.enable_drag = spacecraft.enable_srp = False
    spacecraft.facets, spacecraft.model.apply_facets, spacecraft.drag_area_m2 = [], False, 3.21  # [m^2]
    before = copy.deepcopy(spacecraft)
    saved = own.save(spacecraft, SUN, "  My satellite ", "Science", "Two lines.")
    assert spacecraft == before
    (found,), problems = own.listed()
    assert problems == [] and found == saved
    assert (found.name, found.kind, found.description, found.key) == ("My satellite", "Science", "Two lines.",
                                                                       "own:my-satellite")
    made = gallery.new_spacecraft(found.variants[0], "eo-1")
    for name, value in asdict(before).items():
        if name not in ("orbit", "station_keeping"):
            assert asdict(made)[name] == value, name
    assert made.orbit == gallery._placeholder_orbit()
    assert found.facts == gallery.facts_of(before) and found.title == "My satellite, 150 kg"


@pytest.mark.parametrize(("number", "path"), ALL, ids=[number for number, _path in ALL])
def test_every_satellite_of_the_missions_can_be_saved_and_used_again(number, path):
    """Each spacecraft of each bundled mission, saved as its user would and
    added to a blank scenario, is valid and weighs the same."""
    scenario = load_scenario(path)
    for spacecraft in scenario.spacecraft[:2]:
        saved = own.save(spacecraft, _setup(scenario), f"{number} {spacecraft.name}", "Science", base_dir=path.parent)
        made, setup = _in_blank(saved.variants[0])
        _scenario(made, setup).validate()
        assert made.dry_mass_kg == pytest.approx(spacecraft.dry_mass_kg)
        assert [asdict(a) for a in made.actuators] == [asdict(a) for a in spacecraft.actuators]
        flat, setup = gallery.new_spacecraft(saved.variants[0], "flat", orbit_only=True), gallery.Setup(orbit_only=True)
        needed = gallery.needs(saved.variants[0], flat, setup)
        _scenario(flat, gallery.set_up(setup, needed, saved.variants[0])).validate()


def test_what_belongs_to_the_mission_is_not_saved():
    """The orbit, station keeping, the ground link and a target that only
    this scenario has stay out; the file names nothing of the scenario."""
    scenario = load_scenario(next(TEMPLATES.glob("19_*.json")))
    spacecraft = scenario.spacecraft[0]
    spacecraft.orbit.semi_major_axis_km = 7123.456  # [km]
    saved = own.save(spacecraft, _setup(scenario), "Antenna", "Communications")
    text = (saved.folder / own.SCENARIO).read_text(encoding="utf-8")
    assert "7123.456" not in text and scenario.name not in text
    for station in scenario.ground_stations:
        assert station.name not in text
    made = gallery.new_spacecraft(saved.variants[0], "a")
    assert made.fsw_mode != "locationPointing" and made.station_keeping is None and made.ground_link is None


def test_a_satellite_of_a_mission_far_from_the_earth_can_be_saved():
    """The satellite is saved about the Earth, whatever it flew around, and keeps its pointing at the Sun."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["sun-150"].variants[0], "s")
    for gravity in (GravityConfig("sun", third_body_perturbers=["earth"]), GravityConfig("moon", third_body_perturbers=["earth", "sun"])):
        saved = own.save(spacecraft, gallery.Setup(gravity=gravity), f"From {gravity.central_body}", "Science")
        kept = load_scenario(saved.folder / own.SCENARIO)
        assert kept.gravity.central_body == "earth" and kept.gravity.third_body_perturbers == ["sun"]
        assert kept.spacecraft[0].fsw_mode == spacecraft.fsw_mode is not None


def test_the_step_it_flew_with_is_offered():
    """Moving parts need the step they were set for: the scenario's own, not
    a mission's."""
    _spacecraft, saved = _saved()
    assert saved.variants[0].step_s == 1.0  # [s]
    _made, setup = _in_blank(saved.variants[0])
    assert setup.sim_settings.dynamics_task_rate_s == 1.0 and setup.gravity.third_body_perturbers == ["sun"]  # [s]


def test_a_saved_satellite_flies_in_a_new_scenario():
    """In Basilisk, in a scenario made of nothing but the user's satellite."""
    _spacecraft, saved = _saved()
    made, setup = _in_blank(saved.variants[0])
    setup.sim_settings.duration_days = 60.0 / 86400.0  # [day]
    result = SimulationService(_scenario(made, setup)).run()
    assert result.series["new-sat.position_N"].data.shape[0] > 1


def _with_meshes(folder: Path):
    """The cylindrical satellite of template 43 in a scenario folder of its
    own, its 3D file renamed and with a material file beside it."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["cylinder-150"].variants[0], "cyl")
    (folder / "parts").mkdir(parents=True)
    text = Path(spacecraft.model.meshes[0].path).read_text(encoding="utf-8")
    (folder / "parts" / "camera.obj").write_text("mtllib paint.mtl\n" + text, encoding="utf-8")
    (folder / "parts" / "paint.mtl").write_text("newmtl grey\n", encoding="utf-8")
    spacecraft.model.meshes[0].path, spacecraft.model.meshes[0].sha256 = "parts/camera.obj", ""
    return spacecraft


def test_imported_files_go_with_the_satellite_and_then_beside_the_scenario(tmp_path):
    """The gallery keeps its own copy of a mesh and of what it reads; a
    scenario made with it gets one at its next save. Then neither needs the
    first scenario's folder nor the gallery."""
    spacecraft = _with_meshes(tmp_path / "first")
    saved = own.save(spacecraft, SUN, "Cylinder", "Science", base_dir=tmp_path / "first")
    assert saved.has_meshes and spacecraft.model.meshes[0].path == "parts/camera.obj"
    for file in (tmp_path / "first" / "parts").iterdir():
        file.unlink()
    made, setup = _in_blank(saved.variants[0])
    path = Path(made.model.meshes[0].path)
    assert path.is_absolute() and path.is_relative_to(own.folder().resolve())

    new = tmp_path / "new"
    new.mkdir()
    scenario = _scenario(made, setup)
    plan, copied = scenario_files.copy_for_save(scenario, new, new)
    reference = scenario.spacecraft[0].model.meshes[0].path
    assert reference == f"meshes/{path.parent.name}/camera.obj" and plan.problems() == []
    assert {item.target.name for item in copied} == {"camera.obj", "paint.mtl"}
    assert all(item.target.parent == new / "meshes" / path.parent.name for item in copied)
    scenario.save(new / "scenario.json")

    again = own.save(load_scenario(new / "scenario.json").spacecraft[0], SUN, "Cylinder", "Science", base_dir=new,
                     replaces=saved)
    assert [p.name for p in (again.folder / own.MESHES).iterdir()] == [path.parent.name]  # the same file, kept once
    own.delete(again)
    assert gallery.facts_of(load_scenario(new / "scenario.json").spacecraft[0],
                            derive(scenario.spacecraft[0].model, new))["size_m"] == saved.facts["size_m"]


def test_two_files_of_one_name_do_not_meet(tmp_path):
    """Two satellites with a different ``camera.obj`` each, in one scenario: each keeps its own."""
    found = []
    for name in ("one", "two"):
        spacecraft = _with_meshes(tmp_path / name)
        with (tmp_path / name / "parts" / "camera.obj").open("a", encoding="utf-8") as file:
            file.write(f"# {name}\n")
        saved = own.save(spacecraft, SUN, name, "Science", base_dir=tmp_path / name)
        found.append(gallery.new_spacecraft(saved.variants[0], name))
    scenario = Scenario(name="both", epoch_utc="2030-01-01T00:00:00", spacecraft=found, gravity=SUN.gravity)
    plan, copied = scenario_files.copy_for_save(scenario, tmp_path, tmp_path)
    assert not plan.conflicts and len([item for item in copied if item.target.name == "camera.obj"]) == 2
    assert len({sc.model.meshes[0].path for sc in scenario.spacecraft}) == 2


def test_a_material_from_a_library_is_kept_without_its_file():
    """The model has a copy of each material, so the satellite does not need the project's library file."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["survey-100"].variants[0], "s")
    spacecraft.model.material_library = MaterialLibraryConfig("library.yaml")
    spacecraft.model.materials.append(MaterialConfig("my alloy", density_kg_m3=2700.0, library=True))  # [kg/m^3]
    saved = own.save(spacecraft, SUN, "Alloy", "Science")
    model = gallery.new_spacecraft(saved.variants[0], "s").model
    assert model.material_library is None and model.materials[-1].name == "my alloy"
    assert not model.materials[-1].library


def test_a_satellite_without_a_3d_model_can_be_saved_and_used():
    """Its mass and areas are typed: they come back, a swap to it works
    both ways, and it has no size to show."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["sun-150"].variants[0], "s")
    spacecraft.model = spacecraft.thermal = spacecraft.model_analyses = spacecraft.budgets = None
    spacecraft.facets, spacecraft.drag_area_m2 = [], 1.5  # [m^2]
    for device in [*spacecraft.sensors, *spacecraft.actuators]:
        device.mount = None
    saved = own.save(spacecraft, SUN, "Plain", "Science")
    assert saved.facts["size_m"] is None and saved.facts["bus_m"] is None and saved.facts["parts"] == 0
    for orbit_only in (False, True):
        made = gallery.new_spacecraft(saved.variants[0], "s", orbit_only=orbit_only)
        assert made.model is None and made.drag_area_m2 == 1.5 and made.dry_mass_kg == 150.0  # [m^2], [kg]
        other = gallery.new_spacecraft(gallery.BY_KEY["design-check-300"].variants[0], "o", orbit_only=orbit_only)
        setup = gallery.Setup(orbit_only, SUN.gravity, SUN.sim_settings)
        for everything in (False, True):
            swapped = gallery.swapped(other, saved.variants[0], everything=everything, orbit_only=orbit_only)
            _scenario(swapped, setup).validate()
            assert swapped.model is None and swapped.dry_mass_kg == 150.0  # [kg]


def test_plates_made_by_hand_stay_in_a_swap():
    """Plates that are not of the 3D model are the user's own: a swap to the satellite brings them."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["radar-500"].variants[0], "s")
    spacecraft.enable_drag, spacecraft.model.apply_facets = True, False
    from spacemissionstudio.schema.scenario import FacetConfig

    spacecraft.facets = [FacetConfig("plate", 4.0, [1.0, 0.0, 0.0], [0.0, 0.0, 0.0])]  # [m^2]
    saved = own.save(spacecraft, SUN, "Plate", "Science")
    other = gallery.new_spacecraft(gallery.BY_KEY["sun-150"].variants[0], "o")
    other.enable_drag = True
    assert [facet.name for facet in gallery.swapped(other, saved.variants[0]).facets] == ["plate"]
    other.enable_drag = other.enable_srp = False
    assert gallery.swapped(other, saved.variants[0]).facets == []


def test_replacing_keeps_the_place_and_describing_keeps_the_satellite():
    """A replaced satellite keeps its folder, so its new spacecraft keep
    their name; a new name or description changes nothing else."""
    _spacecraft, saved = _saved(picture=b"picture")
    other = gallery.new_spacecraft(gallery.BY_KEY["radar-500"].variants[0], "r")
    again = own.save(other, SUN, "My satellite", "Communications", replaces=saved)
    (found,), _problems = own.listed()
    assert found == again and found.folder == saved.folder and found.facts["mass_kg"] == 500.0  # [kg]
    assert not found.picture.exists()  # the old one showed another satellite
    changed = own.describe(found, "Radar Ü", "Science", "Now a radar.")
    (found,), _problems = own.listed()
    assert found == changed and (found.name, found.spacecraft_name) == ("Radar Ü", "my-satellite")
    assert found.variants == again.variants


@pytest.mark.parametrize(("name", "expected"), [("EO Demo 1", "eo-demo-1"), ("Köln / Straße", "koln-strasse"),
                                                ("Işık", "isik"), ("衛星", "satellite"), ("CON", "satellite-con"),
                                                ("../../etc", "etc")])
def test_a_folder_is_named_like_its_satellite(name, expected):
    """The name can have any letters; the folder, which also names a new
    spacecraft, has those that every system takes, and stays in the gallery's folder."""
    _spacecraft, saved = _saved("survey-100", name)
    assert saved.name == name and saved.folder == own.folder() / expected
    _spacecraft, second = _saved("survey-100", name)
    assert second.folder == own.folder() / f"{expected}-2"


@pytest.mark.parametrize("name", ["", "   ", "a" * 61, "a\nb"])
def test_a_name_that_cannot_be_one_is_refused(name):
    """Nothing is then saved."""
    with pytest.raises(own.OwnSatelliteError):
        _saved("survey-100", name)
    assert own.listed() == ([], []) and not own.folder().exists()


def test_a_spacecraft_with_a_problem_is_refused_with_the_reason(tmp_path):
    """A value that no run takes, and a 3D file that is gone: the reason is
    said and nothing is left behind."""
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["survey-100"].variants[0], "s")
    spacecraft.drag_coeff = -1.0
    with pytest.raises(own.OwnSatelliteError, match="drag_coeff"):
        own.save(spacecraft, SUN, "Bad", "Science")
    spacecraft = _with_meshes(tmp_path / "first")
    with pytest.raises(own.OwnSatelliteError, match="camera.obj"):
        own.save(spacecraft, SUN, "Gone", "Science", base_dir=tmp_path)
    assert own.listed() == ([], []) and not own.folder().exists()


def test_a_save_that_fails_leaves_what_was_there(monkeypatch):
    """A full disk: no half satellite stays, and one that was to be
    replaced is as it was, file for file."""
    before = _saved()[1]
    files = {path: path.read_bytes() for path in before.folder.rglob("*") if path.is_file()}
    write = Path.write_bytes

    def full(path, data):
        if path.name.startswith(own.FACTS):  # the last one: the others are written
            raise OSError(28, "No space left on device")
        return write(path, data)

    monkeypatch.setattr(Path, "write_bytes", full)
    with pytest.raises(own.OwnSatelliteError, match="No space left"):
        _saved(name="Another one")
    with pytest.raises(own.OwnSatelliteError, match="No space left"):
        _saved(key="radar-500", replaces=before)
    assert list(own.folder().iterdir()) == [before.folder]
    assert {path: path.read_bytes() for path in before.folder.rglob("*") if path.is_file()} == files


@pytest.mark.parametrize("damage", ["", "[]", "{}", '{"format": "other"}', "\xff", "newer", "facts", "view"])
def test_a_damaged_satellite_is_named_and_the_others_stay(damage):
    """One file that cannot be read does not hide the rest."""
    _spacecraft, good = _saved("survey-100", "Good")
    _spacecraft, bad = _saved("survey-100", "Bad")
    said = json.loads((bad.folder / own.FACTS).read_text(encoding="utf-8"))
    if damage in ("newer", "facts", "view"):
        said |= {"newer": {"version": 99}, "facts": {"facts": {"mass_kg": "heavy"}}, "view": {"view": [1.0]}}[damage]
        damage = json.dumps(said)
    (bad.folder / own.FACTS).write_bytes(damage.encode("latin-1"))
    found, problems = own.listed()
    assert found == [good] and len(problems) == 1 and "bad" in problems[0]


def test_only_a_satellite_of_the_gallery_is_deleted(tmp_path):
    """Delete takes the satellite's own folder and no other."""
    from dataclasses import replace

    _spacecraft, saved = _saved("survey-100")
    with pytest.raises(own.OwnSatelliteError):
        own.delete(replace(saved, folder=tmp_path))
    assert tmp_path.exists() and saved.folder.exists()
    own.delete(saved)
    assert own.listed() == ([], []) and not saved.folder.exists()


def test_an_older_file_is_read_as_any_older_scenario():
    """The satellite is an ordinary scenario file, so an older one is
    brought up to date as it is read (a later version of the app)."""
    _spacecraft, saved = _saved("survey-100")
    path = saved.folder / own.SCENARIO
    text = json.loads(path.read_text(encoding="utf-8"))
    text["schema_version"] -= 1
    path.write_text(json.dumps(text), encoding="utf-8")
    assert gallery.new_spacecraft(saved.variants[0], "s").dry_mass_kg == 100.0  # [kg]
