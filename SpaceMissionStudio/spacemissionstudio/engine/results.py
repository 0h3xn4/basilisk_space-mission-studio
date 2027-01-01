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

r"""
Typed simulation result containers, independent of how the data was
produced -- :class:`engine.service.SimulationService` builds :class:`TimeSeries`/
:class:`ResultSet` from Basilisk recorders, and
:class:`engine.mission_engine.MissionEngine` builds :class:`ReportEntry`/
:class:`CommandSummary` from executing a scenario's ``mission_sequence``
-- but nothing in this module imports Basilisk, so it is fully
unit-testable here with synthetic arrays (see ``tests/test_results.py``)
and reusable by both the future GUI (for plotting/tables) and headless/
batch runs (for CSV export) without either one depending on the other.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from collections.abc import Sequence
from typing import Any

import numpy as np

from .. import native

# The first line of every export of a run whose scenario differs from the
# editor's (``ResultSet.scenario_matches_editor`` False, audit HF-05 (b)):
# the image footer, the OEM's COMMENT lines and each CSV's ``# `` lines
# (decision DEC-11546).
STALE_LINE = "STALE: the scenario in the editor was changed after this run"


def output_path(out_dir: str | Path, file_name: str) -> Path:
    """``out_dir / file_name`` for a file name built from a scenario's names,
    or :class:`ResultsError` if it would land anywhere but directly inside
    ``out_dir``. Scenario.validate already refuses names that could do so
    (audit H3); this is the second line of defence at every write."""
    out_dir = Path(out_dir)
    path = out_dir / file_name
    if Path(file_name).name != file_name or path.resolve().parent != out_dir.resolve():
        raise ResultsError(f"refusing to write {file_name!r}: it would land outside {out_dir}")
    return path


class ResultsError(ValueError):
    """Raised on malformed result data (mismatched array lengths, etc.) --
    never silently truncated or NaN-padded.
    """


@dataclass(frozen=True)
class RunProvenance:
    """What produced a :class:`ResultSet` -- design-philosophy audit
    finding (``docs/ux_audit.md``, "no run provenance captured with
    results"): without this, two runs made months apart (possibly after
    a Basilisk/SpaceMissionStudio upgrade silently changed a module
    default) are indistinguishable after the fact, and a result can't be
    traced back to what actually produced it.

    Populated once per :class:`~spacemissionstudio.engine.service.SimulationService`
    instance, by that module (this one stays Basilisk-free -- see this
    file's own module docstring). Monte Carlo batches
    (``engine.monte_carlo``) bypass :class:`ResultSet` entirely (they
    archive raw Basilisk-retained data through
    ``Basilisk.utilities.MonteCarlo.RetentionPolicy``, a separate path),
    so this is only ever populated for an ordinary ``run()``/``run_live()``
    result -- :attr:`ResultSet.provenance` stays ``None`` otherwise.
    """

    spacemissionstudio_version: str
    basilisk_version: str
    run_started_utc: str  # ISO 8601, when SimulationService.build() started
    integrator: str  # the one the run used, schema.scenario.Scenario.run_integrator()
    dynamics_task_rate_s: float  # [s] schema.scenario.SimSettings.dynamics_task_rate_s
    # The adaptive integrator's error tolerances (engine.service
    # INTEGRATOR_*_TOLERANCE); None for the fixed-step Euler and RK2.
    integrator_relative_tolerance: float | None = None  # [-]
    integrator_absolute_tolerance: float | None = None  # [state units]
    # [s] 'Record every' as asked (schema SimSettings.record_interval_s, 0:
    # every step) and as done: Basilisk records on dynamics steps, so it is
    # rounded up to whole steps (audit SIM-10). None in a record from before.
    record_interval_s: float | None = None
    effective_record_interval_s: float | None = None
    # The scenario's seed (schema SimSettings.seed) and each model's
    # RNGSeed derived from it (engine.seeds.assign_rng_seeds); None and
    # empty in a record made before 2.0.0, whose rng_seed_note says why.
    rng_seed: int | None = None
    rng_seeds: dict[str, int] = field(default_factory=dict)
    # How the run's random generators were seeded. engine.service writes
    # its own note (seeds derived from sim_settings.seed, audit E5); this
    # default is what runs before 2.0.0 did, when every model kept
    # Basilisk's default RNGSeed (sys_model.h) and drew the same noise.
    rng_seed_note: str = (
        "deterministic: every sensor/fault/noise model used Basilisk's own default "
        "SysModel RNGSeed (0x1badcad1) -- seeds are only ever dispersed during a Monte Carlo batch, "
        "which does not produce a ResultSet"
    )
    # Configuration record (ECSS-Q-ST-80C 6.2.4, 6.2.7; remediation R01):
    # the Basilisk version the tool is qualified with and whether this run
    # used it, the other runtime dependencies, a hash of the scenario as
    # run, and the reference data files (SPICE kernels, gravity field,
    # magnetic model, space weather) with their sizes and SHA-256.
    qualified_basilisk_version: str = ""
    basilisk_qualified: bool = False
    dependency_versions: dict[str, str] = field(default_factory=dict)
    scenario_sha256: str = ""
    data_files: dict[str, dict[str, object]] = field(default_factory=dict)
    # Frames and time scales (ECSS-E-ST-10-09C 5.4.1, 5.4.2a, 5.4.4;
    # remediation R02): engine.time_system.time_scales(),
    # engine.frames.definitions()/TRANSFORMATIONS and the frame of each
    # series that has one.
    time_system: dict[str, object] = field(default_factory=dict)
    frames: dict[str, dict[str, str]] = field(default_factory=dict)
    transformations: dict[str, str] = field(default_factory=dict)
    series_frames: dict[str, str] = field(default_factory=dict)
    # The central body and the gravitational parameter the run used for it
    # (audit 3.1, 3.14: views that derive orbits from the recorded states,
    # such as the orbit-number axis, need the run's own GM). Empty and 0.0
    # in a record from before they were kept (1.3.1 and earlier).
    central_body: str = ""
    central_body_mu_m3_s2: float = 0.0  # [m^3/s^2]
    # The scenario file the run was loaded from and the SHA-256 of its bytes
    # as read, before migration (transparency audit, Phase 2b);
    # scenario_sha256 is the hash of the scenario as run. Empty when the run
    # did not start from an unchanged file (a scenario edited in the GUI).
    scenario_file: str = ""
    scenario_file_sha256: str = ""
    # The effective configuration (transparency audit, Phase 2c;
    # engine.effective_config): the values used that the file does not
    # give. effective_defaults: {place of an open params dictionary: {key:
    # value used}}; device_parameters: {actuator: {Basilisk attribute:
    # value}} of the wheels and thrusters Basilisk's factories made;
    # scenario_file_migrations: what loading changed in an older file
    # (schema.migrations.changes), with scenario_file. Empty in a record
    # from 1.3.1 or earlier.
    effective_defaults: dict[str, dict[str, object]] = field(default_factory=dict)
    effective_config_note: str = ""
    device_parameters: dict[str, dict[str, object]] = field(default_factory=dict)
    scenario_file_migrations: list[dict[str, object]] = field(default_factory=list)
    # The project configuration (transparency audit, Phase 3b;
    # config.registry.record): {"file": {path, sha256} or None, "overrides":
    # {parameter: {value, default, unit, source}}}. Empty overrides: every
    # parameter at its default. Empty in a record from before it was kept.
    configuration: dict[str, object] = field(default_factory=dict)
    # The scenario's computed and overridden values (the transparency plan,
    # Phase 5b; engine.value_consequences.value_mark_records): each one's path,
    # status ("computed", "edited", "overridden"), the value used, the
    # value computed, its source and, for an override, the reason. Empty
    # when the scenario marks none, and in a record from before.
    value_marks: list[dict[str, object]] = field(default_factory=list)
    # The spacecraft made from a preset (schema.scenario.preset_records):
    # the preset, how many of its values are kept, and those changed.
    presets: list[dict[str, object]] = field(default_factory=list)
    # The values read from a file (schema.scenario.import_records, Phase 8c), with the file's state when
    # the run started: unchanged, changed or missing. Empty without imports, and in a record from before.
    imports: list[dict[str, object]] = field(default_factory=list)
    # The models of the run other than the defaults (config.models,
    # Phase 6b; e.g. dynamics.shadowing_bodies with the bodies that shadow).
    # Empty when every model is its default, and in a record from before.
    models: dict[str, object] = field(default_factory=dict)
    plugins: list = field(default_factory=list)  # the plugins loaded (spacemissionstudio.plugins), when any
    # The scenario's overrides as the build applied them (engine.overrides,
    # schema 32, decision OV-8): kind, target, reason and, by kind, the
    # value before and after, or the file with its SHA-256 and the readers
    # subscribed again. Empty without overrides, and in a record from before.
    overrides: list = field(default_factory=list)
    # A Monte Carlo case run again (engine.monte_carlo.replay_case, plan A3): the batch folder
    # (archive_dir), the case number, the batch's scenario_sha256 and the case's rng_seeds from its
    # run<N>.json. Empty for every other run, and in a record from before.
    monte_carlo_case: dict[str, object] = field(default_factory=dict)
    # A run with device firmware in the loop (fil.closed_loop, slices FIL-19 and FIL-23): the interface, each
    # wheel's program, build key and SHA-256, the dynamics step the run copy took and the isolation in force.
    # Empty for every other run, and in a record from before.
    firmware: dict[str, object] = field(default_factory=dict)
    # The values set by hand while a debug run was paused (engine.run_control.set_state and
    # set_message_field, slice TR-R5-19): each one's mission time and UTC, kind ("state" or "message"),
    # target, field, index, value before and after, unit. Empty for every other run, and in a record from before.
    debug_edits: list[dict[str, object]] = field(default_factory=list)
    # Commands of a ground tool, or of a NASA cFS ("from" then says so), took part, live or from a record: for each
    # spacecraft with some, their count, the name of the record and its SHA-256. The scenario alone does not
    # give this run again, the record does. Empty for every other run, and in a record from before.
    ground_commands: list[dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> dict:
        record = asdict(self)
        for key in ("value_marks", "presets", "imports", "models", "plugins", "overrides",
                    "monte_carlo_case", "firmware", "debug_edits", "ground_commands"):  # recorded only when there are some: a run's record is as before
            if not record[key]:
                del record[key]
        return record

    def summary_lines(self) -> list[str]:
        """Short ASCII lines to embed in an output (a CCSDS COMMENT, a plot's
        metadata, a report footer): what produced it, from what input and
        reference data (UX/UI guidelines, "provenance on every output").
        The full record is :meth:`to_dict`."""
        qualified = "qualified" if self.basilisk_qualified else f"NOT the qualified {self.qualified_basilisk_version}"
        lines = [f"SpaceMissionStudio {self.spacemissionstudio_version}, Basilisk {self.basilisk_version} "
                 f"({qualified})",
                 f"Run {self.run_started_utc}, {self.integrator}, step {self.dynamics_task_rate_s:g} s",
                 f"Scenario SHA-256 {self.scenario_sha256 or 'not recorded'}"]
        if self.overrides:  # decision OV-8: an output says that its run was overridden
            lines.append(f"Overrides {len(self.overrides)}: "
                         + ", ".join(f"{record.get('kind')} {record.get('target')}" for record in self.overrides))
        lines += [f"Live commands {record['count']} for {record['spacecraft']}, record SHA-256 {record['sha256']}"
                  for record in self.ground_commands]
        for key, record in sorted(self.data_files.items()):
            name = Path(str(record.get("path", key))).name
            digest = record.get("sha256")
            lines.append(f"Data {name}: " + (f"SHA-256 {digest}" if digest else f"{record.get('size_bytes', '?')} bytes"))
        return [line.encode("ascii", "replace").decode("ascii") for line in lines]


#: The columns of a recorded quaternion (a star tracker's): Basilisk's order, the scalar part first. Results,
#: saved runs and exported files have these.
QUATERNION_COLUMNS = ("q0", "q1", "q2", "q3")
#: How the app shows them, in this order: as Markley and Crassidis write a quaternion, the vector part first and the
#: scalar part last (decision VAL-7). Only the order differs: no sign changes.
QUATERNION_LABELS = {"q1": "q1", "q2": "q2", "q3": "q3", "q0": "q4 (scalar)"}


@dataclass
class TimeSeries:
    """One named, multi-column time history (e.g. inertial position, in
    which case ``columns == ("x", "y", "z")`` and ``data`` has shape
    ``(n_samples, 3)``), plus the units it's in -- carried explicitly so a
    plot/export never has to guess.
    """

    name: str
    time_s: np.ndarray  # shape (n,), seconds since scenario epoch
    columns: Sequence[str]
    data: np.ndarray  # shape (n, len(columns))
    units: str = ""

    def __post_init__(self) -> None:
        self.time_s = np.asarray(self.time_s, dtype=float)
        self.data = np.asarray(self.data, dtype=float)
        if self.data.ndim == 1:
            # A recorder that never logged a single sample (e.g.
            # engine.mission_engine.MissionEngine.run() on a
            # mission_sequence with no propagate command in it at all --
            # ExecuteSimulation() is never called, so Basilisk's own
            # recorder .r_BN_N-style accessor returns a bare 1-D array of
            # shape (0,) rather than (0, len(columns)), losing the column
            # count entirely) can't be told apart from a genuinely
            # single-column series by shape alone once it's empty -- trust
            # the caller-supplied `columns` for the column count in that
            # case rather than guessing 1 (confirmed reachable directly
            # against a real Basilisk build; not a hypothetical).
            self.data = self.data.reshape(0, len(self.columns)) if self.data.shape[0] == 0 \
                else self.data.reshape(-1, 1)
        if self.data.shape[0] != self.time_s.shape[0]:
            raise ResultsError(
                f"TimeSeries {self.name!r}: time_s has {self.time_s.shape[0]} samples but "
                f"data has {self.data.shape[0]} rows -- these must match"
            )
        if self.data.shape[1] != len(self.columns):
            raise ResultsError(
                f"TimeSeries {self.name!r}: data has {self.data.shape[1]} columns but "
                f"{len(self.columns)} column names were given ({list(self.columns)})"
            )

    def to_csv(self, path: str | Path, comments: Sequence[str] = ()) -> Path:
        """One row per sample under a ``time_s,<column>_<unit>`` header;
        each of ``comments`` first, as a ``# `` line (what the file says
        when it is sent alone: :meth:`ResultSet.csv_comments`)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            for line in comments:
                f.write(f"# {line}\n")
            writer = csv.writer(f)
            header = ["time_s"] + [f"{c}" + (f"_{self.units}" if self.units else "") for c in self.columns]
            writer.writerow(header)
            if native.core() is not None:  # the same text, about seven times faster
                f.write(native.csv_rows(self.time_s, self.data).decode("ascii"))
                return path
            for t, row in zip(self.time_s, self.data):
                writer.writerow([f"{t:.9g}"] + [f"{v:.9g}" for v in row])
        return path


