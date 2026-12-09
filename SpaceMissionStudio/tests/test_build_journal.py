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
    assert [(e.module, e.attribute, e.value, e.source) for e in service.journal.entries] == [
        ("dynProcess", "priority", 100, "engine_default")]
    assert build_journal.active() is build_journal.OFF
