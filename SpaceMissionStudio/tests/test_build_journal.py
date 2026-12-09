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
"""The build journal (engine.build_journal; slice TR-R2-03, decision
TR-88): each attribute that the build sets, with its value and source;
on the service only when asked; nothing kept when it is off."""

import json
import threading
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import build_journal
from spacemissionstudio.schema import load_scenario

_TOOL = Path(__file__).resolve().parent.parent
_TEMPLATES = sorted((_TOOL / "spacemissionstudio" / "scenarios" / "templates").glob("*.json"))


class _Hub:
    """A module double with a ModelTag."""

    ModelTag = "sat-1"


def test_an_entry_keeps_module_class_attribute_value_and_source():
    """A module object gives its tag and class; a tag as text has no
    class; the value is a plain copy, not the caller's object."""
    journal = build_journal.BuildJournal()
    inertia = np.diag([10.0, 20.0, 30.0])
    journal.record(_Hub(), "hub.mHub", 750.0, build_journal.FIELD, "spacecraft[0].dry_mass_kg", unit="kg")
    journal.record(_Hub(), "hub.IHubPntBc_B", inertia, build_journal.FIELD, "spacecraft[0].inertia_kg_m2",
                   unit="kg*m^2")
    journal.record("earth", "mu", 3.986004415e14, build_journal.ENGINE_DEFAULT, "constants.MU_EARTH",
                   unit="m^3/s^2")
    inertia[0, 0] = 99.0
    mass, matrix, earth = journal.entries
    assert (mass.module, mass.module_class, mass.attribute, mass.value) == ("sat-1", "_Hub", "hub.mHub", 750.0)
    assert (mass.source, mass.detail, mass.unit) == ("field", "spacecraft[0].dry_mass_kg", "kg")
    assert matrix.value == [[10.0, 0.0, 0.0], [0.0, 20.0, 0.0], [0.0, 0.0, 30.0]]
    assert (earth.module, earth.module_class, earth.source) == ("earth", "", "engine_default")
    assert len(journal) == 3


def test_each_source_kind_is_known_and_another_is_refused():
    """The four source kinds record; a fifth is a fault of the code that
    records."""
    journal = build_journal.BuildJournal()
    for kind in (build_journal.FIELD, build_journal.PARAMETER, build_journal.ENGINE_DEFAULT,
                 build_journal.BASILISK_DEFAULT):
        journal.record("m", kind, 1.0, kind)
    assert [entry.source for entry in journal.entries] == list(build_journal.SOURCE_KINDS)
    with pytest.raises(ValueError, match="unknown source kind 'scenario'"):
        journal.record("m", "x", 1.0, "scenario")


def test_lookups_by_module_and_the_value_as_built():
    """``modules`` in the order of the first entry; ``for_module`` in the
    build order; ``last`` gives the value of the last entry; the entries
    write to JSON."""
    journal = build_journal.BuildJournal()
    journal.record("sat-1", "hub.mHub", 700.0, build_journal.ENGINE_DEFAULT, "a first value")
    journal.record("spice", "zeroBase", "earth", build_journal.ENGINE_DEFAULT, "the central body")
    journal.record("sat-1", "hub.mHub", 750.0, build_journal.FIELD, "spacecraft[0].dry_mass_kg", "kg")
    journal.record("sat-1", "hub.r_BcB_B", (0.0, 0.0, 0.1), build_journal.BASILISK_DEFAULT, unit="m")
    journal.record("sat-1", "other", object(), build_journal.PARAMETER, "fsw_params.k")
    assert journal.modules() == ["sat-1", "spice"]
    assert [entry.attribute for entry in journal.for_module("sat-1")] == [
        "hub.mHub", "hub.mHub", "hub.r_BcB_B", "other"]
    assert journal.last("sat-1", "hub.mHub").value == 750.0
    assert journal.last("sat-1", "hub.r_BcB_B").value == [0.0, 0.0, 0.1]
    assert journal.last("sat-1", "absent") is None and journal.for_module("absent") == []
    found = json.loads(json.dumps(journal.as_dicts()))
    assert found[2] == {"module": "sat-1", "module_class": "", "attribute": "hub.mHub", "value": 750.0,
                        "source": "field", "detail": "spacecraft[0].dry_mass_kg", "unit": "kg"}
    assert found[4]["value"].startswith("<object object")


def test_without_an_active_journal_record_keeps_nothing():
    """When no journal is active, :func:`record` does nothing and checks
    nothing; :data:`OFF` stays empty."""
    assert build_journal.active() is build_journal.OFF
    assert not build_journal.enabled()
    build_journal.record(_Hub(), "hub.mHub", 750.0, build_journal.FIELD, "spacecraft[0].dry_mass_kg")
    build_journal.record(_Hub(), "hub.mHub", 750.0, "not a kind")
    assert len(build_journal.OFF) == 0 and build_journal.OFF.entries == () and build_journal.OFF.modules() == []
    assert build_journal.OFF.as_dicts() == [] and build_journal.OFF.last("sat-1", "hub.mHub") is None


def test_recording_is_for_the_block_and_the_thread():
    """The journal is active in its block only, a nested block restores
    the outer journal, and another thread does not see it."""
    outer, inner = build_journal.BuildJournal(), build_journal.BuildJournal()
    seen_in_thread = []
    with build_journal.recording(outer):
        build_journal.record("a", "x", 1, build_journal.PARAMETER)
        with build_journal.recording(inner):
            build_journal.record("b", "y", 2, build_journal.PARAMETER)
        build_journal.record("a", "z", 3, build_journal.PARAMETER)
        thread = threading.Thread(target=lambda: seen_in_thread.append(build_journal.active()))
        thread.start()
        thread.join()
    assert [entry.attribute for entry in outer.entries] == ["x", "z"]
    assert [entry.attribute for entry in inner.entries] == ["y"]
    assert seen_in_thread == [build_journal.OFF]
    assert build_journal.active() is build_journal.OFF