# Design-philosophy audit finding (docs/ux_audit.md, "no active
# conservation/drift diagnostic"): the only numerical-health signal this
# app had was translating a hard Basilisk integrator crash (NaN/inf) into
# a clear error -- a FINITE but wrong result (e.g. a too-coarse timestep
# drifting silently, not crashing) shipped with no flag at all. These
# generous, deliberately coarse tolerances exist to catch a genuine
# blowup/instability (orders of magnitude), not to grade an integrator's
# own fine-grained truncation error -- see
# engine.service.SimulationService._extract_results()'s own gate for
# exactly when this is even called (only a verified-two-body-only
# spacecraft/scenario; every perturbation/thrust source is excluded
# there specifically because it would make a real, non-conserved energy
# change look like a false positive here).
# The tolerance is the parameter dynamics.conservation_tolerance (1e-6) for the
# adaptive integrators and dynamics.conservation_tolerance_fixed_step (1 %) for
# euler and rk2 (engine.service.conservation_tolerance, decision DEC-11445); a
# project configuration can change both.


def _fraction_text(fraction: float) -> str:
    """A drift [-] as a percentage from 0.1 %, else as a number: "2.5%", "3.1e-06"."""
    return f"{fraction:.1%}" if fraction >= 1e-3 else f"{fraction:.1e}"


