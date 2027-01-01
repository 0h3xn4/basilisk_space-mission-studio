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
"""Deep trace: the run again to one time, with the inputs of a series'
module (``docs/developer/transparency-design.md`` section 5.3 item 6,
slices TR-R1b-14 and TR-R1b-15, decisions TR-3, TR-60 and TR-61).

A series from a Basilisk module (kind C of the design) has a lineage: the
module, its message and field. The deep trace goes one step further. For
one sample of the series, it shows what the module read at that time.

:func:`inputs_at` does this:

1. It builds the run again from the scenario as run, with the seeds of the
   run's provenance.
2. It finds the series' module in the connection graph's snapshot
   (:mod:`engine.pipeline`) and adds a recorder on each output message that
   feeds the module. A spacecraft hub also gets the inputs of its dynamic
   effectors that are modules of the task (drag, solar radiation pressure):
   they act on the hub's state.
3. It runs to the time of the sample and no further.
4. It compares the sample of the new run with the recorded sample. They
   must agree within 1e-6 of the series' scale (TR-3), as
   ``reproduction.compare_series`` compares a bundle.
5. It reads each upstream payload field by field (:class:`PayloadField`):
   from the recorder, which has an attribute for each field of the
   payload; a field the recorder does not give is read from the message
   at the stop time, which is the same time. A value that is not a
   number, a list of numbers or a text is shown by its ``repr``, with a
   note.

A deep trace is refused, with the reason (:class:`DeepTraceError`), for a
series that no Basilisk module writes, a Mission Sequence, a Monte Carlo
case, and a time past the first segment of a long run
(:mod:`engine.long_run`): a later segment starts from a carried state,
not from a build of the scenario.

No GUI. Basilisk is needed only to run :func:`inputs_at`.
"""

from __future__ import annotations

import copy
import math
import numbers
import warnings
from dataclasses import dataclass, field

import numpy as np

from ..schema import firmware as firmware_schema
from . import lineage as lineage_module
from . import long_run, pipeline
from .seeds import BASILISK_DEFAULT_RNG_SEED, model_key

TOLERANCE = 1e-6  # [-] of the series' scale (TR-3, reproduction.DEFAULT_RTOL)
CHUNKS = 20  # progress callbacks over the run to the sample


class DeepTraceError(Exception):
    """A deep trace that cannot be made, with the reason."""


class DeepTraceCancelled(Exception):
    """The caller cancelled the run (``should_cancel`` returned True)."""


@dataclass(frozen=True)
class PayloadField:
    """One field of a payload at the sample's time. ``value`` is a number,
    a text, or a nested list of numbers (a vector, a matrix); an uncommon
    type is its ``repr``, with a note. A payload's fields have no units in
    Basilisk's message definitions, so none is given here."""

    name: str
    value: object
    note: str = ""

    @property
    def text(self) -> str:
        """The value as one line: numbers to 9 significant digits, the rows
        of a matrix separated by "; "."""
        return _value_text(self.value)

    def to_dict(self) -> dict:
        return {"name": self.name, "value": self.value, "note": self.note}


def _value_text(value) -> str:
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, numbers.Integral):
        return str(int(value))
    if isinstance(value, numbers.Real):
        return f"{float(value):.9g}"
    if isinstance(value, (list, tuple)):
        if value and all(isinstance(item, (list, tuple)) for item in value):
            return "; ".join(_value_text(item) for item in value)
        return ", ".join(_value_text(item) for item in value)
    return str(value)


@dataclass(frozen=True)
class UpstreamMessage:
    """One output message that feeds the series' module, at the sample's
    time. ``readers`` are the inputs it is connected to, as
    ``"tag.input"``."""

    source: str  # the writing module's tag in the snapshot
    message: str  # its output message, e.g. "planetOutMsg" or "envOutMsgs[0]"
    payload_type: str  # e.g. "SpicePlanetStateMsgPayload"
    readers: tuple[str, ...] = ()
    fields: tuple[PayloadField, ...] = ()  # the payload, field by field
    note: str = ""

    @property
    def name(self) -> str:
        return f"{self.source}.{self.message}"

    def to_dict(self) -> dict:
        return {"source": self.source, "message": self.message, "payload_type": self.payload_type,
                "readers": list(self.readers), "fields": [f.to_dict() for f in self.fields], "note": self.note}


