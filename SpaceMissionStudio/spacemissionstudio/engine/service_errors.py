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

r"""The errors a :class:`~spacemissionstudio.engine.service.SimulationService`
raises. ``engine.service`` re-exports both; they are here so that the
modules the service uses can raise them without importing the service
back (audit CQ-04)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .results import ResultSet


class SimulationServiceError(Exception):
    """Raised on anything that prevents building or running the
    simulation -- an unsupported configuration, a kernel fetch failure
    (see :mod:`engine.kernels`), a malformed orbit IC, etc. Always carries
    a specific, actionable message; this service never silently skips a
    requested feature.
    """


class SimulationCancelled(Exception):
    """Raised by :meth:`SimulationService.run_live` when the
    ``should_cancel`` callback it was given starts returning ``True``
    mid-run (see ``gui.run_worker.RunWorker.request_cancel`` -- the "abort
    a running simulation" GUI feature). Carries ``partial_result``, the
    :class:`~spacemissionstudio.engine.results.ResultSet` extracted at the
    point of cancellation, so the caller can keep/show whatever was
    simulated before the user aborted instead of losing it -- an aborted
    run is meant to end cleanly with partial data, not act like a crash.
    """

    def __init__(self, partial_result: ResultSet):
        super().__init__("Simulation cancelled by the user")
        self.partial_result = partial_result