def test_a_journaled_method_records_in_its_objects_journal_even_after_an_error():
    """``journaled`` makes the object's ``journal`` active while the
    method runs; after an error, no journal is active."""

    class _Builder:
        def __init__(self, journal):
            self.journal = journal

        @build_journal.journaled
        def build(self, fail=False):
            build_journal.record("m", "x", 1.0, build_journal.FIELD, "f")
            if fail:
                raise RuntimeError("stop")
            return build_journal.enabled()

    journal = build_journal.BuildJournal()
    assert _Builder(journal).build() is True
    with pytest.raises(RuntimeError):
        _Builder(journal).build(fail=True)
    assert len(journal) == 2 and build_journal.active() is build_journal.OFF
    assert _Builder(build_journal.OFF).build() is False


@pytest.mark.requires_basilisk
def test_the_service_has_a_journal_only_when_asked():
    """A service has :data:`OFF` by default and a journal with
    ``journal=True``. Its build reaches the journal: a simulation class
    double records when the build makes its process."""
    from Basilisk.utilities import SimulationBaseClass

    from spacemissionstudio.engine.service import SimulationService

    class _Recording(SimulationBaseClass.SimBaseClass):
        def CreateNewProcess(self, name, priority=-1):  # noqa: N802 - Basilisk's name
            build_journal.record(name, "priority", priority, build_journal.ENGINE_DEFAULT, "engine.service.build")
            return super().CreateNewProcess(name, priority)

    template = next(p for p in _TEMPLATES if p.name.startswith("01_"))
    off = SimulationService(load_scenario(template), simulation_class=_Recording)
    assert off.journal is build_journal.OFF
    off.build()
    assert len(off.journal) == 0

    service = SimulationService(load_scenario(template), simulation_class=_Recording, journal=True)
    assert service.journal is not build_journal.OFF and service.journal.enabled
    service.build()
    assert [(e.module, e.attribute, e.value, e.source) for e in service.journal.for_module("dynProcess")] == [
        ("dynProcess", "priority", 100, "engine_default")]
    assert build_journal.active() is build_journal.OFF


# -- the dynamics and gravity of the build (slice TR-R2-04) ---------------------------------------------


def _built(prefix: str, journal: bool = True):
    """The service of the template whose name starts with ``prefix``, built
    (not initialised)."""
    from spacemissionstudio.engine.service import SimulationService

    template = next(p for p in _TEMPLATES if p.name.startswith(prefix))
    service = SimulationService(load_scenario(template), journal=journal)
    service.build(initialize=False)
    return service


def _paths(detail: str) -> list[str]:
    """The field paths of a ``FIELD`` entry's detail: before the note."""
    return detail.split(" (")[0].split(", ")


@pytest.mark.requires_basilisk
def test_template_01_records_its_hub_integrator_step_and_earth():
    """The hub mass names ``spacecraft[0].dry_mass_kg``; inertia, centre of
    mass, initial state, integrator and its tolerances, the dynamics step
    and Earth's gravity body are recorded with their sources and units."""
    from spacemissionstudio.engine.service import integrator_tolerances

    service = _built("01_")
    journal, sc_config = service.journal, service.scenario.spacecraft[0]
    sc_object = service.spacecraft_handles[sc_config.name].sc_object
    mass = journal.last(sc_config.name, "hub.mHub")
    assert (mass.value, mass.source, mass.detail, mass.unit) == (
        sc_config.dry_mass_kg, build_journal.FIELD, "spacecraft[0].dry_mass_kg", "kg")
    assert mass.value == sc_object.hub.mHub and mass.module_class == "Spacecraft"
    inertia = journal.last(sc_config.name, "hub.IHubPntBc_B")
    assert np.allclose(inertia.value, np.reshape(sc_config.inertia_kg_m2, (3, 3)))
    assert (inertia.detail, inertia.unit) == ("spacecraft[0].inertia_kg_m2", "kg*m^2")
    for attribute, detail, unit in (("hub.r_BcB_B", "spacecraft[0].center_of_mass_b_m", "m"),
                                    ("hub.sigma_BNInit", "spacecraft[0].sigma_bn_init", ""),
                                    ("hub.omega_BN_BInit", "spacecraft[0].omega_bn_b_init_rad_s", "rad/s")):
        entry = journal.last(sc_config.name, attribute)
        assert (entry.source, entry.detail, entry.unit) == (build_journal.FIELD, detail, unit), attribute
    position, velocity = journal.last(sc_config.name, "hub.r_CN_NInit"), journal.last(sc_config.name, "hub.v_CN_NInit")
    assert np.allclose(position.value, np.ravel(sc_object.hub.r_CN_NInit)) and position.unit == "m"
    assert np.allclose(velocity.value, np.ravel(sc_object.hub.v_CN_NInit)) and velocity.unit == "m/s"
    assert _paths(position.detail) == ["spacecraft[0].orbit", "gravity.central_body"]
    integrator = journal.last(sc_config.name, "integrator")
    assert (integrator.value, integrator.source, integrator.detail) == (
        "svIntegratorRKF78", build_journal.FIELD, "sim_settings.integrator")
    relative = journal.last(sc_config.name, "integrator.relTol")
    assert (relative.value, relative.source, relative.detail) == (
        integrator_tolerances("rkf78", service.scenario)[0], build_journal.PARAMETER,
        "dynamics.integrator_relative_tolerance")
    assert journal.last(sc_config.name, "integrator.absTol").source == build_journal.PARAMETER
    step = journal.last("dynTask", "TaskData.TaskPeriod")
    assert (step.value, step.unit) == (round(service.scenario.sim_settings.dynamics_task_rate_s * 1e9), "ns")
    mu = journal.last("gravBody.earth", "mu")
    assert (mu.value, mu.source, mu.unit) == (service.mu, build_journal.BASILISK_DEFAULT, "m^3/s^2")
    central = journal.last("gravBody.earth", "isCentralBody")
    assert (central.value, central.source, central.detail) == (True, build_journal.FIELD, "gravity.central_body")
    assert journal.last("gravBody.earth", "gravityModel") is None  # point mass: no field
    assert journal.last(sc_config.name, "gravField.gravBodies").value == ["gravBody.earth"]