@dataclass(frozen=True)
class DeepTrace:
    """The result of :func:`inputs_at`."""

    series: str
    module: str  # the series' module tag
    time_s: float  # [s] the sample's time since the epoch
    index: int  # the sample's index in the recorded series
    columns: tuple[str, ...]
    recorded: tuple[float, ...]  # the sample of the run
    recomputed: tuple[float, ...]  # the same sample of the run again
    scale: float  # the series' largest value magnitude, in its own unit
    units: str = ""
    upstream: tuple[UpstreamMessage, ...] = ()
    notes: tuple[str, ...] = ()
    tolerance: float = TOLERANCE  # [-]

    @property
    def relative_difference(self) -> float:
        """The largest difference of a column, as a fraction of the scale."""
        worst = max((abs(a - b) for a, b in zip(self.recorded, self.recomputed)), default=0.0)
        if not all(math.isfinite(v) for v in self.recorded + self.recomputed):
            same = all(a == b or (math.isnan(a) and math.isnan(b)) for a, b in zip(self.recorded, self.recomputed))
            return 0.0 if same else math.inf
        if self.scale > 0.0:
            return worst / self.scale
        return 0.0 if worst == 0.0 else math.inf

    @property
    def agrees(self) -> bool:
        """True when the run again gives the recorded sample (TR-3)."""
        return self.relative_difference <= self.tolerance

    def to_dict(self) -> dict:
        return {"series": self.series, "module": self.module, "time_s": self.time_s, "index": self.index,
                "columns": list(self.columns), "units": self.units, "recorded": list(self.recorded),
                "recomputed": list(self.recomputed), "scale": self.scale,
                "relative_difference": self.relative_difference, "tolerance": self.tolerance,
                "agrees": self.agrees, "upstream": [m.to_dict() for m in self.upstream], "notes": list(self.notes)}


@dataclass
class _Plan:
    """What :func:`inputs_at` reads before it runs."""

    scenario: object
    series: object
    index: int
    module: str
    notes: list[str] = field(default_factory=list)


def sample_index(series, t_s: float) -> int:
    """The index of the sample of ``series`` nearest to ``t_s`` [s]."""
    times = np.asarray(series.time_s, dtype=float)
    if times.size == 0:
        raise DeepTraceError(f"{series.name} has no sample")
    return int(np.argmin(np.abs(times - float(t_s))))


def _provenance_value(provenance, key: str, default):
    if provenance is None:
        return default
    if isinstance(provenance, dict):
        return provenance.get(key, default) or default
    return getattr(provenance, key, default) or default


def plan(scenario_as_run, provenance, series, t_s: float) -> _Plan:
    """Checks that a deep trace of ``series`` at ``t_s`` can be made, and
    says what it runs. Needs no Basilisk. Raises :class:`DeepTraceError`
    with the reason when it cannot."""
    from ..schema.command import runs_sequence

    if _provenance_value(provenance, "monte_carlo_case", {}):
        raise DeepTraceError("this run is a Monte Carlo case: its dispersed values are set on the built "
                             "simulation, not in the scenario as run")
    if _provenance_value(provenance, "debug_edits", []):
        raise DeepTraceError(
            "values were set by hand while this debug run was paused: a run again from the scenario would not "
            "have them")
    if _provenance_value(provenance, "ground_commands", []):
        raise DeepTraceError("commands of a ground tool or of cFS took part in this run: a run again from the scenario "
                             "would not have them")
    if runs_sequence(getattr(scenario_as_run, "mission_sequence", None)):
        raise DeepTraceError("a Mission Sequence run is not traced deep: its commands change the simulation "
                             "while it runs")
    found = lineage_module.lineage_of(series.name, scenario_as_run)
    if found is None or found.producer != "basilisk_message" or not found.model_tag:
        what = "no lineage" if found is None else {
            "python_post": "is computed after the run, from other series (use its point trace)",
            "sms_module": "is logged by a SpaceMissionStudio module, not a Basilisk message",
        }.get(found.producer, "names no Basilisk module")
        raise DeepTraceError(f"{series.name} {'has ' + what if found is None else what}")
    index = sample_index(series, t_s)
    scenario = copy.deepcopy(scenario_as_run)
    notes = []
    if long_run.needs_segments(scenario_as_run):
        scenario, boundary_s = _first_segment(scenario_as_run)
        time_s = float(series.time_s[index])  # [s]
        if time_s > boundary_s + 1e-9:
            raise DeepTraceError(
                f"t = {time_s:g} s is past the first segment of this long run, which ends at {boundary_s:g} s: "
                "each later segment is a new simulation that starts from the state carried from the one before, "
                "not from the scenario as run")
        notes.append(f"a long run: its first segment (to {boundary_s:g} s) was run again")
    return _Plan(scenario, series, index, found.model_tag, notes)


def _first_segment(scenario):
    """The first segment of a long run as ``long_run.run_segmented``
    builds it, and its end [s]."""
    lengths = long_run.segment_lengths_s(scenario)
    segment = copy.deepcopy(scenario)
    segment.value_marks = []
    segment.space_weather = long_run._whole_span_space_weather(scenario)[0]
    segment.sim_settings.duration_days = lengths[0] / 86400.0  # [day]
    firmware_schema.cut_to_duration(segment)
    return segment, lengths[0]


