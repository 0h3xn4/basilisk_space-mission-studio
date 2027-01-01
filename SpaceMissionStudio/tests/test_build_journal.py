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
import re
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
    """The five source kinds record (the override since schema 32,
    decision OV-8); another is a fault of the code that records."""
    journal = build_journal.BuildJournal()
    for kind in (build_journal.FIELD, build_journal.PARAMETER, build_journal.ENGINE_DEFAULT,
                 build_journal.BASILISK_DEFAULT, build_journal.OVERRIDE):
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
    assert (flux.source, flux.unit) == (build_journal.BASILISK_DEFAULT, "W/m^2") and flux.value == 1361.0  # SIM-14

    weather = journal.last("spaceWeatherData", "loadSpaceWeatherFile")
    assert weather.source == build_journal.FIELD and weather.value.endswith(".csv")
    assert _paths(weather.detail)[0] == "space_weather.source"
    assert journal.last("msisAtmosphere", "epochInMsg").detail.startswith("epoch_utc")
    assert len(journal.last("msisAtmosphere", "swDataInMsgs").value) == 23
    reach = journal.last("msisAtmosphere", "envMaxReach")
    assert (reach.source, reach.unit) == (build_journal.BASILISK_DEFAULT, "m")
    assert journal.last("msisAtmosphere", "scStateInMsgs[0]").value == f"{name}.scStateOutMsg"
    polar = journal.last("msisAtmosphere", "planetPolarRadius")
    assert (polar.value, polar.unit) == (service.atmosphere_module.getPlanetPolarRadius(), "m")
    assert polar.value == pytest.approx(6356752.314, abs=1e-3)  # [m] WGS-84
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
    turning = journal.last("gravBody.earth", "planetBodyInMsg")
    assert (turning.value, turning.source) == ("SpiceInterfaceData.planetStateOutMsgs[0]",
                                               build_journal.BASILISK_DEFAULT)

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
            == f"geodeticAccess_{station.name}.accessOutMsgs[0]")
    # The mask applies to the geodetic elevation (audit 2026-12 SIM-08): Basilisk's geocentric test passes all.
    elevation = journal.last(f"geodeticAccess_{station.name}", "minimumElevation")
    assert _source(elevation) == (build_journal.FIELD, "ground_stations[0].min_elevation_deg (deg to rad)", "rad")
    assert elevation.value == pytest.approx(np.radians(station.min_elevation_deg))
    assert journal.last(f"groundStation_{station.name}", "minimumElevation").value == pytest.approx(-np.pi / 2)
    assert (journal.last(f"geodeticAccess_{station.name}", "accessInMsgs[0]").value
            == f"groundStation_{station.name}.accessOutMsgs[0]")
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
    """The templates of the flight software, the sensors, the actuators
    and the orbit controllers build (and template 47 initialises) without
    calling a helper of their journal when it is off."""
    from spacemissionstudio.engine import (
        formation_control,
        fsw,
        geo_station_keeping,
        orbit_maintenance,
        roe_formation,
        seeds,
        service as service_module,
    )

    def refuse(*args, **kwargs):
        raise AssertionError("a journal helper ran with the journal off")

    for name in ("_journal_nav", "_journal_tracking_error", "_journal_guidance", "_journal_css_estimation",
                 "_journal_comms_pointing", "_journal_mrp_feedback", "_journal_rw_motor_torque",
                 "_journal_force_mapping", "_journal_schmitt", "_journal_momentum_management", "_journal_dumping",
                 "_journal_desat_tam", "_journal_mtb_management", "_journal_wheels", "_journal_thrusters",
                 "_journal_motor_thermal", "_journal_fuel_tank", "_journal_torque_rods", "_journal_albedo",
                 "_journal_star_tracker", "_journal_imu", "_journal_css", "_journal_magnetometer",
                 "_journal_thermal"):
        monkeypatch.setattr(fsw, name, refuse)
    for name in ("_journal_station_keeping", "_journal_phasing", "_journal_constant_thrust"):
        monkeypatch.setattr(orbit_maintenance, name, refuse)
    for module in (geo_station_keeping, formation_control, roe_formation):
        monkeypatch.setattr(module, "_journal", refuse)
    monkeypatch.setattr(seeds, "journal", refuse)
    for name in ("_fsw_links", "_comms_sun_paths", "_indices"):
        monkeypatch.setattr(service_module, name, refuse)
    for prefix in ("03_", "05_", "07_", "11_", "12_", "13_", "14_", "17_", "18_", "19_", "20_", "24_", "29_", "40_",
                   "41_", "47_"):
        service = _built(prefix, journal=False)
        if prefix == "47_":
            service.initialize()
        assert service.journal is build_journal.OFF and len(service.journal) == 0


# -- sensors, actuators and orbit control of the build (slice TR-R2-08) ---------------------------------


def _last(journal, tag: str, attribute: str):
    """The last entry of ``attribute`` on ``tag``; it must exist."""
    entry = journal.last(tag, attribute)
    assert entry is not None, (tag, attribute)
    return entry