@pytest.mark.requires_basilisk
def test_each_hub_of_a_constellation_names_its_own_spacecraft_and_the_field_is_recorded():
    """Template 04: each hub's entries name its own index; each FIELD
    entry's paths are fields of the scenario; Earth's spherical harmonics
    and the third bodies are recorded."""
    from spacemissionstudio.schema import fields

    service = _built("04_")
    journal, scenario = service.journal, service.scenario
    assert len(scenario.spacecraft) > 1
    for index, sc_config in enumerate(scenario.spacecraft):
        mass = journal.last(sc_config.name, "hub.mHub")
        assert (mass.value, mass.detail) == (sc_config.dry_mass_kg, f"spacecraft[{index}].dry_mass_kg")
        assert journal.last(sc_config.name, "hub.IHubPntBc_B").detail == f"spacecraft[{index}].inertia_kg_m2"
    for entry in journal.entries:
        if entry.source == build_journal.FIELD:
            for path in _paths(entry.detail):
                assert fields.field_at(path) is not None, (entry.module, entry.attribute, path)
    degree = journal.last("gravBody.earth", "gravityModel.maxDeg")
    assert (degree.value, degree.detail) == (scenario.gravity.central_body_degree, "gravity.central_body_degree")
    assert journal.last("gravBody.earth", "gravityModel.cBar").value == service.gravity_field.path.name
    for k, name in enumerate(scenario.gravity.third_body_perturbers):
        assert journal.last(f"gravBody.{name}", "planetName").detail == f"gravity.third_body_perturbers[{k}]"
        assert journal.last(f"gravBody.{name}", "isCentralBody").value is False


@pytest.mark.requires_basilisk
def test_a_hub_mass_with_propellant_names_each_field():
    """Template 05: the hub mass is the dry mass plus the station-keeping
    propellant, and its detail names both fields."""
    service = _built("05_")
    sc_config = service.scenario.spacecraft[1]
    mass = service.journal.last(sc_config.name, "hub.mHub")
    assert mass.value == pytest.approx(sc_config.dry_mass_kg + sc_config.station_keeping.propellant_kg)
    assert _paths(mass.detail) == ["spacecraft[1].dry_mass_kg", "spacecraft[1].station_keeping.propellant_kg"]


@pytest.mark.requires_basilisk
def test_a_build_without_the_journal_records_and_computes_nothing_for_it(monkeypatch):
    """Without ``journal=True`` the build keeps no entry and does not call
    the helpers that make entries only for the journal."""
    from spacemissionstudio.engine import (data_handling, gravity_field, service as service_module, shadows,
                                           solar_arrays, solar_degradation)

    def refuse(*args, **kwargs):
        raise AssertionError("a journal helper ran with the journal off")

    for owner, name in ((service_module, "_journal_hub"), (service_module, "_journal_gravity_bodies"),
                        (gravity_field, "_journal"), (service_module, "_journal_spice"),
                        (service_module, "_journal_eclipse"), (service_module, "_journal_atmosphere"),
                        (service_module, "_journal_drag"), (service_module, "_journal_drag_inputs"),
                        (service_module, "_journal_srp"), (service_module, "_journal_magnetic_field"),
                        (shadows, "journal_spacecraft"), (service_module, "_journal_power"),
                        (service_module, "_journal_comms_sink"), (service_module, "_journal_ground_station"),
                        (service_module, "_access_links"), (solar_arrays, "_journal_effector"),
                        (solar_arrays, "_journal_panel"), (data_handling, "_journal_gate"),
                        (data_handling, "_journal_data_handling"), (solar_degradation, "journal")):
        monkeypatch.setattr(owner, name, refuse)
    service = _built("05_", journal=False)
    assert service.journal is build_journal.OFF and len(service.journal) == 0
    assert service.scSim is not None


# -- the environment and the forces of the build (slice TR-R2-05) ---------------------------------------


def _built_from(scenario):
    """The service of ``scenario``, built with the journal (not
    initialised)."""
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(scenario, journal=True)
    service.build(initialize=False)
    return service


def _template(prefix: str):
    """The scenario of the template whose name starts with ``prefix``."""
    return load_scenario(next(p for p in _TEMPLATES if p.name.startswith(prefix)))


def _check_field_paths(journal) -> None:
    """Each path of each ``FIELD`` entry names a field of the scenario."""
    from spacemissionstudio.schema import fields

    for entry in journal.entries:
        if entry.source == build_journal.FIELD:
            for path in _paths(entry.detail):
                assert fields.field_at(path) is not None, (entry.module, entry.attribute, path)


def _source(entry) -> tuple:
    """``(source, detail, unit)`` of ``entry``."""
    return entry.source, entry.detail, entry.unit


