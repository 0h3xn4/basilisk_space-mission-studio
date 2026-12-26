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
"""Thermal review R12 (decisions GS-01 to GS-06): named parameters that
set fields by path, a face's area scale, the section version they need,
and the goal seek that finds a parameter's value for a node temperature.
No Basilisk."""

from __future__ import annotations

import dataclasses
import math
from types import SimpleNamespace as NS

import pytest

from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig
from spacemissionstudio.schema.thermal import (ThermalCaseConfig, ThermalConfig, ThermalDissipationConfig,
                                               ThermalFaceConfig, ThermalNodeConfig, ThermalParameterConfig, compact)
from spacemissionstudio.thermal import cases, geometry, goal_seek, network, sweeps


def _thermal(**kw) -> ThermalConfig:
    return ThermalConfig(nodes=[ThermalNodeConfig("bus", capacitance_j_k=1000.0)],
                         faces=[ThermalFaceConfig("radiator", "+x", emissivity=0.8, absorptance=0.2),
                                ThermalFaceConfig("radiator", "-x", emissivity=0.8, absorptance=0.2)],
                         dissipations=[ThermalDissipationConfig("obc", "bus", power_w=5.0)], **kw)


_EPS = ThermalParameterConfig("radiator_eps", 0.6, ["faces[radiator:+x].emissivity", "faces[radiator:-x].emissivity"])


@pytest.mark.parametrize(("parameter", "message"), [
    (ThermalParameterConfig("p", 1.0, []), "give its targets"),
    (ThermalParameterConfig("p", 1.0, ["parameters[q].value"]), "cannot set another parameter"),
    (ThermalParameterConfig("p", 1.0, ["environment.albedo", "environment.albedo"]), "a target is given twice"),
    (ThermalParameterConfig("p", "x", ["environment.albedo"]), "value must be a number"),
])
def test_a_wrong_parameter_is_refused_saying_why(parameter, message):
    """A parameter without targets, setting another parameter, naming a
    target twice or without a number is refused."""
    with pytest.raises(ScenarioValidationError, match=message):
        parameter.validate("sat: thermal")


def test_parameters_or_an_area_scale_save_as_version_9_and_none_as_before():
    """Named parameters or a face's area scale make the section version
    9; without them it keeps its version."""
    assert compact(dataclasses.asdict(_thermal()))["version"] == 1
    saved = compact(dataclasses.asdict(_thermal(parameters=[_EPS])))
    assert saved["version"] == 9 and saved["parameters"][0]["name"] == "radiator_eps"
    scaled = _thermal()
    scaled.faces[0].area_scale = 2.0
    saved = compact(dataclasses.asdict(scaled))
    assert saved["version"] == 9 and saved["faces"][0]["area_scale"] == 2.0


def test_a_parameter_sets_its_targets_and_a_case_moves_it():
    """A case resolves the parameter onto both faces; an override of the
    parameter moves both; an override of one target still wins for that
    target; a target that names no number is refused with the parameter."""
    thermal = _thermal(parameters=[_EPS])
    resolved = cases.resolve(thermal, ThermalCaseConfig("nominal", "nominal"), "earth", "low", 0.0).thermal
    assert [f.emissivity for f in resolved.faces] == [0.6, 0.6]
    moved = ThermalCaseConfig("hot", "hot", overrides={"parameters[radiator_eps].value": 0.9,
                                                        "faces[radiator:-x].emissivity": 0.5})
    resolved = cases.resolve(thermal, moved, "earth", "low", 0.0).thermal
    assert [f.emissivity for f in resolved.faces] == [0.9, 0.5]
    assert thermal.faces[0].emissivity == 0.8  # the model itself is not changed
    broken = _thermal(parameters=[ThermalParameterConfig("p", 1.0, ["faces[radiator:+x].radiator"])])
    with pytest.raises(cases.CaseError, match="parameter 'p': target 'faces\\[radiator:\\+x\\].radiator' is not a "
                                              "number field"):
        cases.apply_parameters(broken)
    missing = _thermal(parameters=[ThermalParameterConfig("p", 1.0, ["faces[nothing].emissivity"])])
    with pytest.raises(cases.CaseError, match="parameter 'p': target 'faces\\[nothing\\].emissivity'"):
        cases.apply_parameters(missing)


def test_a_sensitivity_varies_a_parameter_not_its_targets():
    """The default sensitivity parameters start with the named ones and
    leave out the fields they set."""
    paths = sweeps.default_parameters(_thermal(parameters=[_EPS]))
    assert paths[0] == "parameters[radiator_eps].value"
    assert "faces[radiator:+x].emissivity" not in paths and "faces[radiator:+x].absorptance" in paths


