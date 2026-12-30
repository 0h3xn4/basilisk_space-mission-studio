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
"""The satellite gallery (``engine.satellite_gallery``, decisions GAL-1 to
GAL-8): it has every satellite of the bundled missions, each makes a valid
new spacecraft, a swap changes what it says and nothing else, and what the
gallery shows without reading a mission is up to date."""

import copy
from dataclasses import asdict

import pytest

from spacemissionstudio.engine import satellite_gallery as gallery
from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.schema.scenario import GravityConfig, Scenario, SimSettings, load_scenario

VARIANTS = [(satellite, variant) for satellite in gallery.SATELLITES for variant in satellite.variants]
MISSIONS = sorted((gallery.SCENARIOS / "templates").glob("*.json"))


def _scenario(spacecraft, setup) -> Scenario:
    return Scenario(name="made from scratch", epoch_utc="2030-01-01T00:00:00", spacecraft=[spacecraft],
                    simulation_mode="orbit_only" if setup.orbit_only else "full_attitude", gravity=setup.gravity,
                    sim_settings=setup.sim_settings)


def _in_blank(variant, *, attitude: bool = True):
    """The satellite in a blank scenario with everything the gallery ticks."""
    blank = gallery.Setup(orbit_only=True)
    setup = gallery.set_up(blank, {gallery.ATTITUDE} if attitude else (), variant)
    made = gallery.new_spacecraft(variant, "new-sat", orbit_only=setup.orbit_only)
    return made, gallery.set_up(setup, gallery.needs(variant, made, setup), variant)


def test_every_satellite_of_the_missions_is_in_the_gallery():
    """Each bundled mission's spacecraft has its 3D model in the gallery,
    so it can be made again from scratch."""
    offered = {gallery.model_sha256(gallery.source_spacecraft(variant)) for _satellite, variant in VARIANTS}
    missing = [f"{path.stem}: {sc.name}" for path in MISSIONS for sc in load_scenario(path).spacecraft
               if gallery.model_sha256(sc) not in offered]
    assert not missing, f"add these to engine.satellite_gallery.SATELLITES: {missing}"


def test_the_stored_facts_and_pictures_are_those_of_the_models():
    """A satellite whose 3D model changed needs its mass, size and picture
    written again (scripts/build_satellite_gallery.py)."""
    stored = gallery.facts()
    assert set(stored) == set(gallery.BY_KEY)
    assert {path.stem for path in gallery.FOLDER.glob("*.png")} == set(gallery.BY_KEY)
    for satellite in gallery.SATELLITES:
        spacecraft = gallery.source_spacecraft(satellite.variants[0])
        assert satellite.facts["model_sha256"] == gallery.model_sha256(spacecraft), (
            f"{satellite.key}: run scripts/build_satellite_gallery.py")
        assert satellite.facts["mass_kg"] == pytest.approx(spacecraft.dry_mass_kg)
        assert satellite.facts["parts"] == len(spacecraft.model.parts)


def test_names_kinds_and_versions_tell_the_satellites_apart():
    """No two satellites have the same key or the same name and mass, each
    is of a listed kind, and one with versions names them all."""
    satellites = gallery.SATELLITES
    assert len({satellite.key for satellite in satellites}) == len({satellite.title for satellite in satellites})
    assert len(gallery.BY_KEY) == len(satellites)
    for satellite in satellites:
        labels = [variant.label for variant in satellite.variants]
        assert satellite.kind in gallery.KINDS
        assert len(set(labels)) == len(labels) and (len(labels) == 1 or all(labels))


@pytest.mark.parametrize("attitude", [True, False], ids=["full attitude", "orbit only"])
def test_every_satellite_is_a_valid_new_spacecraft(attitude):
    """In a blank scenario, with what the gallery ticks for it, each is
    valid, weighs what its mission's does and has the default orbit."""
    for satellite, variant in VARIANTS:
        source = gallery.source_spacecraft(variant)
        made, setup = _in_blank(variant, attitude=attitude)
        _scenario(made, setup).validate()
        assert made.dry_mass_kg == pytest.approx(source.dry_mass_kg, rel=1e-9), satellite.key
        assert made.orbit.type == "classical_elements" and made.station_keeping is None
        assert made.ground_link is None and made.cfs is None
        assert made.drag_area_m2 > 0.0
        if attitude:
            assert [asdict(a) for a in made.actuators] == [asdict(a) for a in source.actuators]
            assert [asdict(a) for a in made.solar_arrays] == [asdict(a) for a in source.solar_arrays]
        else:
            assert not (made.actuators or made.sensors or made.solar_arrays or made.facets or made.power)