@pytest.mark.requires_basilisk
def test_template_26_records_facet_forces_atmosphere_space_weather_spice_and_magnetic_field():
    """Template 26: the facets of drag and SRP name each facet's fields;
    the MSIS chain, the space-weather file, SPICE, the mid-step
    orientation, the eclipse and the WMM field are recorded with their
    sources and units, and each FIELD path is a field."""
    service = _built("26_")
    journal, scenario = service.journal, service.scenario
    sc_config = scenario.spacecraft[0]
    name, facets = sc_config.name, sc_config.facets
    _check_field_paths(journal)

    areas = journal.last(f"{name}Drag", "scGeometry.facetAreas")
    assert areas.value == [facet.area_m2 for facet in facets] and areas.unit == "m^2"
    assert _paths(areas.detail) == [f"spacecraft[0].facets[{k}].area_m2" for k in range(len(facets))]
    assert areas.module_class == "FacetDragDynamicEffector"
    density = journal.last(f"{name}Drag", "atmoDensInMsg")
    assert (density.value, _paths(density.detail)) == ("msisAtmosphere.envOutMsgs[0]", ["space_weather.atmosphere_model"])
    diffuse = journal.last(f"{name}Srp", "scGeometry.facetDiffuseCoeffList")
    assert diffuse.value == [facet.diffuse_coeff for facet in facets] and diffuse.source == build_journal.FIELD
    assert journal.last(f"{name}Srp", "sunEclipseInMsg").value == "eclipse.eclipseOutMsgs[0]"
    flux = journal.last(f"{name}Srp", "SOLAR_FLUX_EARTH")
    assert (flux.source, flux.unit) == (build_journal.BASILISK_DEFAULT, "W/m^2") and flux.value > 1300.0

    weather = journal.last("spaceWeatherData", "loadSpaceWeatherFile")
    assert weather.source == build_journal.FIELD and weather.value.endswith(".csv")
    assert _paths(weather.detail)[0] == "space_weather.source"
    assert journal.last("msisAtmosphere", "epochInMsg").detail.startswith("epoch_utc")
    assert len(journal.last("msisAtmosphere", "swDataInMsgs").value) == 23
    reach = journal.last("msisAtmosphere", "envMaxReach")
    assert (reach.source, reach.unit) == (build_journal.BASILISK_DEFAULT, "m")
    assert journal.last("msisAtmosphere", "scStateInMsgs[0]").value == f"geodeticProxy_{name}.scStateOutMsg"
    assert journal.last("zeroWind", "scStateInMsgs[0]").detail == "spacecraft[0].enable_drag"

    spice = service.spice_object
    epoch = journal.last("SpiceInterfaceData", "UTCCalInit")
    assert (epoch.value, epoch.source, _paths(epoch.detail)) == (spice.UTCCalInit, build_journal.FIELD, ["epoch_utc"])
    zero_base = journal.last("SpiceInterfaceData", "zeroBase")
    assert (zero_base.value, zero_base.detail.split(" (")[0]) == (scenario.gravity.central_body, "gravity.central_body")
    kernels = [entry for entry in journal.for_module("SpiceInterfaceData") if entry.attribute == "loadSpiceKernel"]
    assert "de430.bsp" in kernels[0].value and kernels[0].source == build_journal.ENGINE_DEFAULT
    frames = journal.last("SpiceInterfaceData", "planetFrames")
    assert frames.value == list(spice.planetFrames)
    assert frames.source == (build_journal.ENGINE_DEFAULT if service.earth_frame == "ITRF93"
                             else build_journal.BASILISK_DEFAULT)
    shift = journal.last("midStepOrientation_earth", "shift_s")
    assert shift.value == -0.5 * scenario.sim_settings.dynamics_task_rate_s and shift.unit == "s"

    shadow = journal.last("eclipse", "planetInMsgs")
    assert shadow.value == ["SpiceInterfaceData.planetStateOutMsgs[0]"]
    assert _paths(shadow.detail) == ["gravity.central_body"]
    assert journal.last("eclipse", "positionInMsgs[0]").value == f"{name}.scStateOutMsg"

    wmm = journal.last("magneticFieldWMM", "configureWMMFile")
    assert wmm.source == build_journal.ENGINE_DEFAULT and "model epoch 20" in wmm.detail
    assert journal.last("magneticFieldWMM", "epochInMsg").source == build_journal.FIELD
    radius = journal.last("magneticFieldWMM", "planetRadius")
    assert (radius.value, radius.unit) == (service.central_radius_m, "m")


@pytest.mark.requires_basilisk
def test_cannonball_drag_and_srp_name_each_spacecraft_and_read_back_from_the_modules():
    """Template 04: each spacecraft's drag area and coefficient and its SRP
    area and coefficient name its own index and equal what the module
    holds; the flux and the cannonball model are Basilisk's."""
    service = _built("04_")
    journal = service.journal
    for index, sc_config in enumerate(service.scenario.spacecraft):
        handle = service.spacecraft_handles[sc_config.name]
        area = journal.last(f"{sc_config.name}Drag", "coreParams.projectedArea")
        assert _source(area) == (build_journal.FIELD, f"spacecraft[{index}].drag_area_m2", "m^2")
        assert area.value == handle.drag_effector.coreParams.projectedArea
        coefficient = journal.last(f"{sc_config.name}Drag", "coreParams.dragCoeff")
        assert _source(coefficient) == (build_journal.FIELD, f"spacecraft[{index}].drag_coeff", "")
        srp_area = journal.last(f"{sc_config.name}Srp", "area")
        assert _source(srp_area) == (build_journal.FIELD, f"spacecraft[{index}].srp_area_m2", "m^2")
        assert srp_area.value == handle.srp_effector.area
        reflection = journal.last(f"{sc_config.name}Srp", "coefficientReflection")
        assert (reflection.value, reflection.detail) == (sc_config.srp_coeff, f"spacecraft[{index}].srp_coeff")
        assert journal.last(f"{sc_config.name}Srp", "useCannonballModel").source == build_journal.BASILISK_DEFAULT
        assert journal.last(f"{sc_config.name}Drag", "windVelInMsg").value == f"zeroWind.envOutMsgs[{index}]"
        assert journal.last(f"{sc_config.name}Srp", "sunEclipseInMsg").value == f"eclipse.eclipseOutMsgs[{index}]"


