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
"""``spacemissionstudio control-margins`` (42 review I42-02, I42-03) and the
sizing lines of ``model-analyses`` (I42-04)."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def test_gains_only_prints_the_read_out_and_the_predicted_margins(capsys):
    """Template 07 with --gains-only: K and P, a line per axis with its
    natural frequency, damping, settling time and overshoot, and the
    predicted delay margin per axis; no run."""
    assert cli.main(["control-margins", str(_TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"),
                     "--gains-only"]) == 0
    out = capsys.readouterr().out
    assert "sat-1: attitude loop, K 0.09198 N*m, P 0.7884 N*m*s, flight software step 1 s" in out
    assert "    z: 0.00621, 0.669, 154.1, 5.92" in out
    assert "z: crossover 0.05835 rad/s, phase margin 63.4 deg, delay margin 18.98 s" in out
    assert "run 1" not in out


def test_a_scenario_without_an_attitude_controller_is_an_error(capsys):
    """Template 01 has no pointing mode: exit 1 with the reason."""
    assert cli.main(["control-margins", str(_TEMPLATES / "01_two_body_circular_orbit.json")]) == 1
    assert "no spacecraft has an attitude controller" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_the_test_runs_prints_the_margins_and_writes_the_record(tmp_path, capsys):
    """A fast loop (template 06 made inertial pointing, I 1 kg*m^2, K 1,
    P 0.7, 0.1 s step): each run is a line, the margins follow, --out
    writes the record with every run."""
    data = json.loads((_TEMPLATES / "06_attitude_pointing_basic.json").read_text(encoding="utf-8"))
    sc = data["spacecraft"][0]
    # the template's wings turn and swing: this loop is a rigid body
    sc["solar_arrays"], sc["model"]["joints"] = [], []
    sc.update(fsw_mode="inertial3D", fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]}, control_params={"K": 1.0, "P": 0.7},
              inertia_kg_m2=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0], sigma_bn_init=[0.01, 0.0, 0.0])
    data["sim_settings"]["dynamics_task_rate_s"] = 0.1
    path, record = tmp_path / "fast.json", tmp_path / "margins.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["control-margins", str(path), "--max-gain", "2", "--min-gain", "0.5", "--out",
                     str(record)]) == 0
    out = capsys.readouterr().out
    assert "  run 1: baseline" in out and "    Delay margin: 1.4 s" in out
    assert "    Gain margin (upper): > 6.02 dB" in out
    written = json.loads(record.read_text(encoding="utf-8"))
    assert written["kind"] == "control_margins" and written["results"]["delay_unstable_s"] == pytest.approx(1.5)
    assert len(written["results"]["trials"]) >= 5


def test_the_sizing_lines_name_each_figure(capsys):
    """The sizing of a synthetic run: the secular torque, the cyclic
    momentum, the wheels' need with its margin, the time between dumps
    and the rods' dipole."""
    from test_disturbance_torques import _synthetic

    from spacemissionstudio.analyses import disturbances
    from spacemissionstudio.commands.design import _print_sizing
    from spacemissionstudio.schema.scenario import ActuatorConfig

    result, sc = _synthetic(lambda t: np.column_stack([2e-6 + 0 * t, 0 * t, 0 * t]), 6000.0, 1)
    sc.actuators = [ActuatorConfig("reaction_wheel", "rw-x", {"gsHat_B": [1.0, 0.0, 0.0], "maxMomentum": 0.05})]
    _print_sizing(disturbances.disturbance_budget(result, sc).sizing(0.2))
    out = capsys.readouterr().out
    assert "sizing over the whole orbits, per body axis: secular torque 2e-06, 0, 0 N*m" in out
    assert "(margin 20 %)" in out
    assert "time between dumps 6.944 h, no secular torque, no secular torque" in out
    assert "torque rods: 0.06667 A*m^2 cancel the secular torque at the weakest field, 3e-05 T" in out