def _apply_seeds(sim, recorded: dict) -> list[str]:
    """Gives each model the seed the run recorded for it, before the
    models are initialised (``seeds.assign_rng_seeds`` keeps a seed that is
    set). The keys follow ``assign_rng_seeds``. Returns the recorded keys
    that no model of the new build has."""
    used, counts = set(), {}
    for i, task in enumerate(sim.TaskList):
        for j, model in enumerate(task.TaskModels):
            if getattr(model, "RNGSeed", None) != BASILISK_DEFAULT_RNG_SEED:
                continue
            key = model_key(getattr(model, "ModelTag", "")) or f"TaskList[{i}].TaskModels[{j}]"
            counts[key] = counts.get(key, 0) + 1
            name = key if counts[key] == 1 else f"{key}#{counts[key]}"
            if name in recorded:
                model.RNGSeed = int(recorded[name])
                used.add(name)
    return sorted(key for key in recorded if key not in used and not key.startswith("Rec:"))


def _graph_outputs(sim) -> dict[tuple[str, str], tuple[object, str]]:
    """``(module key, output name) -> (message, payload type)``, the module
    keys as :func:`engine.pipeline.snapshot` gives them."""
    graph = sim.GetMessageConnectionGraph(includeRecorders=False)
    out, keys = {}, set()
    for record in graph.get("modules", ()):
        key, n = record["tag"], 1
        while key in keys:
            n += 1
            key = f"{record['tag']}#{n}"
        keys.add(key)
        for endpoint in record.get("outputs", ()):
            out[(key, endpoint.get("name", ""))] = (endpoint.get("message"), endpoint.get("payloadType", ""))
    return out


def readers_of(service, module: str) -> set[str]:
    """The module ``module`` and, for a spacecraft hub, its dynamic
    effectors that are modules of the task (drag, solar radiation
    pressure): the modules whose inputs are the series' inputs."""
    tags = {module}
    handle = service.spacecraft_handles.get(module)
    if handle is not None:
        for attribute in ("drag_effector", "srp_effector"):
            effector = getattr(handle, attribute, None)
            if effector is not None and getattr(effector, "ModelTag", ""):
                tags.add(effector.ModelTag)
    return tags


def upstream_of(snapshot: dict, readers: set[str]) -> dict[tuple[str, str], list[str]]:
    """``(source, message) -> ["tag.input", ...]``: each output message of
    the snapshot that feeds one of ``readers``."""
    out: dict[tuple[str, str], list[str]] = {}
    for connection in snapshot.get("connections", ()):
        source, target = tuple(connection["source"]), tuple(connection["target"])
        if target[0] in readers:
            out.setdefault(source, []).append(f"{target[0]}.{target[1]}")
    return dict(sorted(out.items()))


def inputs_at(scenario_as_run, provenance, series, t_s: float, *, model_base_dir=None, on_progress=None,
              should_cancel=None) -> DeepTrace:
    """Runs ``scenario_as_run`` again to the sample of ``series`` (a
    ``results.TimeSeries`` of the run) nearest to ``t_s`` [s], with a
    recorder on each message that feeds the series' module (module
    docstring). ``provenance`` (a ``RunProvenance`` or its record) gives
    the seeds. ``on_progress(fraction)`` is called during the run and
    ``should_cancel()`` checked, about :data:`CHUNKS` times; a cancel raises
    :class:`DeepTraceCancelled`. Raises :class:`DeepTraceError` when the
    trace cannot be made."""
    from Basilisk.utilities import macros

    from .service import SimulationService

    found = plan(scenario_as_run, provenance, series, t_s)
    time_s = float(series.time_s[found.index])  # [s]
    stop_ns = int(round(time_s * 1e9))  # [ns]
    service = SimulationService(found.scenario, model_base_dir=model_base_dir)
    service.build(initialize=False)
    sim = service.scSim
    snapshot = pipeline.snapshot(sim)
    if found.module not in snapshot.get("modules", {}):
        raise DeepTraceError(f"the module {found.module} of {series.name} is not in this run's simulation")
    module = snapshot["modules"][found.module]
    messages = _graph_outputs(sim)
    recorders = []
    for (source, message), readers in upstream_of(snapshot, readers_of(service, found.module)).items():
        msg, payload_type = messages.get((source, message), (None, ""))
        if msg is None or not hasattr(msg, "recorder"):
            found.notes.append(f"{source}.{message}: no message object to record")
            continue
        recorder = msg.recorder()
        sim.AddModelToTask(module["task"], recorder)
        recorders.append((source, message, payload_type, tuple(readers), msg, recorder))
    missing = _apply_seeds(sim, dict(_provenance_value(provenance, "rng_seeds", {})))
    if missing:
        found.notes.append("seeds of the run with no model in the new build: " + ", ".join(missing))
    service.initialize()
    _run_to(service, stop_ns, on_progress, should_cancel, macros)
    result = service._extract_results()
    again = result.series.get(series.name)
    if again is None:
        raise DeepTraceError(f"the run again gives no {series.name}")
    hits = np.nonzero(np.abs(np.asarray(again.time_s) - time_s) <= 0.5e-9)[0]  # [s]
    if hits.size == 0:
        raise DeepTraceError(f"the run again has no sample of {series.name} at t = {time_s:.9g} s")
    data = np.asarray(series.data, dtype=float)
    finite = np.abs(data[np.isfinite(data)])
    upstream = tuple(_upstream_message(source, message, payload_type, readers, msg, recorder, stop_ns)
                     for source, message, payload_type, readers, msg, recorder in recorders)
    return DeepTrace(series.name, found.module, time_s, found.index, tuple(series.columns),
                     tuple(float(v) for v in data[found.index]),
                     tuple(float(v) for v in np.asarray(again.data, dtype=float)[int(hits[-1])]),
                     float(finite.max()) if finite.size else 0.0, getattr(series, "units", "") or "",
                     upstream, tuple(found.notes))