@pytest.mark.requires_basilisk
def test_a_tabular_and_an_exponential_atmosphere_give_their_sources():
    """Template 42: the table is the field ``space_weather.atmosphere_table``
    and its radius SpaceMissionStudio's; with ``"exponential"`` the base
    density and the scale height are Basilisk's helper's. Neither has
    space-weather entries."""
    service = _built("42_")
    journal = service.journal
    _check_field_paths(journal)
    altitudes = journal.last("tabularAtmosphere", "altList")
    assert altitudes.source == build_journal.FIELD and _paths(altitudes.detail) == ["space_weather.atmosphere_table"]
    radius = journal.last("tabularAtmosphere", "planetRadius")
    assert (radius.source, radius.value, radius.unit) == (
        build_journal.ENGINE_DEFAULT, service.atmosphere_module.planetRadius, "m")
    assert journal.for_module("spaceWeatherData") == []
    name = service.scenario.spacecraft[0].name
    assert journal.last(f"{name}Drag", "atmoDensInMsg").value == "tabularAtmosphere.envOutMsgs[0]"

    scenario = _template("42_")
    scenario.space_weather.atmosphere_model = "exponential"
    journal = _built_from(scenario).journal
    density = journal.last("exponentialAtmosphere", "baseDensity")
    assert (density.source, density.unit) == (build_journal.BASILISK_DEFAULT, "kg/m^3") and density.value > 1.0
    height = journal.last("exponentialAtmosphere", "scaleHeight")
    assert (height.detail, height.unit) == ("simSetPlanetEnvironment.exponentialAtmosphere: earth", "m")
    assert journal.for_module("msisAtmosphere") == []


@pytest.mark.requires_basilisk
def test_each_tracked_body_s_shadow_and_their_product_are_recorded():
    """With ``dynamics.shadowing_bodies = "tracked_bodies"`` the Moon has
    its own eclipse module, named by its perturber field, and each
    spacecraft's combined shadow names the messages it multiplies."""
    from spacemissionstudio.config.registry import Configuration

    scenario = _template("02_")
    scenario.configuration = Configuration(overrides={"dynamics.shadowing_bodies": "tracked_bodies"})
    service = _built_from(scenario)
    journal = service.journal
    _check_field_paths(journal)
    moon = scenario.gravity.third_body_perturbers.index("moon")
    own = journal.last("eclipse_moon", "planetInMsgs")
    assert own.source == build_journal.FIELD and _paths(own.detail) == [f"gravity.third_body_perturbers[{moon}]"]
    name = scenario.spacecraft[0].name
    combined = journal.last(f"combinedEclipse_{name}", "eclipseInMsgs")
    assert combined.value == ["eclipse.eclipseOutMsgs[0]", "eclipse_moon.eclipseOutMsgs[0]"]
    assert (combined.source, combined.detail.split(" (")[0]) == (build_journal.PARAMETER, "dynamics.shadowing_bodies")
    assert journal.last("eclipse_moon", "positionInMsgs[0]").value == f"{name}.scStateOutMsg"


@pytest.mark.requires_basilisk
def test_a_build_without_the_journal_makes_no_power_or_data_entries(monkeypatch):
    """Template 26 (power, data handling, a link gate, a ground station)
    and template 27 (flexible arrays) build without calling a helper of
    the journal when it is off."""
    from spacemissionstudio.engine import data_handling, service as service_module, solar_arrays

    def refuse(*args, **kwargs):
        raise AssertionError("a journal helper ran with the journal off")

    for owner, name in ((service_module, "_journal_power"), (service_module, "_journal_ground_station"),
                        (service_module, "_access_links"), (solar_arrays, "_journal_effector"),
                        (solar_arrays, "_journal_panel"), (data_handling, "_journal_gate"),
                        (data_handling, "_journal_data_handling")):
        monkeypatch.setattr(owner, name, refuse)
    for prefix in ("26_", "27_"):
        service = _built(prefix, journal=False)
        assert service.journal is build_journal.OFF and len(service.journal) == 0


# -- power, data handling and the link of the build (slice TR-R2-06) ------------------------------------