def _limit_text(tolerance: float) -> str:
    """A tolerance [-] as in :func:`_fraction_text`, without trailing zeros: "1%", "1e-06"."""
    return f"{tolerance * 100.0:g}%" if tolerance >= 1e-3 else f"{tolerance:g}"


def conservation_drift_warnings(name: str, mu: float, r_m: np.ndarray, v_m: np.ndarray,
                                 energy_tol: float | None = None, momentum_tol: float | None = None) -> list[str]:
    """Checks specific orbital energy (``v^2/2 - mu/r``) and orbital
    angular momentum magnitude (``|r x v|``) for drift away from their
    own first-sample value, over the recorded ``r_m``/``v_m`` time
    history -- both are EXACTLY conserved for true two-body (point-mass,
    unperturbed, unthrusted) motion, so a drift beyond ``energy_tol``/
    ``momentum_tol`` (a fraction of each quantity's own initial
    magnitude) on a scenario that IS two-body-only almost always means a
    numerical-integration problem, not real physics.

    Pure NumPy -- no Basilisk import, callable directly with synthetic
    arrays in a test. Returns an empty list when everything is within
    tolerance (including when there are fewer than 2 samples -- nothing
    to compare drift against yet). Never raises: this is a diagnostic,
    not a validation failure -- see :attr:`ResultSet.warnings`'s own
    docstring for why a caller should never treat a non-empty result as
    fatal.
    """
    from ..config import registry
    from .findings import Finding

    blow_up = registry.default("dynamics.conservation_tolerance_fixed_step")  # [-] 1 %, when the caller gives none
    energy_tol = blow_up if energy_tol is None else energy_tol  # [-]
    momentum_tol = blow_up if momentum_tol is None else momentum_tol
    warnings: list[str] = []
    if r_m.shape[0] < 2:
        return warnings
    r_mag = np.linalg.norm(r_m, axis=1)
    v_mag = np.linalg.norm(v_m, axis=1)
    specific_energy = 0.5 * v_mag ** 2 - mu / r_mag
    h_mag = np.linalg.norm(np.cross(r_m, v_m), axis=1)

    energy_scale = mu / max(r_mag[0], 1.0)  # [J/kg] the 1 m floor only matters for a degenerate r_mag[0] == 0
    energy_drift = float(np.max(np.abs(specific_energy - specific_energy[0]))) / energy_scale
    if energy_drift > energy_tol:
        warnings.append(Finding(
            f"{name}: orbital energy drifted {_fraction_text(energy_drift)} (limit {_limit_text(energy_tol)}) -- "
            "try a smaller dynamics step or a higher-order integrator",
            "run.energy_drift", actual=_fraction_text(energy_drift), limit=_limit_text(energy_tol),
        ))

    momentum_scale = max(float(h_mag[0]), 1e-12)
    momentum_drift = float(np.max(np.abs(h_mag - h_mag[0]))) / momentum_scale
    if momentum_drift > momentum_tol:
        warnings.append(Finding(
            f"{name}: angular momentum drifted {_fraction_text(momentum_drift)} (limit {_limit_text(momentum_tol)}) -- "
            "try a smaller dynamics step or a higher-order integrator",
            "run.momentum_drift", actual=_fraction_text(momentum_drift), limit=_limit_text(momentum_tol),
        ))
    return warnings


