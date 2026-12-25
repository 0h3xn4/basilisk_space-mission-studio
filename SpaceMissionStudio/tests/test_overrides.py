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

"""Overrides (transparency R6-01 to R6-07, decisions OV-1 to OV-9): the
``overrides`` section of the scenario (schema 19), the CSV reader, the
message playback module, value overrides on the built modules and a
template run with an attitude reference from a file."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.migrations import migrate
from spacemissionstudio.schema.overrides import OverrideConfig, validate_overrides
from spacemissionstudio.schema.references import find_spacecraft_references, rename_spacecraft
from spacemissionstudio.schema.scenario import Scenario, scenario_text

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str) -> Scenario:
    return load_scenario(next(p for p in sorted(_TEMPLATES.glob("*.json")) if p.name.startswith(prefix)))


def _rule(error) -> str | None:
    finding = getattr(error.value, "finding", None)
    return getattr(finding, "rule_id", None)


# --- The section in the scenario (R6-01) -----------------------------------


def test_a_scenario_without_overrides_writes_none_and_a_version_18_file_opens():
    """No overrides, no key: the templates' files are as before but the
    version. A version 18 file reads with an empty list."""
    scenario = _template("06_")
    assert scenario.overrides == []
    assert "overrides" not in json.loads(scenario_text(scenario))
    data = json.loads((_TEMPLATES / next(p.name for p in _TEMPLATES.glob("06_*.json"))).read_text(encoding="utf-8"))
    data["schema_version"] = 18
    assert migrate(data)["schema_version"] == 19


def test_each_kind_saves_its_own_source_and_reads_back():
    """A value, a message and a module override save with their own
    source only (no empty value, file or plugin) and read back equal."""
    scenario = _template("06_")
    scenario.overrides = [
        OverrideConfig("value", "sat-1_mrpFeedback.K", "a softer loop for the test", value=0.5),
        OverrideConfig("message", "sat-1_hillPoint.attRefOutMsg", "a reference from the ground", file="ref.csv"),
        OverrideConfig("module", "sat-1_attTrackingError", "the team's own error law", plugin="acme:tracking")]
    scenario.validate()
    saved = json.loads(scenario_text(scenario))["overrides"]
    assert saved == [
        {"kind": "value", "target": "sat-1_mrpFeedback.K", "reason": "a softer loop for the test", "value": 0.5},
        {"kind": "message", "target": "sat-1_hillPoint.attRefOutMsg", "reason": "a reference from the ground",
         "file": "ref.csv"},
        {"kind": "module", "target": "sat-1_attTrackingError", "reason": "the team's own error law",
         "plugin": "acme:tracking"}]
    again = Scenario.from_dict(json.loads(scenario_text(scenario)))
    assert again.overrides == scenario.overrides


@pytest.mark.parametrize("override, rule, words", [
    (OverrideConfig("value", "sat-1_mrpFeedback.K", " ", value=1.0), "schema.override_reason", "reason"),
    (OverrideConfig("number", "sat-1_mrpFeedback.K", "r", value=1.0), "schema.override_kind", "kind"),
    (OverrideConfig("value", "sat-1_mrpFeedback", "r", value=1.0), "schema.override_target", "<module tag>.<attr"),
    (OverrideConfig("module", "sat-1.mrpFeedback", "r", plugin="a:b"), "schema.override_target", "<module tag>"),
    (OverrideConfig("value", "sat-1_mrpFeedback.K", "r"), "schema.override_source", "needs its value"),
    (OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=1.0, file="a.csv"), "schema.override_source",
     "not file"),
    (OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=float("nan")), "schema.override_value", "finite"),
    (OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=[]), "schema.override_value", "list of 1 to 36"),
    (OverrideConfig("message", "sat-1_hillPoint.attRefOutMsg", "r", file="ref.txt"), "schema.override_file",
     ".csv"),
    (OverrideConfig("module", "sat-1_hillPoint", "r", plugin="Acme.tracking"), "schema.override_plugin",
     "<plugin>:<override>"),
])
def test_a_bad_override_is_refused_with_its_rule(override, rule, words):
    """Each field is checked, and the error names its rule."""
    with pytest.raises(ScenarioValidationError, match=words) as error:
        validate_overrides([override])
    assert _rule(error) == rule


def test_a_target_overridden_twice_or_inside_a_replaced_module_is_refused():
    """One override per target; no value or message of a module that a
    module override replaces."""
    value = OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=1.0)
    with pytest.raises(ScenarioValidationError, match=r"overrides\[0\] already overrides it"):
        validate_overrides([value, dataclasses.replace(value, value=2.0)])
    with pytest.raises(ScenarioValidationError, match="replaces the module sat-1_mrpFeedback"):
        validate_overrides([OverrideConfig("module", "sat-1_mrpFeedback", "r", plugin="a:b"), value])


def test_renaming_a_spacecraft_renames_the_targets_of_its_modules_only():
    """A rename follows the tags of the spacecraft's modules (its hub,
    its devices, its mid-step state) and leaves another spacecraft whose
    name starts the same, and shared modules, alone."""
    scenario = _template("06_")
    other = dataclasses.replace(scenario.spacecraft[0], name="sat-1_b")
    scenario.spacecraft.append(other)
    scenario.overrides = [
        OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=1.0),
        OverrideConfig("value", "sat-1.hub.mHub", "r", value=10.0),
        OverrideConfig("value", "midStepState_sat-1.x", "r", value=1.0),
        OverrideConfig("value", "sat-1_b_mrpFeedback.K", "r", value=1.0),
        OverrideConfig("value", "eclipse.rEqCustom", "r", value=1.0)]
    assert [r.path for r in find_spacecraft_references(scenario, "sat-1") if r.path.startswith("overrides")] == [
        "overrides[0].target", "overrides[1].target", "overrides[2].target"]
    rename_spacecraft(scenario, "sat-1", "alpha")
    assert [o.target for o in scenario.overrides] == [
        "alpha_mrpFeedback.K", "alpha.hub.mHub", "midStepState_alpha.x", "sat-1_b_mrpFeedback.K", "eclipse.rEqCustom"]


def test_explain_lists_each_override_with_its_reason():
    """Explain has an Overrides section: a badge per kind and one line per
    override with what replaces the target and why (R6-02)."""
    from spacemissionstudio.engine.scenario_explainer import explain

    scenario = _template("06_")
    assert "Overrides" not in [section.title for section in explain(scenario).sections]
    scenario.overrides = [
        OverrideConfig("value", "sat-1_mrpFeedback.K", "a softer loop", value=0.5),
        OverrideConfig("value", "sat-1_mrpFeedback.knownTorquePntB_B", "a known torque", value=[0.0, 0.0, 1e-4]),
        OverrideConfig("message", "sat-1_hillPoint.attRefOutMsg", "a reference from the ground", file="ref.csv")]
    section = next(s for s in explain(scenario).sections if s.title == "Overrides")
    assert [badge.label for badge in section.badges] == ["2 values", "1 message"]
    assert section.notes == [
        "sat-1_mrpFeedback.K: set to 0.5 (a softer loop)",
        "sat-1_mrpFeedback.knownTorquePntB_B: set to [0, 0, 0.0001] (a known torque)",
        "sat-1_hillPoint.attRefOutMsg: from the file ref.csv (a reference from the ground)"]


# --- The CSV reader (R6-03, R6-06) -----------------------------------------


def _write(tmp_path, text: str, name: str = "ref.csv") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.requires_basilisk
def test_the_reader_takes_fields_indexes_units_and_holds_each_row(tmp_path):
    """A file of the payload type reads its columns; a unit that matches
    Basilisk's header is taken; each row holds until the next."""
    from spacemissionstudio.engine import overrides

    path = _write(tmp_path, "# payload: AttRefMsgPayload\n"
                            "time_s,sigma_RN[0],sigma_RN[1],sigma_RN[2],omega_RN_N[2] (rad/s)\n"
                            "0,0.1,0,0,0.001\n10,0.2,0,0,0.002\n")
    series = overrides.read_series(path, "AttRefMsgPayload")
    assert series.times_s == (0.0, 10.0)
    assert series.columns == (("sigma_RN", (0,)), ("sigma_RN", (1,)), ("sigma_RN", (2,)), ("omega_RN_N", (2,)))
    assert [series.row_at(t) for t in (-1.0, 0.0, 9.99, 10.0, 99.0)] == [0, 0, 0, 1, 1]
    payload = overrides.payload_at(series, 1)
    assert list(payload.sigma_RN) == [0.2, 0.0, 0.0]
    assert list(payload.omega_RN_N) == [0.0, 0.0, 0.002]
    assert list(payload.domega_RN_N) == [0.0, 0.0, 0.0]  # no column: the payload's default


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("text, words", [
    ("time_s,sigma_RN[0]\n0,1\n", "line 1: give the payload type first"),
    ("# payload: AttGuidMsgPayload\ntime_s,sigma_BR[0]\n0,1\n", "holds AttGuidMsgPayload, but the message is "
                                                                 "AttRefMsgPayload"),
    ("# payload: AttRefMsgPayload\nt,sigma_RN[0]\n0,1\n", "line 2: the first column is 'time_s'"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_XY[0]\n0,1\n", "has no field 'sigma_XY'"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[3]\n0,1\n", r"sigma_RN takes \[0\.\.2\]"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN\n0,1\n", r"sigma_RN takes \[0\.\.2\]"),
    ("# payload: AttRefMsgPayload\ntime_s,omega_RN_N[0] (deg/s)\n0,1\n", "not 'deg/s'"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0],sigma_RN[0]\n0,1,1\n", "there twice"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n0,1\n0,2\n", "line 4: the time 0 s does not rise"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n0,x\n", "line 3: every value must be a number"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n0,inf\n", "line 3: every value must be finite"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n0,1,2\n", "line 3: 3 values, the header has 2"),
    ("# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n", "give a header line and at least one row"),
])
def test_a_bad_file_is_refused_with_its_line(tmp_path, text, words):
    """The payload type, the header and each row are checked; the error
    names the line."""
    from spacemissionstudio.engine import overrides

    with pytest.raises(overrides.OverrideError, match=words):
        overrides.read_series(_write(tmp_path, text), "AttRefMsgPayload")


@pytest.mark.requires_basilisk
def test_the_template_text_reads_back_as_the_defaults(tmp_path):
    """The start file of a payload type lists its numeric fields and reads
    back as the payload's defaults."""
    from spacemissionstudio.engine import overrides

    text = overrides.template_text("AttRefMsgPayload")
    assert text.startswith("# payload: AttRefMsgPayload\ntime_s,")
    series = overrides.read_series(_write(tmp_path, text), "AttRefMsgPayload")
    assert len(series.columns) == 9 and series.rows == ((0.0,) * 9,)


@pytest.mark.requires_basilisk
def test_the_playback_takes_the_producers_place_and_writes_the_row_of_each_time(tmp_path):
    """MessagePlayback takes the place of the producer in its task: the
    producer still runs (its other output is as before), and the
    overridden message, which a recorder made before reads, holds the row
    of each step's time."""
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import SimulationBaseClass, macros

    from spacemissionstudio.engine import overrides

    class Producer(sysModel.SysModel):
        def __init__(self):
            super().__init__()
            self.ModelTag = "producer"
            self.attRefOutMsg = messaging.AttRefMsg()
            self.otherOutMsg = messaging.AttRefMsg()

        def UpdateState(self, CurrentSimNanos):  # noqa: N802, N803 - Basilisk's names
            payload = messaging.AttRefMsgPayload()
            payload.sigma_RN = [9.0, 0.0, 0.0]
            self.attRefOutMsg.write(payload, CurrentSimNanos, self.moduleID)
            self.otherOutMsg.write(payload, CurrentSimNanos, self.moduleID)

    series = overrides.read_series(_write(tmp_path, "# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n"
                                                    "0,0.1\n2.5,0.3\n"))
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("p")
    process.addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    producer = Producer()
    sim.AddModelToTask("t", producer)
    recorder, other = producer.attRefOutMsg.recorder(), producer.otherOutMsg.recorder()
    sim.AddModelToTask("t", recorder)
    sim.AddModelToTask("t", other)
    playback = overrides.MessagePlayback(producer, "attRefOutMsg", series)
    overrides.take_place(sim.TaskList[0], producer, playback)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(4.0))
    sim.ExecuteSimulation()
    assert [round(row[0], 6) for row in recorder.sigma_RN] == [0.1, 0.1, 0.1, 0.3, 0.3]
    assert [row[0] for row in other.sigma_RN] == [9.0] * 5
    assert playback.ModelTag == "producer" and playback.row == 1