@pytest.mark.requires_basilisk
def test_template_26_records_power_data_handling_link_gate_and_ground_station():
    """Template 26: the body panel, the bus load and the battery; the
    instruments, the storage, the transmitter, the power sinks and the
    ledger; the link gate and the ground station: each with its source,
    unit and field path, equal to what the module holds."""
    service = _built("26_")
    journal, scenario = service.journal, service.scenario
    sc_config = scenario.spacecraft[0]
    name, power, block = sc_config.name, sc_config.power, sc_config.data_handling
    handle = service.spacecraft_handles[name]
    _check_field_paths(journal)

    area = journal.last(f"{name}SolarPanel", "panelArea")
    assert _source(area) == (build_journal.FIELD, "spacecraft[0].power.panel_area_m2", "m^2")
    assert area.value == power.panel_area_m2 and area.module_class == "SimpleSolarPanel"
    assert journal.last(f"{name}SolarPanel", "nHat_B").detail == "spacecraft[0].power.panel_normal_b"
    load = journal.last(f"{name}BusPowerSink", "nodePowerOut")
    assert (load.value, load.unit) == (-power.bus_idle_power_w, "W")
    capacity = journal.last(f"{name}Battery", "storageCapacity")
    assert (capacity.value, capacity.unit) == (power.battery_capacity_wh * 3600.0, "W*s")
    assert capacity.value == handle.battery_module.storageCapacity
    charge = journal.last(f"{name}Battery", "storedCharge_Init")
    assert _paths(charge.detail) == ["spacecraft[0].power.battery_initial_soc", "spacecraft[0].power.battery_capacity_wh"]
    nodes = [entry.value for entry in journal.for_module(f"{name}Battery") if entry.attribute == "addPowerNodeToModel"]
    assert nodes[:2] == [f"{name}SolarPanel.nodePowerOutMsg", f"{name}BusPowerSink.nodePowerOutMsg"]
    assert f"{name}TransmitterPowerSink.nodePowerOutMsg" in nodes

    rate = journal.last(f"{name}Instrument_{block.instruments[0].name}", "nodeBaudRate")
    assert _source(rate) == (build_journal.FIELD, "spacecraft[0].data_handling.instruments[0].data_rate_bps", "bit/s")
    storage = journal.last(f"{name}DataStorage", "storageCapacity")
    assert (storage.value, storage.unit) == (round(block.storage_capacity_gbit * 1e9), "bit")
    downlink = journal.last(f"{name}Transmitter", "nodeBaudRate")
    assert (downlink.value, _paths(downlink.detail)) == (-sc_config.rf_link.data_rate_bps,
                                                         ["spacecraft[0].rf_link.data_rate_bps"])
    packet = journal.last(f"{name}Transmitter", "packetSize")
    assert (packet.source, packet.detail.split(" (")[0], packet.unit) == (
        build_journal.PARAMETER, "data_handling.packet_size_bits", "bit")
    transmitter_sink = journal.last(f"{name}TransmitterPowerSink", "nodePowerOut")
    assert (transmitter_sink.value, transmitter_sink.source, transmitter_sink.module_class) == (
        0.0, build_journal.ENGINE_DEFAULT, "SimplePowerSink")
    assert journal.last(f"{name}DataLedger", "transmitterPowerW").value == block.transmitter_power_w

    margin = journal.last(f"{name}DownlinkGate", "marginAtOneMetreDb")
    assert margin.unit == "dB" and margin.value == handle.link_gate.marginAtOneMetreDb
    assert _paths(margin.detail) == ["spacecraft[0].rf_link", "ground_stations[0]"]
    required = journal.last(f"{name}DownlinkGate", "requiredMarginDb")
    assert (required.source, required.detail) == (build_journal.PARAMETER, "link.required_margin_db")
    station = scenario.ground_stations[0]
    assert (journal.last(f"{name}DownlinkGate", "accessInMsgs[0]").value
            == f"groundStation_{station.name}.accessOutMsgs[0]")
    elevation = journal.last(f"groundStation_{station.name}", "minimumElevation")
    assert _source(elevation) == (build_journal.FIELD, "ground_stations[0].min_elevation_deg (deg to rad)", "rad")
    assert elevation.value == pytest.approx(np.radians(station.min_elevation_deg))
    location = journal.last(f"groundStation_{station.name}", "r_LP_P_Init")
    assert _paths(location.detail)[:3] == ["ground_stations[0].latitude_deg", "ground_stations[0].longitude_deg",
                                          "ground_stations[0].altitude_m"]
    assert location.unit == "m" and np.linalg.norm(location.value) > 6.3e6


@pytest.mark.requires_basilisk
def test_template_27_records_each_flexible_array_and_its_power_panel():
    """Template 27: each array's mass, hinge, stiffness and damping name
    the array's fields; its power panel's area is span x width and it
    feeds the battery."""
    from spacemissionstudio.engine import solar_arrays

    service = _built("27_")
    journal = service.journal
    sc_config = service.scenario.spacecraft[0]
    _check_field_paths(journal)
    nodes = [entry.value for entry in journal.for_module(f"{sc_config.name}Battery")
             if entry.attribute == "addPowerNodeToModel"]
    for index, array in enumerate(sc_config.solar_arrays):
        tag, at = f"{sc_config.name}Array_{array.name}", f"spacecraft[0].solar_arrays[{index}]"
        mass = journal.last(tag, "mass")
        assert _source(mass) == (build_journal.FIELD, f"{at}.mass_kg", "kg") and mass.value == array.mass_kg
        assert mass.module_class == "HingedRigidBodyStateEffector"
        stiffness = journal.last(tag, "k")
        assert stiffness.value == pytest.approx(solar_arrays.hinge_stiffness_damping(array)[0])
        assert f"{at}.first_mode_hz" in _paths(stiffness.detail) and stiffness.unit == "N*m/rad"
        assert f"{at}.damping_ratio" in _paths(journal.last(tag, "c").detail)
        assert journal.last(tag, "r_HB_B").value == [float(v) for v in array.hinge_position_b]
        if array.generates_power:
            panel = journal.last(f"{sc_config.name}ArrayPower_{array.name}", "panelArea")
            assert panel.value == pytest.approx(array.span_m * array.width_m) and panel.unit == "m^2"
            assert f"{sc_config.name}ArrayPower_{array.name}.nodePowerOutMsg" in nodes


@pytest.mark.requires_basilisk
def test_comms_pointing_power_sink_and_solar_degradation_are_recorded():
    """Template 19 with ``power.degradation = "yearly_rate"``: the comms
    sink starts at 0 W and feeds the battery; the degradation module
    gives its model and parameters as PARAMETER and its panels."""
    from spacemissionstudio.config.registry import Configuration

    scenario = _template("19_")
    scenario.configuration = Configuration(overrides={"power.degradation": "yearly_rate"})
    service = _built_from(scenario)
    journal = service.journal
    _check_field_paths(journal)
    name = scenario.spacecraft[0].name
    sink = journal.last(f"{name}CommsPowerSink", "nodePowerOut")
    assert (sink.value, sink.source, sink.unit) == (0.0, build_journal.ENGINE_DEFAULT, "W")
    feeds = [entry for entry in journal.for_module(f"{name}Battery") if entry.attribute == "addPowerNodeToModel"]
    assert feeds[-1].detail == "spacecraft[0].comms_pointing.comms_power_w"
    model = journal.last(f"{name}PanelDegradation", "degradation.model")
    assert (model.value, model.source, model.detail) == ("yearly_rate", build_journal.PARAMETER, "power.degradation")
    rate = journal.last(f"{name}PanelDegradation", "degradation.per_year")
    assert (rate.detail, rate.unit) == ("power.degradation_per_year", "1/yr")
    assert journal.last(f"{name}PanelDegradation", "degradation.dose_fit_c") is None
    assert journal.last(f"{name}PanelDegradation", "panels").value == [f"{name}SolarPanel"]


