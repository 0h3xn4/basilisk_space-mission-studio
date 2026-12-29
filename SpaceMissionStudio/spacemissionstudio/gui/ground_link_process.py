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
"""The packets of a scenario's ground link and the files for the ground tool,
made in a child process.

Both need the simulation built, for its messages. Basilisk is not
thread-safe, so the build has its own process and shares nothing with a run
(:mod:`.pipeline_process`), and Cancel ends it at once.
"""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QThread, Signal

_logger = logging.getLogger(__name__)


def write_child(scenario_dict: dict, folder: str, settings, base_dir: str | None, programs: dict, tool: str | None,
                results) -> None:
    """Put how many files :func:`~..ground_link.files.write_files` wrote."""
    from ..ground_link.files import write_files

    _answer(results, lambda scenario: len(write_files(scenario, folder, settings, base_dir, programs, tool)), scenario_dict)


def packets_child(scenario_dict: dict, base_dir: str | None, results) -> None:
    """Put the packets of each spacecraft that have an interval: ``{spacecraft: [(APID, name, text)]}``,
    also those that the scenario does not send."""
    from ..ground_link.description import descriptions_of

    def packets(scenario):
        for spacecraft in scenario.spacecraft:
            spacecraft.ground_link = None
        return {description.spacecraft: [(packet.apid, packet.name, packet.text) for packet in description.packets
                                         if packet.interval_s is not None]
                for description in descriptions_of(scenario, base_dir)}

    _answer(results, packets, scenario_dict)


def _answer(results, make, scenario_dict: dict) -> None:
    from ..ground_link.model import GroundLinkError
    from ..schema.scenario import Scenario
    from ..sil.contract import SilError

    try:
        results.put(("ok", make(Scenario.from_dict(scenario_dict))))
    except (GroundLinkError, SilError) as exc:
        results.put(("error", str(exc)))
    except Exception as exc:  # noqa: BLE001 -- any failure of the build is said with its text, never raised
        results.put(("error", f"The scenario could not be built: {exc or type(exc).__name__}"))


class LinkWorker(QThread):
    """Waits for one of the children above. ``args`` are its arguments without the queue."""

    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, target, args: tuple) -> None:
        super().__init__()  # no parent: background_threads.start_detached
        self._target, self._args = target, args
        self._cancel_requested = threading.Event()

    def request_cancel(self) -> None:
        """Thread-safe: the child ends at once, and no signal comes."""
        self._cancel_requested.set()

    def run(self) -> None:
        from .pipeline_process import PipelineBuildCancelled, PipelineBuildError, run_child

        try:
            kind, value = run_child(self._target, self._args, "spacemissionstudio-ground-link", self._cancel_requested.is_set)
        except PipelineBuildCancelled:
            return
        except PipelineBuildError as exc:
            kind, value = "error", str(exc)
        except Exception as exc:  # noqa: BLE001 -- a process error is reported, never raised into Qt
            _logger.exception("The process for the ground link failed")
            kind, value = "error", str(exc) or type(exc).__name__
        (self.finished_ok if kind == "ok" else self.failed).emit(value)
