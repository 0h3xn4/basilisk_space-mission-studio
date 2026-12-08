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
"""How was this computed? on the analysis pages of R1b (slices TR-R1b-07
to TR-R1b-10, decision TR-81): the Design checks, the Model analyses, the
re-entry estimate and the operations plan.

An analysis keeps its traces in a dict by key. A page names, for a table's
cell or a value sheet's row, the key of the figure it shows; the action
then opens that trace first, with every other trace of the analysis behind
it, so that a source ``trace: ...`` opens in the Trace panel.
"""

from __future__ import annotations

from collections.abc import Callable

from . import trace_affordance
from .calculation_panel import Explanation


def current_cell(table) -> tuple[int | None, int | None]:
    """The model row and column of ``table``'s current cell (a
    ``DataTable``); the first selected row and no column when it has none."""
    index = table.view.currentIndex()
    if index.isValid():
        source = table.proxy.mapToSource(index)
        return source.row(), source.column()
    return table.chosen_row(), None


def explanation(title: str, traces: dict, keys) -> Explanation | None:
    """The trace of the first key of ``keys`` in ``traces``, then every
    other trace; None when none of the keys has a trace."""
    first = next((traces[key] for key in keys if key in traces), None)
    if first is None:
        return None
    return Explanation(title, [first] + [trace for trace in traces.values() if trace is not first])


def install_table(table, title: Callable[[], str], traces: Callable[[], dict],
                  keys_of: Callable[[int, int | None], list], show: Callable[[object], None]) -> None:
    """The action on ``table``'s view: ``keys_of(row, column)`` gives the
    keys of the current cell's figure, the first with a trace opens."""

    def provider():
        row, column = current_cell(table)
        if row is None:
            return None
        return explanation(title(), traces(), keys_of(row, column))

    trace_affordance.install(table.view, provider, show, icon_shown=False)


def install_sheet(sheet, title: Callable[[], str], traces: Callable[[], dict], keys: dict,
                  show: Callable[[object], None]) -> None:
    """The action on each value of ``sheet`` (a ``ValueSheet``, after its
    ``set_rows``) whose row ``keys`` names: ``{row name: trace key}``."""
    for name, key in keys.items():
        label = sheet.value_label(name)
        if label is not None and key in traces():
            trace_affordance.install(label, lambda key=key: explanation(title(), traces(), [key]), show,
                                     icon_shown=False)