# -- flight software, guidance and control of the build (slice TR-R2-07) --------------------------------


@pytest.mark.requires_basilisk
def test_template_14_records_the_gains_as_applied_guidance_and_navigation():
    """Template 14: K and P are the engine's defaults scaled by the
    inertia, as applied, and the detail names the inertia field; Ki and
    the integral limit are the engine's; the Sun heading of sunSafePoint
    is the CSS estimate (FIELD use_css_estimation); each copy of a sun
    sensor and the estimator name the sensor's fields; simpleNav has no
    error."""
    from spacemissionstudio.engine import control_gains, solar_arrays

    service = _built("14_")
    journal, sc_config = service.journal, service.scenario.spacecraft[0]
    name = sc_config.name
    _check_field_paths(journal)
    assert "K" not in sc_config.control_params and "P" not in sc_config.control_params
    gains = control_gains.default_mrp_gains_for_inertia(solar_arrays.fsw_inertia_kg_m2(sc_config))
    for attribute, unit in (("K", "N*m"), ("P", "N*m*s")):
        gain = journal.last(f"{name}_mrpFeedback", attribute)
        assert gain.value == pytest.approx(gains[attribute]) and gain.unit == unit
        assert gain.source == build_journal.ENGINE_DEFAULT and gain.module_class == "mrpFeedback"
        assert "spacecraft[0].inertia_kg_m2" in gain.detail and "engine.control_gains" in gain.detail
    integral = journal.last(f"{name}_mrpFeedback", "Ki")
    assert (integral.value, integral.source) == (-1.0, build_journal.ENGINE_DEFAULT)
    inertia = journal.last(f"{name}_mrpFeedback", "vehConfigInMsg.ISCPntB_B")
    assert inertia.value == solar_arrays.fsw_inertia_kg_m2(sc_config) and inertia.unit == "kg*m^2"
    assert journal.last(f"{name}_mrpFeedback", "guidInMsg").value == f"{name}_sunSafePoint.attGuidanceOutMsg"
    assert journal.last(f"{name}_rwMotorTorque", "vehControlInMsg").value == f"{name}_mrpFeedback.cmdTorqueOutMsg"

    sun = journal.last(f"{name}_sunSafePoint", "sunDirectionInMsg")
    assert (sun.value, sun.source) == (f"{name}_cssWlsEst.navStateOutMsg", build_journal.FIELD)
    assert _paths(sun.detail) == ["spacecraft[0].fsw_params.use_css_estimation"]
    assert journal.last(f"{name}_sunSafePoint", "imuInMsg").value == f"{name}_simpleNav.attOutMsg"
    css = [k for k, sensor in enumerate(sc_config.sensors) if sensor.kind == "coarse_sun_sensor"]
    normals = journal.last(f"{name}_cssWlsEst", "cssConfigInMsg.nHat_B")
    assert normals.value == [[float(v) for v in sc_config.sensors[k].params["nHat_B"]] for k in css]
    assert _paths(normals.detail) == [f"spacecraft[0].sensors[{k}].params.nHat_B" for k in css]
    first = sc_config.sensors[css[0]]
    fov = journal.last(f"{name}_{first.name}_est", "fov")
    assert fov.value == pytest.approx(np.radians(first.params["fov_deg"]) / 2.0) and fov.unit == "rad"
    assert journal.last(f"{name}_cssConstellation_est", "sensorList").value == [
        f"{name}_{sc_config.sensors[k].name}_est" for k in css]
    nav = journal.last(f"{name}_simpleNav", "PMatrix")
    assert nav.source == build_journal.BASILISK_DEFAULT and not np.any(nav.value)


@pytest.mark.requires_basilisk
def test_gains_and_integral_of_the_scenario_are_fields():
    """Template 14 with ``control_params`` K, P, Ki and integral_limit:
    each gain as applied is FIELD with its own path."""
    scenario = _template("14_")
    scenario.spacecraft[0].control_params = {"K": 0.5, "P": 4.0, "Ki": 0.002, "integral_limit": 0.1}
    journal = _built_from(scenario).journal
    _check_field_paths(journal)
    tag = f"{scenario.spacecraft[0].name}_mrpFeedback"
    for attribute, key, value in (("K", "K", 0.5), ("P", "P", 4.0), ("Ki", "Ki", 0.002),
                                  ("integralLimit", "integral_limit", 0.1)):
        entry = journal.last(tag, attribute)
        assert (entry.value, entry.source, entry.detail) == (
            pytest.approx(value), build_journal.FIELD, f"spacecraft[0].control_params.{key}")


