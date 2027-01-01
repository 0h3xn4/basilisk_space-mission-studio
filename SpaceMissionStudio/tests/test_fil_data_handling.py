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
"""The data handling interface and its bench: Basilisk's
partitionedStorageUnit fed by the instruments and emptied by the link,
the ledger and the cases DHS-01 to DHS-06 (slice FIL-35, decisions DH-1
to DH-8)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema.firmware import CaseConfig, CriterionConfig, DataHandlingParameters, SegmentConfig

DHS = get("data_handling", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 1_000_000_000  # [ns] 1 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference" / "data_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

_NAIVE = r"""
#include <string.h>
#include "fil_data_handling_v1.h"

static FilDhsConfig cfg;

void fil_dhs_init(void)
{
}

void fil_dhs_reset(const FilDhsConfig *config, const FilDhsInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_dhs_step(const FilDhsInputs *inputs, FilDhsOutputs *outputs, FilDhsTelemetry *telemetry)
{
    int32_t fullest = -1;
    uint32_t i;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < cfg.num_partitions; ++i) {
        if (inputs->stored_Mbit[i] > 0.0f && (fullest < 0 || inputs->stored_Mbit[i] > inputs->stored_Mbit[fullest])) {
            fullest = (int32_t)i;
        }
    }
    outputs->record_mask = (1u << cfg.num_partitions) - 1u;
    outputs->downlink_partition = inputs->link_access ? fullest : FIL_DHS_NO_PARTITION;
    outputs->delete_partition = FIL_DHS_NO_PARTITION;
}
"""


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    built = {}
    for name, text in (("reference", _REFERENCE.read_text(encoding="utf-8")), ("naive", _NAIVE)):
        root = Path(tempfile.mkdtemp(prefix="smsd")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
        result = build(device_spec(source, DHS, ("fw.c",), options=options, device="data_store", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("26_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "dhs-fw", "name": "Data", "interface": {"kind": "data_handling", "version": 1},
             "spacecraft": "eo-sat", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _partitions():
    from spacemissionstudio.fil.plants.data_store import partitions_of

    return partitions_of(_check(_data()).spacecraft[0])


def _run(program: Path, case: CaseConfig, tmp_path: Path, parameters=None):
    from spacemissionstudio.fil.sensor_cases import run_sensor_case

    return run_sensor_case(case, program, DHS, _partitions(), "data_store", _RATE_NS,
                           parameters or DataHandlingParameters(), run_dir=tmp_path / case.id)


def _cases() -> dict:
    from spacemissionstudio.fil.library.data_handling import standard_cases

    return {c.id: c for c in standard_cases()}


def _hold(signal: str, value: float, start: float = 0.0, end=None) -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=value)


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2i: packets and the store's state in, the
    record mask, the partition to send down and the one to delete out."""
    assert (DHS.size("config"), DHS.size("inputs"), DHS.size("outputs"), DHS.size("telemetry")) == (96, 88, 16, 32)
    assert [s.name for s in DHS.outputs] == ["record_mask", "downlink_partition", "delete_partition", "status_flags"]
    header = codegen.header(DHS)
    assert "#define FIL_DHS_NO_PARTITION (-1)" in header and "int32_t downlink_partition;" in header


def test_the_ledger_keeps_a_recording_instruments_data_whole_or_loses_it():
    """In order, each recording instrument's data goes in whole if it
    fits, else it is lost; a partition that does not record drops its
    data."""
    from spacemissionstudio.fil.plants.data_store import Ledger

    ledger = Ledger(3)
    after = ledger.period(np.array([90.0, 0.0, 0.0]), np.array([5.0, 6.0, 7.0]), [True, True, False], 100)
    assert after == pytest.approx([95.0, 0.0, 0.0])
    assert ledger.lost == pytest.approx([0.0, 6.0, 0.0]) and ledger.dropped == pytest.approx([0.0, 0.0, 7.0])
    assert ledger.made == pytest.approx([5.0, 6.0, 7.0])


def test_a_bit_flip_in_a_counter_or_a_switch_word_flips_the_integer():
    """The packet counters, the link flag and the power bench's switch word
    are integers on the wire: a bit flip changes the integer, not a float
    with the same bits."""
    from spacemissionstudio.fil.faults import flip_bit

    assert flip_bit("packets_in", 3, 0) == 2 and flip_bit("lost_packets", 0, 31) == 2**31
    assert flip_bit("link_access", 1, 0) == 0 and flip_bit("sections_on", 5, 1) == 7


def test_each_setting_of_the_bench_reaches_the_firmware():
    """The packet's size and the two shares of a nearly full store, with values of their own."""
    from spacemissionstudio.fil.plants.data_store import DataStoreKit

    told = {"packet_size_bits": 4096, "high_fill_fraction": 0.75, "low_fill_fraction": 0.5}
    config = DataStoreKit(_partitions(), DataHandlingParameters(**told), 1).config(_RATE_NS)
    assert {name: config[name] for name in told} == told