@dataclass
class ResultSet:
    """Every :class:`TimeSeries` produced by one simulation run, keyed by
    name (e.g. ``"sat-1.position_N"``, ``"sat-1.velocity_N"``). One
    :class:`ResultSet` per completed :meth:`engine.service.SimulationService.run`
    call.
    """

    scenario_name: str
    series: dict[str, TimeSeries] = field(default_factory=dict)
    # None unless a real SimulationService.run()/run_live() populated it
    # (see RunProvenance's own docstring for why Monte Carlo batches never
    # set this) -- every ResultSet built by hand in a test, or by
    # mission_engine's own propagate-free paths, is unaffected.
    provenance: RunProvenance | None = None
    # Informational only -- NEVER raised as an exception, never blocks a
    # run (see conservation_drift_warnings's own docstring for exactly
    # when/why this can be non-empty). Populated by
    # engine.service.SimulationService._extract_results() for whichever
    # spacecraft its own two-body-only gate applies to; empty for every
    # other spacecraft/scenario shape, and always empty for a hand-built
    # ResultSet (e.g. in a test).
    warnings: list[str] = field(default_factory=list)
    # What made each series (engine.lineage.SeriesLineage, slice TR-R1a-03):
    # filled by SimulationService._extract_results; empty for a hand-built
    # ResultSet, and engine.lineage.for_result gives it for any result.
    lineage: dict = field(default_factory=dict)
    # The run's modules, tasks and connections, the record of pipeline.json
    # (engine.pipeline_export.build, slice TR-R2-12): filled by
    # SimulationService._extract_results; empty for a hand-built ResultSet
    # and for a simulation without a connection graph.
    pipeline: dict = field(default_factory=dict)
    # What the run's ground link did, for each spacecraft (ground_link.report.LinkReport); empty without one.
    ground_link: list = field(default_factory=list, compare=False)
    # What the run's link to cFS did (cfs.report.CfsReport); None without one.
    cfs: Any = field(default=None, compare=False)
    # The controllers' decisions in a debug run (engine.decision_log, slice TR-R5-17), in time order;
    # empty in every other run. Point traces of a logged series show them (TR-R5-18).
    decisions: list = field(default_factory=list)
    # Whether the app's editor holds the scenario this run was made from
    # (audit HF-05 (b)): set by the GUI while it shows the run, so an export
    # of a run older than the editor says so; None (the command line, the
    # API) leaves it out of every record.
    scenario_matches_editor: bool | None = field(default=None, compare=False)

    def add(self, series: TimeSeries) -> None:
        if series.name in self.series:
            raise ResultsError(f"a TimeSeries named {series.name!r} was already added to this ResultSet")
        self.series[series.name] = series

    def provenance_record(self) -> dict:
        """What ``provenance.json`` holds: :attr:`provenance` and the run's
        warnings (``run_warnings``), which were printed or shown only until
        2026-10-29 (transparency audit, Phase 2f). Empty without provenance."""
        if self.provenance is None:
            return {}
        return dict(self.provenance_dict(), run_warnings=list(self.warnings))

    def provenance_dict(self) -> dict:
        """:attr:`provenance` as a dict, with ``scenario_matches_editor``
        when the GUI set it (audit HF-05 (b)); empty without provenance."""
        if self.provenance is None:
            return {}
        record = self.provenance.to_dict()
        if self.scenario_matches_editor is not None:
            record["scenario_matches_editor"] = bool(self.scenario_matches_editor)
        return record

    def stale_lines(self) -> list[str]:
        """``[STALE_LINE]`` when the GUI marked this run older than the
        editor's scenario (``scenario_matches_editor`` False, audit HF-05
        (b), decision DEC-11546), else none: the command line and the API
        never set the mark."""
        return [STALE_LINE] if self.scenario_matches_editor is False else []

    def csv_comments(self, name: str) -> list[str]:
        """The ``# `` lines a series' CSV starts with, so that a file sent
        alone says its time scale, epoch and frame (audit 2026-12 HF-15):
        the series and its unit, ``time_s`` as TDB seconds since t0 with t0
        in UTC, and the frame when the series has one; first
        :meth:`stale_lines` when the GUI marked the run older than the
        editor. None without :attr:`provenance` (a hand-built result: the
        file is as before)."""
        provenance = self.provenance
        if provenance is None:
            return []
        series = self.series[name]
        epoch = str(provenance.time_system.get("epoch_utc", "")) if provenance.time_system else ""
        lines = [f"SpaceMissionStudio result series {name}" + (f", unit {series.units}" if series.units else ""),
                 "time_s: TDB seconds since t0" + (f"; t0 = {epoch} UTC" if epoch else "; t0 = the scenario epoch")]
        frame = provenance.series_frames.get(name, "")
        if frame:
            lines.append(f"frame: {_frame_text(frame, provenance)}")
        return [line.encode("ascii", "replace").decode("ascii") for line in self.stale_lines() + lines]

    def export_csv(self, out_dir: str | Path, progress=None) -> dict[str, Path]:
        """Write one CSV per series into ``out_dir`` (created if needed),
        each starting with :meth:`csv_comments` (``# `` lines: the time
        scale, epoch and frame), plus a ``provenance.json`` sidecar when
        :attr:`provenance` is set. Returns ``{series_name: written_path}``
        (``"provenance"`` included as a key when that file was written).
        ``progress(written, total)``, when given, is called before each
        file and once at the end; it may raise to stop (the GUI's Cancel).
        """
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        total = len(self.series) + (self.provenance is not None)
        paths = {}
        for index, (name, ts) in enumerate(self.series.items()):
            if progress is not None:
                progress(index, total)
            paths[name] = ts.to_csv(output_path(out_dir, f"{name}.csv"), self.csv_comments(name))
        if self.provenance is not None:
            if progress is not None:
                progress(len(self.series), total)
            provenance_path = out_dir / "provenance.json"
            provenance_path.write_text(json.dumps(self.provenance_record(), indent=2))
            paths["provenance"] = provenance_path
        if progress is not None:
            progress(total, total)
        return paths