@pytest.mark.requires_basilisk
def test_wheels_record_model_inertia_speeds_torque_and_axis_with_their_sources():
    """Templates 07, 12 and 20: each wheel's inertia comes from maxMomentum
    and Omega_max, its speeds are in rad/s from the rpm fields, a value
    that the scenario does not give is the factory's (BASILISK_DEFAULT),
    and the motor thermal model names its fields."""
    import math

    service = _built("07_")
    journal, scenario = service.journal, service.scenario
    sc = scenario.spacecraft[0]
    wheels = [k for k, actuator in enumerate(sc.actuators) if actuator.kind == "reaction_wheel"]
    tag = f"{sc.name}_reactionWheels"
    effector = service._handles[sc.name].rw_state_effector
    for k, index in enumerate(wheels):
        params, at = sc.actuators[index].params, f"spacecraft[0].actuators[{index}].params"
        prefix = f"ReactionWheelData[{k}]"
        js = _last(journal, tag, f"{prefix}.Js")
        assert js.source == build_journal.FIELD and js.unit == "kg*m^2"
        assert _paths(js.detail) == [f"{at}.maxMomentum", f"{at}.Omega_max"]
        omega_max = float(params["Omega_max"]) * 2.0 * math.pi / 60.0  # [rad/s]
        assert js.value == pytest.approx(float(params["maxMomentum"]) / omega_max)
        assert js.value == pytest.approx(effector.ReactionWheelData[k].Js)
        speed = _last(journal, tag, f"{prefix}.Omega_max")
        assert (speed.source, speed.unit) == (build_journal.FIELD, "rad/s") and speed.value == pytest.approx(omega_max)
        assert _source(_last(journal, tag, f"{prefix}.u_max"))[:2] == (build_journal.FIELD, f"{at}.u_max")
        axis = _last(journal, tag, f"{prefix}.gsHat_B")
        assert axis.source == build_journal.FIELD and len(axis.value) == 3
        omega = _last(journal, tag, f"{prefix}.Omega")
        assert omega.source == build_journal.BASILISK_DEFAULT and omega.value == 0.0
        assert "rwFactory" in omega.detail and params["rw_type"] in omega.detail
        model = _last(journal, tag, f"{prefix}.RWModel")
        assert model.source == build_journal.BASILISK_DEFAULT
        friction = _last(journal, tag, f"{prefix}.fCoulomb")
        assert friction.value == 0.0 and "useRWfriction is off" in friction.detail
    _check_field_paths(journal)

    service = _built("12_")
    sc = service.scenario.spacecraft[0]
    index = next(k for k, actuator in enumerate(sc.actuators) if actuator.kind == "reaction_wheel")
    omega = _last(service.journal, f"{sc.name}_reactionWheels", "ReactionWheelData[0].Omega")
    assert omega.source == build_journal.FIELD
    assert omega.detail == f"spacecraft[0].actuators[{index}].params.Omega (rpm to rad/s)"
    assert omega.value == pytest.approx(float(sc.actuators[index].params["Omega"]) * 2.0 * math.pi / 60.0)
    _check_field_paths(service.journal)

    service = _built("20_")
    journal = service.journal
    thermal = [entry for entry in journal.entries if entry.module_class == "MotorThermal"]
    assert thermal and all(entry.source in (build_journal.FIELD, build_journal.ENGINE_DEFAULT,
                                            build_journal.BASILISK_DEFAULT) for entry in thermal)
    efficiency = next(entry for entry in thermal if entry.attribute == "efficiency")
    assert efficiency.source == build_journal.FIELD and efficiency.detail.endswith("params.motor_thermal_efficiency")
    links = [entry for entry in thermal if entry.attribute == "rwStateInMsg"]
    assert links and all(".rwOutMsgs[" in entry.value for entry in links)
    _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_thrusters_and_the_fuel_tank_are_recorded():
    """Templates 11 and 17: each thruster's position, direction, thrust,
    Isp and minimum on-time with their sources; the tank's propellant,
    capacity and position."""
    service = _built("11_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    thrusters = [k for k, actuator in enumerate(sc.actuators) if actuator.kind == "thruster"]
    tag = f"{sc.name}_thrusters"
    for k, index in enumerate(thrusters):
        at = f"spacecraft[0].actuators[{index}].params"
        prefix = f"thrusterData[{k}]"
        assert _source(_last(journal, tag, f"{prefix}.thrLoc_B")) == (build_journal.FIELD, f"{at}.r_B", "m")
        direction = _last(journal, tag, f"{prefix}.thrDir_B")
        assert direction.source == build_journal.FIELD and _paths(direction.detail) == [f"{at}.tHat_B"]
        assert sum(v * v for v in direction.value) == pytest.approx(1.0)
        thrust = _last(journal, tag, f"{prefix}.MaxThrust")
        assert _source(thrust) == (build_journal.FIELD, f"{at}.MaxThrust", "N")
        assert thrust.value == pytest.approx(float(sc.actuators[index].params["MaxThrust"]))
        isp = _last(journal, tag, f"{prefix}.steadyIsp")
        assert (isp.source, isp.unit, isp.value) == (build_journal.BASILISK_DEFAULT, "s", 100.0)
        pulse = _last(journal, tag, f"{prefix}.MinOnTime")
        assert pulse.value == 0.0 and "useMinPulseTime is off" in pulse.detail
    _check_field_paths(journal)

    service = _built("17_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    tank = f"{sc.name}_fuelTank"
    block = "spacecraft[0].fuel_tank"
    mass = _last(journal, tank, "tankModel.propMassInit")
    assert _source(mass) == (build_journal.FIELD, f"{block}.propellant_mass_kg", "kg")
    assert mass.value == pytest.approx(sc.fuel_tank.propellant_mass_kg)
    assert _source(_last(journal, tank, "tankModel.maxFuelMass"))[:2] == (build_journal.FIELD,
                                                                            f"{block}.max_propellant_mass_kg")
    assert _last(journal, tank, "setR_TB_B").value == pytest.approx(list(sc.fuel_tank.tank_position_b_m))
    assert _last(journal, tank, "addThrusterSet").value.endswith("_thrusters")
    _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_template_13_records_each_torque_rod_axis_and_maximum_dipole():
    """Template 13: the torque rods' axes and maximum dipoles name each
    rod's fields, in the stand-alone MTBArrayConfigMsg."""
    service = _built("13_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    rods = [k for k, actuator in enumerate(sc.actuators) if actuator.kind == "magnetic_torque_rod"]
    tag = f"{sc.name}_mtbEffector"
    dipoles = _last(journal, tag, "mtbParamsInMsg.maxMtbDipoles")
    assert dipoles.source == build_journal.FIELD and dipoles.unit == "A*m^2"
    assert _paths(dipoles.detail) == [f"spacecraft[0].actuators[{k}].params.max_dipole_a_m2" for k in rods]
    assert dipoles.value == pytest.approx([float(sc.actuators[k].params["max_dipole_a_m2"]) for k in rods])
    axes = _last(journal, tag, "mtbParamsInMsg.GtMatrix_B")
    assert len(axes.value) == 3 * len(rods)
    assert axes.value[:len(rods)] == pytest.approx([float(sc.actuators[k].params["gtHat_B"][0]) for k in rods])
    assert _last(journal, tag, "mtbCmdInMsg").value == f"{sc.name}_mtbMomentumManagement.mtbCmdOutMsg"
    _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_sensor_noise_bias_saturation_and_faults_are_recorded():
    """Templates 07 and 47: the star tracker, IMU, sun sensors,
    magnetometer and thermal sensor record their noise, bias, limits and
    faults with their sources; a faulted sun sensor and magnetometer name
    their fault fields."""
    service = _built("07_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    kinds = {sensor.kind: (k, sensor) for k, sensor in enumerate(sc.sensors)}
    k, sensor = kinds["star_tracker"]
    noise = _last(journal, f"{sc.name}_{sensor.name}", "PMatrix")
    assert noise.unit == "rad" and len(noise.value) == 3
    if "noise_arcsec" in sensor.params:
        assert _paths(noise.detail) == [f"spacecraft[0].sensors[{k}].params.noise_arcsec"]
    k, sensor = kinds["imu"]
    gyro = _last(journal, f"{sc.name}_{sensor.name}", "PMatrixGyro")
    assert gyro.unit == "rad/s"
    limit = _last(journal, f"{sc.name}_{sensor.name}", "senRotMax")
    if "gyro_saturation_rad_s" not in sensor.params:
        assert (limit.source, limit.value) == (build_journal.BASILISK_DEFAULT, 1e6)
    _check_field_paths(journal)

    service = _built("47_")
    journal, scenario = service.journal, service.scenario
    sc_index = next(k for k, sc in enumerate(scenario.spacecraft) if sc.name == "faulty-sat")
    sc = scenario.spacecraft[sc_index]
    for k, sensor in enumerate(sc.sensors):
        tag, at = f"{sc.name}_{sensor.name}", f"spacecraft[{sc_index}].sensors[{k}]"
        if sensor.kind == "coarse_sun_sensor":
            fault = _last(journal, tag, "faultState")
            if sensor.params.get("fault_mode", "none") != "none":
                assert _source(fault)[:2] == (build_journal.FIELD, f"{at}.params.fault_mode")
            else:
                assert fault.source == build_journal.ENGINE_DEFAULT
            assert _last(journal, tag, "nHat_B").source == build_journal.FIELD
        elif sensor.kind == "magnetometer":
            fault = _last(journal, tag, "setFaultState")
            assert fault.value == [int(sensor.params.get("fault_axis", 0)), sensor.params["fault_mode"]]
            assert _last(journal, tag, "senNoiseStd").unit == "T"
            assert any(entry.module == "magneticFieldWMM" and entry.value == f"{sc.name}.scStateOutMsg"
                       and entry.detail.startswith(at) for entry in journal.entries)
        elif sensor.kind == "thermal":
            absorptivity = _last(journal, tag, "sensorAbsorptivity")
            assert _paths(absorptivity.detail) == [f"{at}.params.absorptivity"]
            assert "CODATA sigma" in absorptivity.detail
            assert _last(journal, tag, "sensorArea").unit == "m^2"
    _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_each_random_model_records_its_seed_and_where_it_comes_from():
    """Templates 14 and 47, initialised: each sensor's and navigation's
    RNGSeed is derived from sim_settings.seed and its name (FIELD); a copy
    of a sun sensor in the flight software has the sensor's seed
    (engine.seeds.link_seeds); a navigation error's own seed is its
    field."""
    from spacemissionstudio.engine import seeds

    for prefix, classes in (("14_", {"CoarseSunSensor", "SimpleNav"}),
                            ("47_", {"CoarseSunSensor", "Magnetometer", "TempMeasurement", "SimpleNav"}),
                            ("41_", {"StarTracker", "ImuSensor", "CoarseSunSensor", "Magnetometer", "SimpleNav"})):
        service = _built(prefix)
        service.initialize()
        journal, base = service.journal, service.scenario.sim_settings.seed
        entries = [entry for entry in journal.entries if entry.attribute == "RNGSeed"]
        assert {entry.module_class for entry in entries} == classes
        derived = [entry for entry in entries if entry.detail.startswith("sim_settings.seed")]
        assert derived
        for entry in derived:
            assert entry.source == build_journal.FIELD
            name = entry.detail.split("name '")[1].split("'")[0]
            assert entry.value == seeds.derived_seed(base, name)
        seeds_by_tag = {entry.module: entry.value for entry in derived}
        linked = [entry for entry in entries if "link_seeds" in entry.detail]
        assert bool(linked) == (prefix == "14_")
        for entry in linked:
            assert entry.source == build_journal.ENGINE_DEFAULT
            assert entry.value == seeds_by_tag[entry.detail.split("the seed of ")[1].split(",")[0]]
        if prefix == "41_":
            own = _last(journal, f"{service.scenario.spacecraft[0].name}_simpleNav", "RNGSeed")
            assert _source(own)[:2] == (build_journal.FIELD, "spacecraft[0].navigation_error.seed")
        _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_station_keeping_geo_station_keeping_and_constant_thrust_are_recorded():
    """Templates 18, 03 and 40: the targets, deadbands, thrust, Isp, mass
    and propellant of the Python controllers with their sources; the rules
    of the registry are PARAMETER."""
    service = _built("18_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    tag, block = f"{sc.name}StationKeeping", "spacecraft[0].station_keeping"
    target = _last(journal, tag, "nominalAlt")
    assert _source(target) == (build_journal.FIELD, f"{block}.target_altitude_km (km to m)", "m")
    assert target.value == pytest.approx(sc.station_keeping.target_altitude_km * 1000.0)
    assert _last(journal, tag, "deadband").value == pytest.approx(sc.station_keeping.deadband_km * 1000.0)
    assert _source(_last(journal, tag, "thrustN"))[:2] == (build_journal.FIELD, f"{block}.thrust_n")
    assert _last(journal, tag, "thruster.gateFactor").source == build_journal.PARAMETER
    assert _last(journal, tag, "thruster.skipFraction").detail == "orbit_control.min_impulse_skip_fraction"
    assert _last(journal, tag, "g0").source == build_journal.ENGINE_DEFAULT
    _check_field_paths(journal)

    service = _built("03_")
    journal, sc = service.journal, service.scenario.spacecraft[0]
    tag, block = f"{sc.name}GeoStationKeeping", "spacecraft[0].geo_station_keeping"
    longitude = _last(journal, tag, "targetLon")
    assert _source(longitude)[:2] == (build_journal.FIELD, f"{block}.target_longitude_deg (deg to rad)")
    assert _last(journal, tag, "deadband").unit == "rad"
    rules = [entry for entry in journal.for_module(tag) if entry.source == build_journal.PARAMETER]
    assert {entry.detail.split(" (")[0] for entry in rules} == {
        "geo_station_keeping.max_half_arc_deg", "geo_station_keeping.inclination_reset_fraction",
        "geo_station_keeping.fit_interval_s", "geo_station_keeping.drift_stop_fraction",
        "geo_station_keeping.ns_completion_fraction"}
    assert _last(journal, tag, "planetStateInMsg").value.startswith("SpiceInterfaceData.planetStateOutMsgs[")
    _check_field_paths(journal)

    service = _built("40_")
    journal = service.journal
    sc_index, sc = next((k, sc) for k, sc in enumerate(service.scenario.spacecraft) if sc.constant_thrust)
    tag = f"{sc.name}ConstantThrust"
    assert _source(_last(journal, tag, "frame"))[:2] == (build_journal.FIELD,
                                                       f"spacecraft[{sc_index}].constant_thrust.frame")
    assert _last(journal, tag, "propellant").value == pytest.approx(sc.constant_thrust.propellant_kg)
    _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_phasing_and_the_formation_laws_record_their_gains_targets_and_shared_thruster():
    """Templates 05 and 24, and 24 with the Hill-frame law: the drift-orbit
    controller, meanOEFeedback's K (the gain times the mass) and the Hill
    law's K and P with their sources; the follower's station keeping
    follows."""
    service = _built("05_")
    journal, scenario = service.journal, service.scenario
    follower = next(k for k, sc in enumerate(scenario.spacecraft) if sc.phasing_keeping)
    name, block = scenario.spacecraft[follower].name, f"spacecraft[{follower}].phasing_keeping"
    tag = f"{name}PhasingKeeping"
    assert _last(journal, tag, "correctionWindowS").unit == "s"
    assert _last(journal, tag, "relativeSmaTrimM").source == build_journal.PARAMETER
    assert _paths(_last(journal, tag, "thrustN").detail) == [f"spacecraft[{follower}].station_keeping.thrust_n"]
    assert _last(journal, f"{name}StationKeeping", "formationFollower").value is True
    _check_field_paths(journal)

    import copy

    scenario = _template("24_")
    for law in ("mean_oe", "hill_pd"):
        variant = copy.deepcopy(scenario)
        follower = next(k for k, sc in enumerate(variant.spacecraft) if sc.phasing_keeping)
        sc = variant.spacecraft[follower]
        sc.phasing_keeping.control_law = law
        journal = _built_from(variant).journal
        block = f"spacecraft[{follower}].phasing_keeping"
        mass = sc.dry_mass_kg + sc.station_keeping.propellant_kg
        if law == "mean_oe":
            gain = _last(journal, f"{sc.name}MeanOEFeedback", "K")
            assert gain.unit == "N*m/s" and _paths(gain.detail)[0] == f"{block}.mean_oe_gain"
            assert gain.value[0] == pytest.approx(sc.phasing_keeping.mean_oe_gain * mass)
            assert gain.value[1] == 0.0
            assert _last(journal, f"{sc.name}MeanOEFeedback", "J2").source == build_journal.ENGINE_DEFAULT
        else:
            tag = f"{sc.name}HillFrameRelativeControl"
            gain = _last(journal, tag, "setK")
            assert _source(gain)[1:] == (f"{block}.hill_position_gain (3 x 3 by rows, on the diagonal)", "1/s^2")
            assert gain.value[0] == pytest.approx(sc.phasing_keeping.hill_position_gain)
            assert _last(journal, tag, "setP").value[4] == pytest.approx(sc.phasing_keeping.hill_velocity_gain)
            assert _last(journal, tag, "deputyVehicleConfigInMsg.massSC").value == pytest.approx(mass)
        assert _last(journal, f"{sc.name}FormationNavChief", "PMatrix").source == build_journal.BASILISK_DEFAULT
        assert _last(journal, f"{sc.name}FormationControl", "controlLaw").value == law
        _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_the_roe_formation_records_its_targets_rules_and_law():
    """Template 29, impulsive and continuous: the ROE targets, the settings
    of the law, the 16 rules of the guidance (PARAMETER) and, for the
    continuous law, meanOEFeedback's K."""
    import copy

    scenario = _template("29_")
    for law in ("impulsive", "continuous"):
        variant = copy.deepcopy(scenario)
        follower = next(k for k, sc in enumerate(variant.spacecraft) if sc.roe_formation)
        sc = variant.spacecraft[follower]
        sc.roe_formation.control_law = law
        journal = _built_from(variant).journal
        tag, block = f"{sc.name}RoeFormation", f"spacecraft[{follower}].roe_formation"
        targets = _last(journal, tag, "schedule.targets_m")
        assert targets.value == [pytest.approx(list(target.roe_m)) for target in sc.roe_formation.targets]
        assert _paths(targets.detail) == [f"{block}.targets"]
        rules = [entry for entry in journal.for_module(tag) if entry.source == build_journal.PARAMETER]
        assert len(rules) == 16 and all(entry.detail.startswith("roe_formation.") for entry in rules)
        settings = {entry.attribute for entry in journal.for_module(tag) if entry.attribute.startswith("config.")}
        if law == "impulsive":
            assert "config.tolerance_m" in settings and journal.last(f"{sc.name}RoeMeanOEFeedback", "K") is None
        else:
            assert settings == {"config.continuous_gain", "config.target_refresh_s"}
            gain = _last(journal, f"{sc.name}RoeMeanOEFeedback", "K")
            mass = sc.dry_mass_kg + sc.station_keeping.propellant_kg
            assert gain.value[0] == pytest.approx(sc.roe_formation.continuous_gain * mass)
        _check_field_paths(journal)


@pytest.mark.requires_basilisk
def test_albedo_records_one_instrument_per_sun_sensor():
    """Template 14 with gravity.albedo: the albedo module records one
    instrument per sun sensor and its map; each sun sensor's albedo input
    names gravity.albedo."""
    scenario = _template("14_")
    scenario.gravity.albedo = True
    journal = _built_from(scenario).journal
    sc = scenario.spacecraft[0]
    sensors = [k for k, sensor in enumerate(sc.sensors) if sensor.kind == "coarse_sun_sensor"]
    tag = f"{sc.name}_albedo"
    instruments = [entry for entry in journal.for_module(tag) if entry.attribute == "addInstrumentConfig"]
    assert [_paths(entry.detail)[0] for entry in instruments] == [
        f"spacecraft[0].sensors[{k}].params.nHat_B" for k in sensors]
    assert _paths(_last(journal, tag, "addPlanetandAlbedoDataModel").detail) == ["gravity.albedo",
                                                                                "gravity.central_body"]
    for n, k in enumerate(sensors):
        link = _last(journal, f"{sc.name}_{sc.sensors[k].name}", "albedoInMsg")
        assert (link.value, link.detail) == (f"{tag}.albOutMsgs[{n}]", "gravity.albedo (the light the planet reflects)")
    _check_field_paths(journal)


# -- the journal's coverage (slice TR-R2-09, decision TR-96) --------------------------------------------
#
# An attribute is a public data value of a module of the pipeline snapshot
# (the modules of the message graph, recorders left out), read as
# pipeline.read_attributes reads it: nested objects to two levels, a list
# of objects as one attribute per item field. Its path is the path of the
# journal (``hub.mHub``, ``ReactionWheelData[0].Js``, a gravity body's
# attributes under the tag ``gravBody.<name>``).
#
# The build set an attribute when its value after
# ``build(initialize=False)`` is the same in two builds and differs from
# the value of a fresh instance of the class (a list item: of the item's
# class). ``RNGSeed`` is read after ``initialize()``, which sets it
# (TR-95), and counts for a model of seeds.NOISY_CLASSES only. Not
# counted, because the build does not set them:
#
# - values that ``InitializeSimulation`` computes (Reset, linkInStates):
#   they are not there yet after ``build(initialize=False)``;
# - values without a Basilisk default: they differ between three fresh
#   instances or between the two builds (memory the constructor leaves as
#   it is), lie behind a pointer (a state link, ``StateData``, or a pointer
#   that a fresh instance cannot read), or are values of the run that
#   _RUN_VALUES lists;
# - a copy of a message payload that the module reads or writes;
# - in a Python module: a link to another module and the scenario object.
#
# SpaceMissionStudio's own Python modules have no Basilisk default: their
# own attributes count when they are not empty (None, False, 0, NaN, "",
# or a list or dictionary of these); the attributes of SysModel compare
# with a fresh SysModel.
#
# An attribute is journaled when its module's tag has an entry for its
# path, for an object or list above it, or for an item below it, whatever
# its source kind. The share is journaled / set; the target is 100 % for
# each template that builds. _REPORT_ONLY lists the templates whose gaps
# the test reports but does not assert, each with its reason.
#
# Basilisk reads garbage through a pointer that is not set yet, and some
# reads stop the process. So the builds and the reads run in a child
# process: it writes the path that it reads to a file first, and after a
# crash the parent starts it again without that path.

_UNSET = "<no default>"  # a value behind a pointer, or a read that stopped the child
_REPORT_ONLY = {  # template prefix: why its gaps are reported, not asserted
    "31_": "landmark navigation is not in the journal (TR-94); its Eros files are not in every test environment",
}
_LINK = "<link>"  # a state link, a link to another module, the scenario object
_SYS_MODEL = ("Basilisk.architecture.sysModel", "SysModel")
# Values of the run that the class's constructor does not set: before the
# run they hold what memory held, which can be the same in two builds.
_RUN_VALUES = {
    "Spacecraft": ("backSubContributions", "hub.hubBackSubMatrices", "nonConservativeAccelpntB_B", "omegaDot_BN_B",
                   "orbPotentialEnergyContr", "rotAngMomPntCContr_B", "rotEnergyContr", "sumForceExternal_B",
                   "sumForceExternal_N", "sumTorquePntB_B", "totOrbAngMomPntN_N", "totOrbEnergy",
                   "totRotAngMomPntC_N", "totRotEnergy"),  # sums, energies and terms of each integration step
    "CoarseSunSensor": ("sHat_B", "trueValue"),  # the Sun's direction and the signal of a step
    "ImuSensor": ("navErrorsAccel", "navErrorsGyro"),  # the errors of a step
    "Magnetometer": ("tamSensed_S", "tamTrue_S", "tam_S"),  # the field of a step
    "ReactionWheelStateEffector": ("numRW", "numRWJitter"),  # counted at Reset from the wheels added
    "SpaceToGroundTransmitter": ("hasAccess",),  # the access of a step
    "StarTracker": ("mrpErrors", "navErrors"),  # the errors of a step
}


_BASILISK_SRC = Path(__file__).resolve().parents[2] / "src"


def _eigen_pointer_members() -> dict[str, frozenset]:
    """C++ class name -> its members that point to Eigen matrices (or
    are lists of such pointers), from Basilisk's headers. They point into
    the spacecraft's states once ``linkInStates`` has run; in a fresh
    object they hold whatever memory had, and a read follows that: it
    crashed, ran on for minutes (``GravityGradientEffector.m_SC``) or gave
    three equal garbage matrices that passed for a default
    (``ThrusterDynamicEffector.inertialAttitudeProperty``, SIL stress
    2026-12-14). Empty without the Basilisk sources (an installed copy)."""
    found: dict[str, set] = {}
    if not _BASILISK_SRC.is_dir():
        return {}
    member = re.compile(r"^\s*(?:std::vector<\s*)?Eigen::\w+\s*\*\s*>?\s*(\w+)\s*;", re.M)
    declared = re.compile(r"^\s*class\s+([\w\s]+?)\s*(?::[^{;]*)?\{", re.M)  # "class X final : public Y {"
    for header in _BASILISK_SRC.rglob("*.h"):
        text = header.read_text(encoding="utf-8", errors="replace")
        classes = list(declared.finditer(text))
        for k, cls in enumerate(classes):
            body = text[cls.end():classes[k + 1].start() if k + 1 < len(classes) else len(text)]
            names = member.findall(body)
            if names:
                name = [word for word in cls.group(1).split() if word != "final"][-1]
                found.setdefault(name, set()).update(names)
    return {name: frozenset(members) for name, members in found.items()}


def _value_leaves(obj, guard, depth: int = 2, pointers: dict | None = None) -> tuple[dict, dict]:
    """``({path: plain value}, {path: [class module, class name, item]})``
    of ``obj``'s data attributes and of the objects that hold them (``item``
    is True for an item of a list; see the section comment).
    ``guard(path)`` is called before each read; True skips the path (its
    value is ``_UNSET``). ``pointers`` (:func:`_eigen_pointer_members`)
    names members that are not read either."""
    from spacemissionstudio.engine import pipeline

    leaves: dict = {}
    objects: dict = {}

    def walk(owner, prefix: str, depth: int) -> None:
        names = dir(owner)
        in_python = not type(owner).__module__.startswith("Basilisk")
        for name in names:
            if name.startswith("_") or name in ("this", "thisown"):
                continue
            path = f"{prefix}.{name}" if prefix else name
            if name in (pointers or {}).get(type(owner).__name__, ()) or guard(path):
                leaves[path] = _UNSET
                continue
            try:
                value = getattr(owner, name)
            except Exception:  # noqa: BLE001 - an attribute that cannot be read is no setting
                continue
            if pipeline._is_left_out(value):
                continue
            kind = type(value).__name__
            if kind in ("StateData", "Scenario") or (in_python and hasattr(value, "ModelTag")):
                leaves[path] = _LINK
            elif pipeline._is_object(value) and not pipeline._is_sequence(value):
                if depth > 0:
                    objects[path] = [type(value).__module__, kind, False]
                    walk(value, path, depth - 1)
            elif pipeline._is_sequence(value) and any(pipeline._is_object(item) for item in list(value)[:256]):
                for k, item in enumerate(list(value)[:256]):
                    if depth > 0 and pipeline._is_object(item):
                        objects[f"{path}[{k}]"] = [type(item).__module__, type(item).__name__, True]
                        walk(item, f"{path}[{k}]", depth - 1)
            elif isinstance(value, dict):
                leaves[path] = {str(key): pipeline._convert(item, 0, 256)[0] for key, item in value.items()}
            else:
                try:
                    leaves[path] = pipeline._convert(value, 0, 256)[0]
                except Exception:  # noqa: BLE001 - as above
                    continue

    python_module = not type(obj).__module__.startswith("Basilisk")
    walk(obj, "", depth)
    if python_module:  # its own attributes, not the class's constants
        own = set(vars(obj))
        sys_model = {name for name in dir(obj) if hasattr(_sys_model_class(), name)}
        leaves = {path: value for path, value in leaves.items()
                  if path.split(".")[0].split("[")[0] in own | sys_model}
        objects = {path: kind for path, kind in objects.items() if path.split(".")[0].split("[")[0] in own}
    return leaves, objects


def _sys_model_class():
    from Basilisk.architecture import sysModel

    return sysModel.SysModel


def _coverage_child() -> None:
    """The child process: read the spec (JSON) from stdin and print one
    JSON line per class (mode ``fresh``) or per template (mode
    ``templates``)."""
    import importlib
    import os
    import sys
    import tempfile

    spec = json.loads(sys.stdin.read())
    if spec.get("hang_s"):  # only the test of the time limit: a child that hangs
        import time

        time.sleep(spec["hang_s"])
    if spec.get("crash_once_before_read"):  # only the test of a crash in the imports: once, then the run goes on
        marker = spec["crash_once_before_read"]
        if not os.path.exists(marker):
            open(marker, "w").close()
            os.abort()  # a crash, as _crashed() reads it: SIGABRT on POSIX, exit code 3 on Windows
    skip = {tuple(entry) for entry in spec["skip"]}
    where = os.open(spec["where"], os.O_WRONLY | getattr(os, "O_BINARY", 0))  # Windows: no "\r\n"
    # The JSON lines get their own copy of the output; the output itself
    # goes to stderr. Basilisk's C code writes to it too ("swig/python
    # detected a memory leak ..."), through a buffer that can flush in the
    # middle of its text, so a part of its text could come before a line.
    out = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)

    def guard_for(key: str):
        def guard(path: str) -> bool:
            os.lseek(where, 0, os.SEEK_SET)  # not os.pwrite: Windows does not have it
            os.write(where, f"{key}\n{path}\n".ljust(2048).encode())
            if (key, path) in skip:
                return True
            if spec.get("hang_at") == path:  # only the test of a read that runs on
                import time

                time.sleep(spec["hang_at_s"])
            return False
        return guard

    if spec["mode"] == "fresh":
        # The modules that the build imports, then the classes' own: SWIG gives a type its proxy class only
        # when the module that declares it is imported, so the reads match those of the build.
        importlib.import_module("spacemissionstudio.engine.service")
        pointers = _eigen_pointer_members()
        for module, _ in spec["classes"]:
            importlib.import_module(module)
        for module, name in spec["classes"]:
            cls = getattr(importlib.import_module(module), name)
            try:
                made = [cls() for _ in range(3)]
            except TypeError:  # a class that needs arguments has no default
                print(_LINE_MARK + json.dumps([module, name, None]), file=out, flush=True)
                continue
            reads = [_value_leaves(obj, guard_for(f"{module}.{name}"), pointers=pointers)[0] for obj in made]
            print(_LINE_MARK + json.dumps([module, name, reads]), file=out, flush=True)
        return

    from spacemissionstudio.engine import (earth_orientation, gaseous_attenuation, seeds, small_bodies,
                                           spaceweather)
    from spacemissionstudio.engine.service import SimulationService

    home = Path(tempfile.mkdtemp())  # no file of the user's caches, as the tests' autouse fixture
    spaceweather.DEFAULT_CACHE_DIR = home / "spaceweather"
    earth_orientation.DEFAULT_DIR, earth_orientation.SYSTEM_DIR = home / "eop", home / "eop-system"
    gaseous_attenuation.DEFAULT_DIR, gaseous_attenuation.SYSTEM_DIR = home / "p676", home / "p676-system"
    small_bodies.DEFAULT_DIR = Path(spec["small_bodies_dir"]) if spec["small_bodies_dir"] else home / "sb"
    small_bodies.SYSTEM_DIR = home / "sb-system"
    for template in spec["templates"]:
        reads = []
        for _ in range(2):  # a second build: memory that the build leaves as it is differs
            service = SimulationService(load_scenario(Path(template)), journal=True)
            service.build(initialize=False)
            graph = service.scSim.GetMessageConnectionGraph(includeRecorders=False)
            tags = {record["tag"] for record in graph.get("modules", ())}
            models = [model for task in service.scSim.TaskList for model in task.TaskModels
                      if getattr(model, "ModelTag", "") in tags]
            guards = [guard_for(f"{type(model).__module__}.{type(model).__name__}") for model in models]
            reads.append([_value_leaves(model, guard) for model, guard in zip(models, guards)])
        service.initialize()  # sets the seeds (TR-95)
        modules = [{"tag": model.ModelTag, "class": [type(model).__module__, type(model).__name__],
                    "noisy": type(model).__name__ in seeds.NOISY_CLASSES,
                    # None for a model without a seed (engine.mid_step, decision MSE-3)
                    "rng_seed": None if getattr(model, "RNGSeed", None) is None else int(model.RNGSeed),
                    "values": reads[1][n][0], "other_build": reads[0][n][0], "objects": reads[1][n][1]}
                   for n, model in enumerate(models)]
        journal = [[entry.module, entry.attribute, entry.source, entry.as_dict()["value"], entry.detail]
                   for entry in service.journal.entries]
        print(_LINE_MARK + json.dumps({"template": template, "modules": modules, "journal": journal}), file=out,
              flush=True)


_LINE_MARK = "coverage-json: "
"""The start of each line of the coverage child that holds its JSON."""


def _crashed(returncode: int, platform: str) -> bool:
    """True when the coverage child's exit code means a crash, not a
    Python error (1): a signal on POSIX (a negative code); on Windows an
    NTSTATUS error code (0xC0000000 and up, for example 0xC0000005, an
    access violation) or 3, the code of ``abort()`` (a failed C assert)."""
    if platform == "win32":
        return returncode == 3 or returncode >= 0xC0000000
    return returncode < 0


_CHILD_STALL_S = 120.0
"""How long a coverage child may go without reading another value (or
printing another line), in seconds. A whole child takes about 10 s on a
developer machine. A read of a freshly made Basilisk object can take
garbage for a size (it was never set) and then crash, or run on: on a
loaded Windows runner one ``getattr`` of ``GravityGradientEffector.m_SC``
ran for more than 4 minutes (2026-12-14). Such a read is treated as a
crash: the child is stopped and starts again without that path. Before the
first read there is nothing to leave out, so the test fails."""

_CHILD_TIMEOUT_S = 1800.0
"""How long one call of :func:`_in_child` may take in all, in seconds: a
child that hung on a Windows runner once held its shard for 75 minutes
(2026-12-13)."""


def _text(output) -> str:
    """The text of a child's captured output: ``subprocess.TimeoutExpired``
    gives bytes (or None) even when the call asked for text."""
    if output is None:
        return ""
    return output.decode("utf-8", "replace") if isinstance(output, bytes) else output


class _Stalled(Exception):
    """The child made no progress for the stall limit, or the whole call
    ran out of time; carries the reason and the child's stderr."""

    def __init__(self, reason: str, stderr: str):
        super().__init__(reason)
        self.reason, self.stderr = reason, stderr


def _run_child(code: str, payload: str, where: Path, tmp_path, stall_s: float, startup_s: float,
               deadline: float, timeout_s: float) -> tuple[int, str, str]:
    """``(exit code, stdout, stderr)`` of one coverage child. The child is
    stopped, and :class:`_Stalled` raised, once neither ``where`` nor its
    output has changed for ``stall_s`` (``startup_s`` until the first
    change: imports and a first build come before it) or ``deadline``
    (``time.monotonic``) has passed (``timeout_s`` after the call began)."""
    import os
    import subprocess
    import sys
    import time

    with open(tmp_path / "child-out.txt", "w+b") as out, open(tmp_path / "child-err.txt", "w+b") as err:
        process = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=out, stderr=err,
                                   cwd=_TOOL)
        try:
            process.stdin.write(payload.encode())
            process.stdin.close()
            first = (where.read_bytes(), 0)
            seen, since = first, time.monotonic()
            while True:
                try:
                    process.wait(timeout=0.5)  # [s]
                    break
                except subprocess.TimeoutExpired:
                    pass
                now = time.monotonic()
                progress = (where.read_bytes(), os.fstat(out.fileno()).st_size)
                if progress != seen:
                    seen, since = progress, now
                limit = startup_s if seen == first else stall_s
                if now - since > limit or now > deadline:
                    process.kill()
                    process.wait()
                    err.seek(0)
                    reason = (f"made no progress for {limit:g} s" if now - since > limit
                              else f"ran longer than {timeout_s:g} s in all")
                    raise _Stalled(reason, _text(err.read()))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        out.seek(0)
        err.seek(0)
        return process.returncode, _text(out.read()), _text(err.read())


def _in_child(mode: str, spec: dict, tmp_path, skip: list, stall_s: float = _CHILD_STALL_S,
              timeout_s: float = _CHILD_TIMEOUT_S, startup_s: float | None = None) -> list:
    """The JSON lines of a child (see :func:`_coverage_child`); after a
    crash, the child starts again without the path it read last, which
    then reads as ``_UNSET`` (``skip`` keeps these ``[class, path]``
    pairs). The spec lists ``classes`` or ``templates``; each line names
    the one it is for (its first two items or its ``template``). A read
    that makes no progress for ``stall_s`` counts as a crash at that path
    (:data:`_CHILD_STALL_S`; ``startup_s``, by default the same, before the
    child's first read). A child that stalls before its first read, or
    a call longer than ``timeout_s``, fails the test with the place where
    the child was and its stacks (faulthandler writes them to the child's
    stderr every ``stall_s / 2``)."""
    import sys
    import time
    import warnings

    deadline = time.monotonic() + timeout_s
    where = tmp_path / f"{mode}-where.txt"
    key_of = (lambda line: tuple(line[:2])) if mode == "fresh" else (lambda line: line["template"])
    todo = list(spec[mode if mode == "templates" else "classes"])
    done: list = []
    code = (f"import faulthandler; faulthandler.dump_traceback_later({stall_s / 2.0!r}, repeat=True); "
            f"import sys; sys.path.insert(0, {str(Path(__file__).parent)!r}); "
            "import test_build_journal; test_build_journal._coverage_child()")
    restarted_before_read = False
    for _ in range(200):
        where.write_bytes(b" " * 2048)
        payload = json.dumps({**spec, "mode": mode, "skip": skip, "where": str(where),
                              mode if mode == "templates" else "classes": todo})
        try:
            returncode, stdout, stderr = _run_child(code, payload, where, tmp_path, stall_s,
                                                     stall_s if startup_s is None else startup_s,
                                                     deadline, timeout_s)
            stalled = None
        except _Stalled as stop:
            stdout = (tmp_path / "child-out.txt").read_bytes().decode("utf-8", "replace")
            returncode, stderr, stalled = None, stop.stderr, stop.reason
        # Only the marked lines: Basilisk's SWIG wrappers can write their own
        # lines ("swig/python detected a memory leak ...") to the same stream.
        lines = [json.loads(line[len(_LINE_MARK):]) for line in stdout.splitlines()
                 if line.startswith(_LINE_MARK)]
        done += lines
        finished = {key_of(line) for line in lines}
        todo = [item for item in todo if (tuple(item) if mode == "fresh" else item) not in finished]
        if returncode == 0:
            assert not todo, stderr[-3000:]
            return done
        location = where.read_bytes().decode().split("\n")
        if stalled is not None:
            read = " ".join(location[:2]).strip()
            if len(location) <= 2 or not read or stalled.startswith("ran longer"):
                raise AssertionError(f"the coverage child ({mode}) {stalled} and was stopped; "
                                     f"it last read {read or 'nothing'}:\n{stderr[-6000:]}")
            warnings.warn(f"the coverage child ({mode}) {stalled} reading {read}; that path is left out",
                          stacklevel=2)
        elif len(location) <= 2:
            # A crash before the first read blames no path. A child stopped
            # in its imports on a loaded Windows runner (2026-12-16, while it
            # compiled a module): it starts again once; a second one fails.
            assert _crashed(returncode, sys.platform) and not restarted_before_read, (
                f"the child stopped ({returncode}) before it read a value:\n{stderr[-3000:]}")
            restarted_before_read = True
            continue
        key, path = location[:2]
        assert (stalled is not None or _crashed(returncode, sys.platform)) and [key, path] not in skip, (
            f"the coverage child stopped ({returncode}) at {key} {path}:\n{stderr[-3000:]}")
        skip.append([key, path])
    raise AssertionError("the coverage child stopped 200 times")


def _same(a, b) -> bool:
    """Equal plain values; NaN equals NaN."""
    if isinstance(a, float) and isinstance(b, float):
        return a == b or (a != a and b != b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _empty(value) -> bool:
    """True for None, False, 0, NaN, "" and a list or dictionary of
    these."""
    if isinstance(value, (list, dict)):
        return all(_empty(item) for item in (value.values() if isinstance(value, dict) else value))
    return value is None or value in (False, 0, "") or (isinstance(value, float) and value != value)


def _above(path: str) -> list[str]:
    """The paths above ``path``: ``a.b[2].c`` gives ``a``, ``a.b``, ``a.b[2]``."""
    return [path[:k] for k, char in enumerate(path) if char in ".[" and k]


def _covering(path: str, entries: list) -> str | None:
    """The source of the entry that names ``path``, an object or list above
    it, or an item below it (the last such entry); None when none does."""
    exact = [source for attribute, source in entries if attribute == path]
    if exact:
        return exact[-1]
    above = set(_above(path))
    near = [source for attribute, source in entries
            if attribute in above or attribute.startswith((path + ".", path + "["))]
    return near[-1] if near else None


def _set_attributes(module: dict, fresh: dict) -> list[str]:
    """The paths of ``module`` (a child's module record) that the build
    set (see the section comment)."""
    values, objects = module["values"], module["objects"]
    module_class = tuple(module["class"])
    python_module = not module_class[0].startswith("Basilisk")
    sys_reads = fresh[_SYS_MODEL]
    found = []
    if module["noisy"] and module["rng_seed"] != fresh[_SYS_MODEL][0]["RNGSeed"]:
        found.append("RNGSeed")  # set in initialize() (TR-95); another model draws no random numbers
    for path, value in values.items():
        if value in (_UNSET, _LINK) or path in ("ModelTag", "RNGSeed"):
            continue
        if not _same(module["other_build"].get(path, _UNSET), value):
            continue  # differs from build to build: memory that the build leaves as it is
        holders = [objects[above] for above in _above(path) if above in objects]
        if any(holder[1].endswith("MsgPayload") for holder in holders):
            continue  # a copy of a message that the module reads or writes
        roots = [above for above in _above(path) if above in objects and objects[above][2]]
        cls = tuple(objects[roots[-1]][:2]) if roots else module_class
        rest = path[len(roots[-1]):].lstrip(".") if roots else path
        run_values = _RUN_VALUES.get(cls[1], ())
        if rest in run_values or rest.startswith(tuple(f"{name}." for name in run_values)):
            continue  # a value of the run that the constructor does not set
        top = rest.split(".")[0].split("[")[0]
        reads = sys_reads if python_module and not roots and top in sys_reads[0] else fresh.get(cls)
        if reads is None:  # a Python class: no Basilisk default
            if not _empty(value):
                found.append(path)
            continue
        if any(above in read and read[above] in (_UNSET, _LINK, None) for read in reads for above in _above(rest)):
            continue  # behind a pointer
        defaults = [read.get(rest, "<absent>") for read in reads]
        if any(default in (_UNSET, _LINK) for default in defaults):
            continue
        if not all(_same(defaults[0], default) for default in defaults[1:]):
            continue  # no default: the constructor leaves it as memory has it
        if defaults[0] == "<absent>" or not _same(defaults[0], value):
            found.append(path)
    return found


# Attributes that a method of the module fills, and the journal names the call: class -> path prefix -> method. The
# modules of the data ledger, the link gate, the contact pointing and the arrays' drives also hold a setting under the name that their C++
# version has (cpp/step_modules); the journal has it once, under the name of the setting.
_FILLED_BY_METHOD = {"Albedo": {"planets[0].grid.": "addPlanetandAlbedoDataModel"},
                     "_DownlinkGate": {"logInterval": "logThinner.intervalS"},
                     "SolarArrayDriveModule": {"logInterval": "logThinner.intervalS"},
                     "_DataLedger": {"logInterval": "logThinner.intervalS", "capacity": "capacityBits",
                                     "drivesPower": "transmitterPowerW"},
                     "_CommsPointingArbitrator": {"drivesPower": "commsPowerSink"}}


def _coverage_rows(built: list, fresh: dict) -> list[dict]:
    """One row per template: modules, set attributes, journaled ones, the
    source kinds of these and the attributes without an entry."""
    rows = []
    for template in built:
        by_tag: dict[str, list] = {}
        bodies: dict[str, str] = {}  # planetName -> the tag of its gravity body (TR-90)
        for tag, attribute, source, value, _ in template["journal"]:
            by_tag.setdefault(tag, []).append((attribute, source))
            if tag.startswith("gravBody.") and attribute == "planetName":
                bodies[value] = tag
        sources: dict[str, int] = dict.fromkeys(build_journal.SOURCE_KINDS, 0)
        count, missing = 0, []
        for module in template["modules"]:
            for path in _set_attributes(module, fresh):
                count += 1
                tag, attribute = module["tag"], path
                body = re.fullmatch(r"gravField\.gravBodies\[(\d+)\]\.(.+)", path)
                if body:  # a gravity body has its own tag (TR-90)
                    tag = bodies.get(module["values"].get(f"gravField.gravBodies[{body[1]}].planetName"), "")
                    attribute = body[2]
                for prefix, method in _FILLED_BY_METHOD.get(module["class"][1], {}).items():
                    attribute = method if attribute.startswith(prefix) else attribute
                source = _covering(attribute, by_tag.get(tag, []))
                if source is None:
                    missing.append(f"{module['tag']} ({module['class'][1]}): {path}")
                else:
                    sources[source] += 1
        rows.append({"template": Path(template["template"]).stem, "modules": len(template["modules"]),
                     "set": count, "journaled": count - len(missing), "sources": sources, "missing": missing})
    return rows


def _coverage_report(rows: list[dict]) -> str:
    """The rows as a table, with the totals."""
    head = f"{'template':50} {'modules':>7} {'set':>5} {'journaled':>9} {'share':>7}  field/parameter/engine/basilisk"
    lines = [head]
    for row in rows + [{"template": "total", "modules": sum(row["modules"] for row in rows),
                        "set": sum(row["set"] for row in rows), "journaled": sum(row["journaled"] for row in rows),
                        "sources": {kind: sum(row["sources"][kind] for row in rows)
                                    for kind in build_journal.SOURCE_KINDS}}]:
        share = 100.0 * row["journaled"] / row["set"] if row["set"] else 100.0
        kinds = "/".join(str(row["sources"][kind]) for kind in build_journal.SOURCE_KINDS)
        lines.append(f"{row['template']:50} {row['modules']:7d} {row['set']:5d} {row['journaled']:9d} "
                     f"{share:6.1f}%  {kinds}")
    return "\n".join(lines)


def test_a_coverage_child_that_hangs_fails_the_test_within_its_time_limit(tmp_path):
    """A coverage child that stops responding before it reads anything
    fails the test once it has made no progress for the stall limit,
    naming the limit and what the child read last, instead of holding the
    shard until the job's own timeout (a Windows runner waited 75 minutes,
    2026-12-13)."""
    import time

    start = time.monotonic()
    with pytest.raises(AssertionError, match=r"made no progress for 5 s and was stopped; it last read nothing"):
        _in_child("templates", {"templates": [str(_TEMPLATES[0])], "hang_s": 120}, tmp_path, [], stall_s=5.0)
    assert time.monotonic() - start < 60.0  # [s] the 120 s sleep was cut short


def test_a_coverage_call_has_a_time_limit_in_all(tmp_path):
    """However often its child makes progress, one call of the coverage
    child stops at its time limit in all."""
    import time

    start = time.monotonic()
    with pytest.raises(AssertionError, match=r"ran longer than 5 s in all and was stopped"):
        _in_child("templates", {"templates": [str(_TEMPLATES[0])], "hang_s": 120}, tmp_path, [], stall_s=60.0,
                  timeout_s=5.0)
    assert time.monotonic() - start < 60.0  # [s]


@pytest.mark.requires_basilisk
def test_a_crash_before_the_first_read_starts_the_child_again_once(tmp_path):
    """A coverage child that crashes before its first read (in its imports,
    as on a loaded Windows runner on 2026-12-16) blames no path: it starts
    again once, and the second child reads every value."""
    marker = tmp_path / "crashed-once"
    lines = _in_child("fresh", {"classes": [["Basilisk.architecture.sysModel", "SysModel"]],
                                "crash_once_before_read": str(marker)}, tmp_path, [])
    assert marker.exists() and [line[:2] for line in lines] == [["Basilisk.architecture.sysModel", "SysModel"]]


@pytest.mark.requires_basilisk
def test_a_read_that_runs_on_is_left_out_like_a_crash(tmp_path):
    """A read of a fresh object that makes no progress (a size never set,
    read as garbage: ``GravityGradientEffector.m_SC`` ran on for minutes
    on a loaded Windows runner, 2026-12-14) is treated as a crash: the
    child is stopped and starts again without that path, which reads as
    ``_UNSET``, with a warning that names it."""
    import time

    skip: list = []
    start = time.monotonic()
    with pytest.warns(UserWarning, match=r"made no progress for 5 s reading Basilisk.architecture.sysModel.SysModel "
                                         r"ModelTag; that path is left out"):
        # The imports before the first read took longer than 5 s on a loaded
        # Windows runner (#445): they get the usual limit.
        lines = _in_child("fresh", {"classes": [["Basilisk.architecture.sysModel", "SysModel"]],
                                    "hang_at": "ModelTag", "hang_at_s": 600}, tmp_path, skip, stall_s=5.0,
                          startup_s=_CHILD_STALL_S)
    assert time.monotonic() - start < 400.0  # [s] the 600 s read was cut short
    assert skip == [["Basilisk.architecture.sysModel.SysModel", "ModelTag"]]
    (module, name, reads), = lines
    assert (module, name) == ("Basilisk.architecture.sysModel", "SysModel")
    assert all(read["ModelTag"] == _UNSET for read in reads)


@pytest.mark.skipif(not _BASILISK_SRC.is_dir(), reason="the Basilisk sources are not here")
def test_the_state_pointers_of_a_fresh_object_are_not_read():
    """The members that point into a spacecraft's states are found in
    Basilisk's headers, one list per class, and a fresh object's walk does
    not read them (they hold garbage until ``linkInStates``)."""
    pointers = _eigen_pointer_members()
    assert {"ISCPntB_B", "c_B", "m_SC", "r_PN_N", "muPlanet"} <= pointers["GravityGradientEffector"]
    assert {"inertialPositionProperty", "inertialAttitudeProperty",
            "inertialAngVelocityProperty"} <= pointers["ThrusterDynamicEffector"]
    assert "thrForceScale" not in pointers.get("ThrusterDynamicEffector", ())

    read: list = []

    class ThrusterDynamicEffector:  # a stand-in that notes each read of its pointer member
        def __init__(self):
            self.mass = 2.0

        @property
        def inertialAttitudeProperty(self):
            read.append("inertialAttitudeProperty")
            return [[0.0]]

    leaves, _ = _value_leaves(ThrusterDynamicEffector(), lambda path: False, pointers=pointers)
    assert read == [] and leaves["mass"] == 2.0
    _value_leaves(ThrusterDynamicEffector(), lambda path: False)
    assert read == ["inertialAttitudeProperty"]  # without the list it is read


@pytest.mark.slow
@pytest.mark.requires_basilisk
def test_every_attribute_that_a_template_s_build_sets_has_a_journal_entry(tmp_path, eros_files_if_installed):
    """Each template that builds (31 needs the Eros files): each attribute
    that the build sets on a module of the pipeline has a journal entry,
    whatever its source kind (the section comment defines the terms). The
    report gives, per template, the modules, the attributes set, those with
    an entry and their source kinds. Each path of each ``FIELD`` entry is a
    field of the scenario."""
    from spacemissionstudio.engine import small_bodies
    from spacemissionstudio.schema import fields

    templates = [str(path) for path in _TEMPLATES if eros_files_if_installed or not path.stem.startswith("31_")]
    skip: list = []
    built = _in_child("templates", {"templates": templates,
                                    "small_bodies_dir": str(small_bodies.DEFAULT_DIR) if eros_files_if_installed
                                    else ""}, tmp_path, skip)
    classes = {_SYS_MODEL}
    for template in built:
        for module in template["modules"]:
            for cls in [module["class"], *(found[:2] for found in module["objects"].values() if found[2])]:
                if cls[0].startswith("Basilisk"):
                    classes.add(tuple(cls))
    fresh = {(module, name): reads for module, name, reads in
             _in_child("fresh", {"classes": sorted(classes)}, tmp_path, skip)}
    rows = _coverage_rows(built, fresh)
    report = _coverage_report(rows)
    for row in rows:
        for prefix, reason in _REPORT_ONLY.items():
            if row["template"].startswith(prefix) and row["missing"]:
                report += (f"\n\n{row['template']}: {len(row['missing'])} gap(s), not asserted ({reason}):\n"
                           + "\n".join(row["missing"]))
    print(report)
    for template in built:
        for tag, attribute, source, _, detail in template["journal"]:
            if source == build_journal.FIELD:
                for path in _paths(detail):
                    assert fields.field_at(path) is not None, (template["template"], tag, attribute, path)
    missing = [f"{row['template']}: {item}" for row in rows for item in row["missing"]
               if not row["template"].startswith(tuple(_REPORT_ONLY))]
    assert not missing, f"{len(missing)} attribute(s) set without a journal entry:\n" + "\n".join(missing) + (
        "\n\n" + report)


def test_the_coverage_child_s_location_and_crash_codes_work_on_each_platform(tmp_path, monkeypatch):
    """The coverage child writes its location without ``os.pwrite``
    (Windows has none), in binary mode, and the parent reads it back. A
    crash is a negative code on POSIX and an NTSTATUS code or 3
    (``abort()``) on Windows; a Python error (1) is never a crash."""
    import os

    where = tmp_path / "where.txt"
    where.write_bytes(b" " * 2048)
    monkeypatch.delattr(os, "pwrite", raising=False)
    fd = os.open(where, os.O_WRONLY | getattr(os, "O_BINARY", 0))
    try:
        for key, path in (("sat-1", "hub.mHub"), ("sat-1", "hub.IHubPntBc_B")):  # a later read overwrites
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, f"{key}\n{path}\n".ljust(2048).encode())
    finally:
        os.close(fd)
    data = where.read_bytes()
    assert len(data) == 2048 and data.decode().split("\n")[:2] == ["sat-1", "hub.IHubPntBc_B"]
    assert _crashed(-11, "linux") and not _crashed(1, "linux") and not _crashed(3, "linux")
    assert _crashed(0xC0000005, "win32") and _crashed(3, "win32") and not _crashed(1, "win32")