def test_the_store_is_basilisks_and_the_ledger_follows_it(programs, tmp_path):
    """The partitions fill at the instruments' rates; in a pass the link
    takes 5 Mbit a second from the chosen partition; the packets finished
    are the made data over the packet size; and Basilisk's store holds what
    the ledger says it should."""
    case = CaseConfig("X-1", "bench", 120.0, profile=[_hold("initial_fill[0]", 0.1), _hold("access", 1.0, 30.0, 60.0)],
                      criteria=[CriterionConfig("max", "status_flags", "<=", 100.0)])
    s = _run(programs["reference"], case, tmp_path).bench.series
    assert s["stored_Mbit[1]"][10] == pytest.approx(10 * 0.004) and s["stored_Mbit[0]"][10] == pytest.approx(300.8)
    assert np.all(s["downlinked_Mbit"][32:60] == pytest.approx(5.0)) and s["downlinked_Mbit"][70] == 0.0
    made = s["made_total_Mbit"]
    assert np.sum(s["packets_in[0]"]) + np.sum(s["packets_in[1]"]) == pytest.approx(made[-1] * 1e6 / 8192.0, abs=2.0)
    kept = 300.0 + made - s["sent_total_Mbit"]
    assert s["stored_total_Mbit"] == pytest.approx(kept, abs=1e-6)


@pytest.mark.parametrize("case_id", [f"DHS-{k:02d}" for k in range(1, 7)])
def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path, case_id):
    """DHS-01 to DHS-06 pass with their default limits on template 26's
    data store (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = {c.id: c for c in standard_cases(DHS, None)}
    assert list(cases) == [f"DHS-{k:02d}" for k in range(1, 7)]
    result = _run(programs["reference"], cases[case_id], tmp_path)
    failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit) for c in result.criteria
              if c.verdict != "passed"]
    assert result.verdict == "passed", (case_id, result.error, failed)


def test_the_reference_deletes_the_least_important_partition_to_keep_the_camera(programs, tmp_path):
    """With the store all but full of housekeeping, the firmware stops
    recording it, then deletes it before the camera's data would be lost."""
    s = _run(programs["reference"], _cases()["DHS-03"], tmp_path).bench.series
    assert s["record_mask"][1] == 1 and s["deleted_total_Mbit"][-1] > 2990.0
    assert s["stored_Mbit[1]"][-1] < 2.0 and s["lost_total_Mbit"][-1] == 0.0  # recording again once emptied


def test_a_firmware_that_keeps_everything_fails_the_cases_that_say_so(programs, tmp_path):
    """Recording everything into a full store loses the camera's data; a
    partition whose reading drops out is skipped; no flag is ever set."""
    cases = _cases()
    full = _run(programs["naive"], cases["DHS-03"], tmp_path)
    assert full.criteria[0].verdict == "failed" and full.criteria[1].verdict == "no value"
    dropped = _run(programs["naive"], cases["DHS-05"], tmp_path)
    assert dropped.criteria[0].verdict == "no value" and dropped.criteria[1].verdict == "failed"


def test_a_data_handling_project_is_checked_against_the_spacecraft():
    """The project runs the spacecraft's data store: no devices, plant
    values that can run, faults on one of its two partitions, and the
    data bench's own truth signals."""
    from spacemissionstudio.fil.plants.data_store import partitions_of
    from spacemissionstudio.schema.base import ScenarioValidationError

    def case(**values) -> list:
        return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
            {"metric": "max", "signal": "lost_total_Mbit", "comparator": "<=", "limit": 0.0}]}]

    project = _check(_data(plant={"packet_size_bits": 1024}, cases=case(profile=[
        {"signal": "access", "kind": "hold", "value": 1.0}]))).firmware.projects[0]
    assert project.devices_on(None) == ["data_store"] and project.plant_parameters().packet_size_bits == 1024
    without = _data()
    without["spacecraft"][0]["data_handling"] = None
    without["spacecraft"][0].pop("thermal", None)  # its dissipations name the instruments' loads
    refused = [
        (_data(devices=["camera"]), "drives all the partitions: no devices"),
        (_data(plant={"packet_size_bits": 0.5}), "packet_size_bits must be a whole number"),
        (_data(plant={"low_fill_fraction": 0.95}), "low_fill_fraction must be more than 0 and less than"),
        (without, "spacecraft 'eo-sat' has 0"),
        (_data(cases=case(faults=[{"kind": "sensor_off", "unit": 2}])), "unit 2 is not a partition of 'eo-sat'"),
        (_data(cases=case(profile=[{"signal": "start_degC", "kind": "hold", "value": 1.0}])),
         "is not an input of the interface"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)
    no_store = _check(_data()).spacecraft[0]
    no_store.data_handling = None
    with pytest.raises(ValueError, match="no data store"):
        partitions_of(no_store)


def test_the_wizard_offers_the_data_handling():
    """Template 26's spacecraft has a data store with two instruments."""
    from spacemissionstudio.fil import starter

    scenario = _check(_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "data_handling"]
    assert [c.label for c in found] == ["eo-sat: Data handling, version 1, 2 partitions"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "eo-sat-data-store"


def test_fil_test_runs_the_data_handling_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a data handling project runs two standard cases and
    writes the report with the instruments' names and a plot line for each
    partition."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "data_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "dhs.json"
    scenario.write_text(json.dumps(_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "DHS-02", "--case", "DHS-03", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built dhs-fw for data_store" in out and "DHS-03   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    assert report["cases"][1]["sensors"] == {"kind": "data_handling", "names": ["camera", "housekeeping"]}
    html = (out_dir / "fil_report.html").read_text(encoding="utf-8")
    assert "stored_Mbit[1]" in html and "stored_Mbit[2]" not in html