def _frame_text(frame: str, provenance: RunProvenance) -> str:
    """"N = EME2000 (SPICE J2000), centred on earth" for a series' frame
    mnemonic (engine.frames.series_frames), with its name from the run's
    frame definitions."""
    names = {mnemonic: str(fields.get("name", "")) for mnemonic, fields in (provenance.frames or {}).items()}
    if frame == "N":
        centre = f", centred on {provenance.central_body}" if provenance.central_body else ""
        return f"N = EME2000 (SPICE J2000){centre}"
    if frame == "B relative to N":
        return "attitude of B (spacecraft body) relative to N = EME2000 (SPICE J2000)"
    name = names.get(frame)
    return f"{frame} = {name}" if name else frame


@dataclass
class ReportEntry:
    """One ``engine.mission_engine.Command(kind="report")``'s result: a
    snapshot (not a time history -- see ``MissionEngine._run_report``'s
    own docstring) of the requested series' most recent values at the
    mission time this report command ran. Defined here (Basilisk-free),
    not in ``engine.mission_engine`` (which imports ``engine.service`` ->
    Basilisk at module level), so it and :class:`CommandSummary` stay
    unit-testable with synthetic data the same way :class:`TimeSeries`/
    :class:`ResultSet` already are.
    """

    label: str | None
    t_s: float  # [s] elapsed mission time when this report ran
    values: dict[str, np.ndarray]