@pytest.mark.requires_basilisk
def test_navigation_errors_and_the_velocity_pointing_chain_are_recorded():
    """Template 41: simpleNav's error matrices are FIELD navigation_error,
    equal to navigation_error_matrices, with the seed of the scenario; the
    truth navigation has none; velocityPoint and attTrackingError are
    linked by name."""
    from spacemissionstudio.engine import fsw

    service = _built("41_")
    journal, sc_config = service.journal, service.scenario.spacecraft[0]
    name = sc_config.name
    _check_field_paths(journal)
    matrix, bounds = fsw.navigation_error_matrices(sc_config.navigation_error)
    entry = journal.last(f"{name}_simpleNav", "PMatrix")
    assert entry.source == build_journal.FIELD and np.allclose(entry.value, matrix)
    assert _paths(entry.detail)[0] == "spacecraft[0].navigation_error.position_step_m"
    assert np.allclose(journal.last(f"{name}_simpleNav", "walkBounds").value, bounds)
    seed = journal.last(f"{name}_simpleNav", "RNGSeed")
    assert (seed.value, seed.detail) == (sc_config.navigation_error.seed, "spacecraft[0].navigation_error.seed")
    assert journal.last(f"{name}_simpleNavTruth", "PMatrix").source == build_journal.BASILISK_DEFAULT
    mu = journal.last(f"{name}_velocityPoint", "mu")
    assert (mu.value, mu.unit) == (service.mu, "m^3/s^2")
    assert journal.last(f"{name}_attTrackingError", "attRefInMsg").value == f"{name}_velocityPoint.attRefOutMsg"


@pytest.mark.requires_basilisk
def test_thruster_mapping_momentum_dumping_and_torque_rod_management_are_recorded():
    """Template 11: the Schmitt trigger's settings are PARAMETER; template
    12: the momentum dump's threshold and counter are FIELD; template 13:
    the torque rods' momentum management and its TAM."""
    journal = _built("11_").journal
    _check_field_paths(journal)
    fire = journal.last("sat-1_thrFiringSchmitt", "thrMinFireTime")
    assert (fire.source, fire.detail, fire.unit) == (
        build_journal.PARAMETER, "flight_software.thruster_min_fire_time_s", "s")
    assert journal.last("sat-1_thrusters", "cmdsInMsg").value == "sat-1_thrFiringSchmitt.onTimeOutMsg"

    service = _built("12_")
    journal, block = service.journal, service.scenario.spacecraft[0].momentum_dumping
    _check_field_paths(journal)
    threshold = journal.last("sat-1_thrMomentumManagement", "hs_min")
    assert _source(threshold) == (build_journal.FIELD, "spacecraft[0].momentum_dumping.hs_max (Basilisk's name is "
                                  "hs_min)", "N*m*s") and threshold.value == block.hs_max
    scaling = journal.last("sat-1_desatThrForceMapping", "angErrThresh")
    assert (scaling.value, scaling.source) == (3.15, build_journal.ENGINE_DEFAULT)
    assert journal.last("sat-1_thrMomentumDumping", "maxCounterValue").value == block.max_counter_value

    service = _built("13_")
    journal, config = service.journal, service.scenario.spacecraft[0].magnetic_momentum_management
    _check_field_paths(journal)
    biases = journal.last("sat-1_mtbMomentumManagement", "wheelSpeedBiases")
    assert biases.value == pytest.approx(config.wheel_speed_biases_rad_s) and biases.unit == "rad/s"
    assert journal.last("sat-1_mtbMomentumManagement", "cGain").detail.endswith("magnetic_momentum_management.c_gain")
    command = journal.last("sat-1_reactionWheels", "rwMotorCmdInMsg")
    assert command.value == "sat-1_mtbMomentumManagement.rwMotorTorqueOutMsg"  # the last of two subscriptions


@pytest.mark.requires_basilisk
def test_comms_pointing_records_its_two_guidance_chains_and_the_arbitrator():
    """Template 19: the Sun-pointing axis and the boresight name the
    comms_pointing fields; the arbitrator's power and access are FIELD;
    mrpFeedback reads the arbitrator."""
    service = _built("19_")
    journal, sc_config = service.journal, service.scenario.spacecraft[0]
    name = sc_config.name
    _check_field_paths(journal)
    boresight = journal.last(f"{name}_comms_locationPointing", "pHat_B")
    assert boresight.detail == "spacecraft[0].comms_pointing.antenna_boresight_b"
    station = journal.last(f"{name}_comms_locationPointing", "locationInMsg")
    assert station.value == f"groundStation_{sc_config.comms_pointing.target_ground_station}.currentGroundStateOutMsg"
    power = journal.last(f"{name}_commsPointing", "commsPowerW")
    assert (power.value, power.unit) == (sc_config.comms_pointing.comms_power_w, "W")
    assert power.module_class == "_CommsPointingArbitrator"
    assert journal.last(f"{name}_commsPointing", "accessInMsg").value.endswith(".accessOutMsgs[0]")
    assert journal.last(f"{name}_mrpFeedback", "guidInMsg").value == f"{name}_commsPointing.attGuidOutMsg"


@pytest.mark.requires_basilisk
def test_a_build_without_the_journal_makes_no_flight_software_entries(monkeypatch):
    """Templates 12, 13, 14, 19 and 41 build without calling a helper of
    the flight software's journal when it is off."""
    from spacemissionstudio.engine import fsw, service as service_module

    def refuse(*args, **kwargs):
        raise AssertionError("a journal helper ran with the journal off")

    for name in ("_journal_nav", "_journal_tracking_error", "_journal_guidance", "_journal_css_estimation",
                 "_journal_comms_pointing", "_journal_mrp_feedback", "_journal_rw_motor_torque",
                 "_journal_force_mapping", "_journal_schmitt", "_journal_momentum_management", "_journal_dumping",
                 "_journal_desat_tam", "_journal_mtb_management"):
        monkeypatch.setattr(fsw, name, refuse)
    for name in ("_fsw_links", "_comms_sun_paths"):
        monkeypatch.setattr(service_module, name, refuse)
    for prefix in ("11_", "12_", "13_", "14_", "19_", "41_"):
        service = _built(prefix, journal=False)
        assert service.journal is build_journal.OFF and len(service.journal) == 0