def test_an_area_scale_scales_the_face_s_area():
    """A face entry's area scale multiplies the area the network takes
    for its absorption and emission."""
    plate = ModelPartConfig(name="plate", shape="panel", dimensions_m={"width": 1.0, "length": 2.0,
                                                                       "thickness": 0.01}, mass_kg=2.0)
    model = SpacecraftModelConfig(parts=[plate])
    geom = geometry.build(model)
    sc = NS(name="sat", model=model)

    def areas(scale):
        thermal = ThermalConfig(nodes=[ThermalNodeConfig("plate", ["plate"], specific_heat_j_kg_k=900.0)],
                                faces=[ThermalFaceConfig("plate", absorptance=0.6, emissivity=0.8,
                                                         area_scale=scale)])
        return sum(f.area_m2 for f in network.build(sc, thermal, geom).facets)

    assert areas(2.5) == pytest.approx(2.5 * areas(None))


def _fake(monkeypatch, response, nodes=("battery", "bus")):
    """``sweeps`` with each solve answered by ``response(value)`` [degC]."""
    calls = []
    monkeypatch.setattr(sweeps, "_resolved", lambda prepared, case: NS(nodes=[NS(name=n) for n in nodes]))
    monkeypatch.setattr(sweeps, "current_value", lambda thermal, path, spacecraft=None: 0.0)

    def solve(prepared, case, overrides):
        (value,) = overrides.values()
        calls.append(value)
        t = response(value)
        return NS(summary=[NS(name="battery", max_c=t, min_c=t - 10.0, mean_c=t - 5.0)])

    monkeypatch.setattr(sweeps, "_solve", solve)
    return calls


def test_goal_seek_finds_the_value_within_the_tolerance(monkeypatch):
    """A radiator-like response (hotter with less emissivity, not linear):
    the seek brackets, then closes in within 0.1 K in a few solves."""
    calls = _fake(monkeypatch, lambda eps: 20.0 + 15.0 / math.sqrt(eps))
    found = goal_seek.seek(NS(spacecraft=None), None, "faces[radiator].emissivity", "battery", "max", 40.0, 0.2, 0.9)
    exact = (15.0 / 20.0) ** 2
    assert found.converged and abs(found.error_k) <= 0.1 and found.value == pytest.approx(exact, rel=0.02)
    assert len(found.solves) == len(calls) <= 10 and found.solves[:2] == [(0.2, pytest.approx(20 + 15 / 0.2 ** 0.5)),
                                                                          (0.9, pytest.approx(20 + 15 / 0.9 ** 0.5))]
    low = goal_seek.seek(NS(spacecraft=None), None, "x", "battery", "min", 30.0, 0.2, 0.9)
    assert low.converged and abs(low.achieved_c - 30.0) <= 0.1


def test_goal_seek_says_why_it_cannot_seek(monkeypatch):
    """A target outside the two solves, an unknown node, a reversed
    bracket or quantity are refused; too few solves end with the closest
    value, not converged."""
    _fake(monkeypatch, lambda v: 10.0 * v)
    prepared = NS(spacecraft=None)
    with pytest.raises(sweeps.SweepError, match="battery max is 10.00 degC at 1 and 20.00 degC at 2: 50 degC is not "
                                                "between them"):
        goal_seek.seek(prepared, None, "x", "battery", "max", 50.0, 1.0, 2.0)
    with pytest.raises(sweeps.SweepError, match="'tank' is not a node \\(battery, bus\\)"):
        goal_seek.seek(prepared, None, "x", "tank", "max", 15.0, 1.0, 2.0)
    with pytest.raises(sweeps.SweepError, match="low \\(2\\) must be below high \\(1\\)"):
        goal_seek.seek(prepared, None, "x", "battery", "max", 15.0, 2.0, 1.0)
    with pytest.raises(sweeps.SweepError, match="quantity must be one of"):
        goal_seek.seek(prepared, None, "x", "battery", "hottest", 15.0, 1.0, 2.0)
    _fake(monkeypatch, lambda v: 10.0 * v ** 8)
    found = goal_seek.seek(prepared, None, "x", "battery", "max", 15.0, 0.5, 2.0, tolerance_k=1e-6, max_solves=4)
    assert not found.converged and len(found.solves) == 4
    assert abs(found.error_k) == min(abs(t - 15.0) for _v, t in found.solves)