# --- On the built simulation (R6-05 to R6-07) ------------------------------


def _service(scenario):
    from spacemissionstudio.engine.service import SimulationService

    return SimulationService(scenario)


@pytest.mark.requires_basilisk
def test_a_value_override_replaces_the_built_value_and_the_journal_says_why():
    """The override replaces the gain that the build set; the journal's
    last entry of it is the override with its reason; the provenance
    keeps the value before and after."""
    from spacemissionstudio.engine import build_journal, overrides

    scenario = _template("06_")
    scenario.overrides = [OverrideConfig("value", "sat-1_mrpFeedback.K", "a softer loop", value=0.5)]
    service = _service(scenario)
    service.journal = build_journal.BuildJournal()
    service.build(initialize=False)
    module, _ = overrides.modules_by_tag(service.scSim)["sat-1_mrpFeedback"]
    assert module.K == 0.5
    entry = service.journal.last("sat-1_mrpFeedback", "K")
    assert (entry.value, entry.source, entry.detail) == (0.5, "override", "overrides[0]: a softer loop")
    record = service.nominal_provenance().to_dict()["overrides"]
    assert record[0]["after"] == 0.5 and record[0]["before"] != 0.5 and record[0]["reason"] == "a softer loop"


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("override, words", [
    (OverrideConfig("value", "sat-1_mrpFeedbak.K", "r", value=1.0), "makes no module 'sat-1_mrpFeedbak'; close: "
                                                                     "sat-1_mrpFeedback"),
    (OverrideConfig("value", "sat-1_mrpFeedback.Kx", "r", value=1.0), "has no attribute 'Kx'"),
    (OverrideConfig("value", "sat-1_mrpFeedback.K", "r", value=[1.0, 2.0]), "holds one number"),
    (OverrideConfig("value", "sat-1_mrpFeedback.knownTorquePntB_B", "r", value=1.0), "give a list of 3"),
    (OverrideConfig("message", "sat-1_hillPoint.attOutMsg", "r", file="ref.csv"), "no output message 'attOutMsg'; "
                                                                                 "its outputs: attRefOutMsg"),
    (OverrideConfig("message", "sat-1_mrpFeedback.intFeedbackTorqueOutMsg", "r", file="ref.csv"),
     "no module reads intFeedbackTorqueOutMsg"),
    (OverrideConfig("module", "sat-1_hillPoint", "r", plugin="acme:point"), "needs a plugin's add_module_override"),
])
def test_an_override_the_build_cannot_apply_stops_it_with_the_reason(override, words):
    """A module, an attribute, a shape or a message that does not fit
    stops the build; the error names the override."""
    from spacemissionstudio.engine.service import SimulationServiceError

    scenario = _template("06_")
    scenario.overrides = [override]
    with pytest.raises(SimulationServiceError, match=r"overrides\[0\] \(" + override.target.replace(".", r"\.")
                       + r"\).*" + words):
        _service(scenario).build(initialize=False)