@dataclass
class CommandState:
    """The exact state of every spacecraft right after a labelled
    Mission Sequence command ran (the last time it ran, for a command
    inside a ``while``): what a goal of a solve is judged on
    (``engine.solve``, UXR-S6). Read from each spacecraft's own
    integrator state, not from a recorder, so it is the state at that
    instant and not the last sample before it."""

    t_s: float  # [s] elapsed mission time when the command finished
    position_m: dict[str, np.ndarray]  # [m] by spacecraft name, relative to the central body, inertial axes
    velocity_m_s: dict[str, np.ndarray]  # [m/s] by spacecraft name, the same frame


@dataclass
class BurnReport:
    """One finite burn of the Mission Sequence as it was flown (``maneuver``
    with ``burn`` "finite", ``engine.mission_engine``)."""

    label: str | None  # of its step
    spacecraft: str
    start_s: float  # [s] elapsed mission time at ignition
    burn_time_s: float  # [s]
    delta_v_m_s: float  # [m/s]
    propellant_kg: float  # [kg]
    gravity_loss_m_s: float | None  # [m/s] against the instant burn; None for a burn across the velocity

    def text(self) -> str:
        """One line: "sat-1: finite burn (raise): 100.000 m/s in 512.3 s, 6.62 kg of propellant, ..."."""
        name = f" ({self.label})" if self.label else ""
        loss = ("no gravity loss to give (across the velocity)" if self.gravity_loss_m_s is None
                else f"gravity loss {self.gravity_loss_m_s:.3f} m/s")
        return (f"{self.spacecraft}: finite burn{name}: {self.delta_v_m_s:.3f} m/s in {self.burn_time_s:.1f} s, "
                f"{self.propellant_kg:.4g} kg of propellant, {loss}")