def _upstream_message(source, message, payload_type, readers, msg, recorder, stop_ns) -> UpstreamMessage:
    index = _sample_of(recorder, stop_ns)
    if index is None:
        return UpstreamMessage(source, message, payload_type, readers, note="no sample at this time")
    return UpstreamMessage(source, message, payload_type, readers, payload_fields(msg, recorder, index))


def _plain(value):
    """A recorder's or a payload's value as plain Python: a number, a text
    or nested lists of numbers; None for another type."""
    if isinstance(value, (str, bool, numbers.Number)):
        return value.item() if isinstance(value, np.generic) else value
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace").rstrip("\x00")
    try:
        array = np.asarray(value)
    except Exception:  # noqa: BLE001 - an uncommon SWIG type: the caller shows its repr
        return None
    if array.dtype.kind in "biuf" and array.ndim <= 3:
        return array.tolist()
    if array.dtype.kind in "US":
        return array.tolist()
    return None


def payload_fields(msg, recorder, index: int) -> tuple[PayloadField, ...]:
    """The payload of ``msg`` at the recorder's sample ``index``, field by
    field (module docstring, step 5). The fields are the payload's SWIG
    attributes, in alphabetical order."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        payload = msg.read()
        names = [name for name in dir(payload) if not name.startswith("_") and name not in ("this", "thisown")]
    out = []
    for name in names:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            current = getattr(payload, name)
            if callable(current):
                continue
            note = ""
            recorded = getattr(recorder, name, None)
            if recorded is not None and not callable(recorded):
                value = _plain(np.asarray(recorded)[index]) if np.ndim(recorded) else _plain(recorded)
            else:
                value = _plain(current)
                note = "read from the message at this time: its recorder has no such field"
        if value is None:
            value, note = repr(current), f"an uncommon type ({type(current).__name__}): shown as its repr"
        if caught:
            note = "; ".join(filter(None, (note, "Basilisk marks this field as deprecated")))
        out.append(PayloadField(name, value, note))
    return tuple(out)


def _sample_of(recorder, stop_ns: int) -> int | None:
    """The index of the recorder's sample at ``stop_ns``, or None."""
    times = np.asarray(recorder.times(), dtype=np.int64)  # [ns]
    hits = np.nonzero(times == stop_ns)[0]
    return int(hits[-1]) if hits.size else None


def _run_to(service, stop_ns: int, on_progress, should_cancel, macros) -> None:
    """Runs the built and initialised ``service`` to ``stop_ns`` in
    :data:`CHUNKS` parts, as the run did (``_execute_until``)."""
    start_ns = int(service.scSim.TotalSim.CurrentNanos)
    if stop_ns <= start_ns:  # the first step (t = 0)
        service._execute_until(start_ns)
        if on_progress is not None:
            on_progress(1.0)
        return
    step_ns = max(1, (stop_ns - start_ns) // CHUNKS)
    now_ns = start_ns
    while now_ns < stop_ns:
        now_ns = min(stop_ns, now_ns + step_ns)
        try:
            service._execute_until(now_ns)
        except RuntimeError as exc:
            from .service import raise_clear_execution_error

            raise_clear_execution_error(exc)
        if on_progress is not None:
            on_progress((now_ns - start_ns) / max(1, stop_ns - start_ns))
        if should_cancel is not None and should_cancel():
            raise DeepTraceCancelled(f"cancelled at t = {now_ns * macros.NANO2SEC:g} s")