def test_a_blank_scenario_gets_what_the_satellite_needs():
    """The wings on drives need the attitude, the Sun and the step of their
    mission; the results stay as far apart as they were."""
    variant = gallery.BY_KEY["earth-observation-150"].variants[0]
    blank = gallery.Setup(orbit_only=True)
    assert set(gallery.attitude_need(variant, blank)) == {gallery.ATTITUDE}
    made, setup = _in_blank(variant)
    assert not setup.orbit_only and setup.gravity.third_body_perturbers == ["sun"]
    assert setup.sim_settings.dynamics_task_rate_s == 1.0  # [s]
    assert setup.sim_settings.effective_record_interval_s() == blank.sim_settings.effective_record_interval_s()
    assert gallery.needs(variant, made, setup) == {}
    assert blank == gallery.Setup(orbit_only=True)  # as it was
    assert gallery.attitude_need(gallery.BY_KEY["planet-probe-300"].variants[0], blank) == {}  # nothing left out


@pytest.mark.parametrize("key", ["earth-observation-150", "opening-wings-150", "servicer-330", "flexible-wings-300"])
def test_a_satellite_with_moving_parts_flies_from_scratch(key):
    """Turning and flexible wings, hinges and the arm run in Basilisk in a
    scenario made of nothing but the gallery's choice."""
    made, setup = _in_blank(gallery.BY_KEY[key].variants[0])
    setup.sim_settings.duration_days = 60.0 / 86400.0  # [day]
    result = SimulationService(_scenario(made, setup)).run()
    assert result.series["new-sat.position_N"].data.shape[0] > 1


def _own() -> object:
    """A spacecraft of the user's: the 150 kg Sun observatory with its own
    name, orbit and a thruster-free set of devices."""
    own = gallery.new_spacecraft(gallery.BY_KEY["sun-150"].variants[0], "my-sat")
    own.orbit.semi_major_axis_km = 7100.0  # [km]
    return own


def test_a_swap_of_the_body_keeps_what_is_on_board():
    """Only the body changes: the devices, the pointing, the orbit and the
    name stay, and the spacecraft given is not changed."""
    own = _own()
    before = copy.deepcopy(own)
    swapped = gallery.swapped(own, gallery.BY_KEY["imager-300"].variants[0])
    assert own == before
    changed = {name for name in vars(own) if getattr(own, name) != getattr(swapped, name)}
    assert changed <= {*gallery.BODY, "power", "thermal"} and {"model", "dry_mass_kg", "solar_arrays"} <= changed
    assert swapped.power.battery_capacity_wh == own.power.battery_capacity_wh
    assert swapped.dry_mass_kg == 300.0  # [kg]


def test_a_swap_with_everything_takes_the_devices_too():
    """The new satellite's groups replace one's own; the name, the orbit
    and the pointing stay."""
    own = _own()
    variant = gallery.BY_KEY["earth-observation-150"].variants[0]
    source = gallery.new_spacecraft(variant, "my-sat")
    swapped = gallery.swapped(own, variant, everything=True)
    for name in ("actuators", "sensors", "power", "rf_link", "data_handling", "thermal", "budgets"):
        assert getattr(swapped, name) == getattr(source, name), name
    assert (swapped.name, swapped.orbit, swapped.fsw_mode) == (own.name, own.orbit, own.fsw_mode)


@pytest.mark.parametrize("key", ["survey-100", "earth-observation-thermal-150", "design-check-300"])
def test_every_swap_is_valid_and_listed(key):
    """From satellites with and without a thermal model, mounts and wheels
    to every other one: valid either way, and a changed mass is in the list
    of changes."""
    own = gallery.new_spacecraft(gallery.BY_KEY[key].variants[0], "my-sat")
    gravity = GravityConfig(third_body_perturbers=["sun"])
    for satellite in gallery.SATELLITES:
        for everything in (False, True):
            swapped = gallery.swapped(own, satellite.variants[0], everything=everything)
            _scenario(swapped, gallery.Setup(False, gravity, SimSettings())).validate()
            listed = {change.name for change in gallery.changes(own, swapped)}
            assert ("Mass" in listed) == (f"{own.dry_mass_kg:.4g}" != f"{swapped.dry_mass_kg:.4g}"), satellite.key


def test_a_swap_for_itself_changes_nothing():
    """The same satellite again: an empty list of changes."""
    own = _own()
    assert gallery.changes(own, gallery.swapped(own, gallery.BY_KEY["sun-150"].variants[0])) == []


def test_a_swap_in_orbit_only_has_the_mean_areas():
    """Orbit only has no plates and no moving parts, but a drag area."""
    own = gallery.new_spacecraft(gallery.BY_KEY["survey-100"].variants[0], "my-sat", orbit_only=True)
    swapped = gallery.swapped(own, gallery.BY_KEY["servicer-330"].variants[0], everything=True, orbit_only=True)
    _scenario(swapped, gallery.Setup(orbit_only=True)).validate()
    assert swapped.dry_mass_kg == pytest.approx(330.0) and not swapped.hinged_segments  # [kg]