@dataclass
class CommandSummary:
    """Everything a ``mission_sequence`` run produced beyond the raw
    :class:`ResultSet`: one :class:`ReportEntry` per executed ``report``
    command, in execution order (so a ``report`` inside an ``if``/
    ``while`` only appears when that branch/iteration actually ran), plus
    a count of every command actually executed (a ``while`` body run 5
    times counts each of those 5 runs separately, matching how many times
    each command really affected the simulation). Built by
    ``engine.mission_engine.MissionEngine.run()``.
    """

    reports: list[ReportEntry] = field(default_factory=list)
    commands_executed: int = 0
    # {label: CommandState} of each labelled command that ran (UXR-S6).
    command_states: dict[str, CommandState] = field(default_factory=dict)
    burns: list[BurnReport] = field(default_factory=list)  # the finite burns, in execution order

    def export_csv(self, path: str | Path) -> Path:
        """Writes every :class:`ReportEntry` to one CSV at ``path``, long
        format (one row per scalar component of every requested series in
        every report -- ``report_index, t_s, label, series, component,
        value``) rather than one column per series: different ``report``
        commands can request different series with different shapes (a
        3-vector position alongside a scalar mass, say), so there is no
        single fixed set of columns a wide-format table could use across
        every row. Matches :meth:`TimeSeries.to_csv`'s own formatting
        convention (``%.9g``) for consistency with the per-series CSVs
        :meth:`ResultSet.export_csv` already writes.
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["report_index", "t_s", "label", "series", "component", "value"])
            for report_index, report in enumerate(self.reports):
                for series_name, values in report.values.items():
                    flat = np.asarray(values).reshape(-1)
                    for component_index, value in enumerate(flat):
                        writer.writerow([
                            report_index, f"{report.t_s:.9g}", report.label or "", series_name,
                            component_index, f"{float(value):.9g}",
                        ])
        return path