@pytest.mark.requires_basilisk
def test_a_file_that_does_not_cover_the_run_is_refused(tmp_path):
    """A message file starts at 0 and reaches the end of the run."""
    from spacemissionstudio.engine.service import SimulationServiceError

    scenario = _template("06_")
    scenario.sim_settings.duration_days = 0.001  # [day] 86.4 s
    scenario._base_dir = str(tmp_path)
    _write(tmp_path, "# payload: AttRefMsgPayload\ntime_s,sigma_RN[0]\n0,0\n60,0\n")
    scenario.overrides = [OverrideConfig("message", "sat-1_hillPoint.attRefOutMsg", "r", file="ref.csv")]
    with pytest.raises(SimulationServiceError, match="ends at 60 s, the run at 86.4 s"):
        _service(scenario).build(initialize=False)


@pytest.mark.requires_basilisk
def test_template_06_flies_an_attitude_reference_from_a_file(tmp_path):
    """Template 06 points at the Hill frame. With its reference message
    from a file (inertial: sigma_RN 0, no rate), the attitude tracker
    reads the file instead, and the spacecraft settles on the inertial
    frame; the Hill-frame run does not. The provenance names the file and
    its readers."""
    scenario = _template("06_")
    scenario.sim_settings.duration_days = 0.01  # [day] 864 s: a few time constants of the loop
    end_s = scenario.sim_settings.duration_days * 86400.0  # [s]
    _write(tmp_path, f"# payload: AttRefMsgPayload\ntime_s,sigma_RN[0],sigma_RN[1],sigma_RN[2]\n0,0,0,0\n"
                     f"{end_s:g},0,0,0\n")
    nominal = _service(scenario).run()
    scenario._base_dir = str(tmp_path)
    scenario.overrides = [OverrideConfig("message", "sat-1_hillPoint.attRefOutMsg", "hold inertial for the test",
                                         file="ref.csv")]
    service = _service(scenario)
    result = service.run()
    final = np.linalg.norm(result.series["sat-1.attitude_sigma_BN"].data[-1])
    assert final < 0.01, final
    assert np.linalg.norm(nominal.series["sat-1.attitude_sigma_BN"].data[-1]) > 0.05
    from spacemissionstudio.engine import pipeline

    module = pipeline.snapshot(service.scSim)["modules"]["sat-1_hillPoint"]  # the pipeline still shows it
    assert (module["class"], module["outputs"]) == ("hillPoint", ["attRefOutMsg"])
    record = result.provenance.to_dict()["overrides"][0]
    assert record["readers"] == ["sat-1_attTrackingError.attRefInMsg"]
    assert record["payload"] == "AttRefMsgPayload" and len(record["sha256"]) == 64
