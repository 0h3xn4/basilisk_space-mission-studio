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
"""The build of Run › Pipeline before a run (slice TR-R2-17, decision
TR-106), in a child process.

:func:`build_record` builds the scenario's simulation without running it,
with the build journal on, and gives its ``pipeline.json`` record
(``engine.pipeline_export``), as ``spacemissionstudio pipeline`` does. The
build runs in a spawned process, not in a thread of the GUI process:

- Basilisk is not thread-safe, and SPICE's kernel pool is one per
  process, so a build in a thread could change the state of a run that
  the app starts meanwhile. A child shares nothing with a run.
- A build loads the SPICE kernels and cannot stop part way. Cancel ends
  the child at once (:func:`build_record`'s ``should_cancel``).

The child gets the scenario as its dictionary and sends back the record or
the reason of a failure. Importing this module imports no Qt and no
Basilisk: the child imports only what the build needs.
"""

from __future__ import annotations

import multiprocessing
import queue as queue_module
from collections.abc import Callable

_POLL_S = 0.1  # [s] how often the waiting thread looks for the result and for Cancel
_END_WAIT_S = 5.0  # [s] how long an ended child has to go before it is killed


class PipelineBuildError(Exception):
    """The build failed; the message says why."""


class PipelineBuildCancelled(Exception):
    """Cancel ended the build."""


def _child(scenario_dict: dict, model_base_dir: str | None, results) -> None:
    """The child process: build, then send ``("ok", record)`` or
    ``("error", reason)``."""
    try:
        from ..engine import pipeline_export
        from ..engine.service import SimulationService
        from ..schema.scenario import Scenario
    except ImportError as exc:
        results.put(("error", f"the pipeline needs Basilisk ({exc})"))
        return
    try:
        scenario = Scenario.from_dict(scenario_dict)
        # The journal costs a build only this once (decision TR-88); a build without initialize() runs nothing.
        service = SimulationService(scenario, model_base_dir=model_base_dir, journal=True)
        service.build(initialize=False)
        record = pipeline_export.build(service.pipeline_snapshot(), scenario, service.journal)
    except Exception as exc:  # noqa: BLE001 -- any build failure is reported with its message, never raised
        results.put(("error", f"the build failed: {exc or type(exc).__name__}"))
        return
    if not record:
        results.put(("error", "the simulation gives no connection graph (Basilisk 2.11 or later is needed)"))
        return
    results.put(("ok", record))


def build_record(scenario, model_base_dir: str | None = None,
                 should_cancel: Callable[[], bool] = lambda: False) -> dict:
    """The ``pipeline.json`` record of ``scenario`` built in a child
    process (module docstring). Raises :class:`PipelineBuildCancelled`
    when ``should_cancel()`` becomes true (the child is ended at once) and
    :class:`PipelineBuildError` when the build fails or the child ends
    without a result."""
    kind, value = run_child(_child, (scenario.to_dict(), model_base_dir), "spacemissionstudio-pipeline", should_cancel)
    if kind != "ok":
        raise PipelineBuildError(value)
    return value


def run_child(target: Callable, args: tuple, name: str, should_cancel: Callable[[], bool] = lambda: False) -> tuple:
    """What ``target(*args, results)`` puts into the queue ``results`` in a
    child process of its own: ``("ok", value)`` or ``("error", reason)``.
    Raises :class:`PipelineBuildCancelled` when ``should_cancel()`` becomes
    true and :class:`PipelineBuildError` when the child ends without a
    result."""
    context = multiprocessing.get_context("spawn")  # a fresh interpreter: no Qt state forked into it
    results = context.Queue()
    process = context.Process(target=target, args=(*args, results), name=name, daemon=True)
    process.start()
    kind = None
    try:
        while True:
            if should_cancel():
                raise PipelineBuildCancelled
            try:
                kind, value = results.get(timeout=_POLL_S)
                break
            except queue_module.Empty:
                if process.is_alive():
                    continue
                try:  # it can end right after it sent the result
                    kind, value = results.get(timeout=_POLL_S)
                    break
                except queue_module.Empty:
                    raise PipelineBuildError(f"the build process ended without a result "
                                             f"(exit code {process.exitcode})") from None
    finally:
        if kind is not None:  # it sent its result: let it end by itself (its exit handlers run; audit CQ-13)
            process.join(_END_WAIT_S)
        if process.is_alive():
            process.terminate()
        process.join(_END_WAIT_S)
        if process.is_alive():
            process.kill()
            process.join(_END_WAIT_S)
        results.close()
    return kind, value
