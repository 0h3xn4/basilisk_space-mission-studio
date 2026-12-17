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

"""The live SIL panel (review FSW-UX-15, slice SW-15): while a SIL run
goes, Software › SIL runs shows its steps, the largest |residual| so
far with its signal, and plots of the residuals and of the program's
commands, updated with each progress chunk (``sil.runner.LiveState``).
The panel hides when the run ends: the comparison takes over.

"Stop at the first residual over" is on the SIL form (Run › Run): the
run then ends at the first step over the limit, as a failed run with
that step's inputs.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .theme import SPACE, set_role


def live_text(state) -> str:
    """The panel's status line for a ``sil.runner.LiveState``."""
    from ..sil.names import signal_names

    share = f" of about {state.expected_steps}" if state.expected_steps else ""
    parts = [f"Step {state.steps}{share}, t = {state.time_s:.6g} s."]
    if state.dropped_steps:
        parts.append(f"{state.dropped_steps} dropped.")
    if state.worst_signal:
        readable = signal_names([state.worst_signal], {}).get(state.worst_signal, state.worst_signal)
        unit = f" {state.worst_unit}" if state.worst_unit else ""
        parts.append(f"Largest |residual| so far: {state.worst:.3g}{unit} ({readable}) at t = "
                     f"{state.worst_time_s:.6g} s.")
    else:
        parts.append("No residual so far.")
    if state.stop_above is not None:
        parts.append(f"Stops at the first residual over {state.stop_above:g}.")
    return " ".join(parts)


class SilLivePanel(QWidget):
    """The running SIL run's live view; hidden when no SIL run goes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        header = QHBoxLayout()
        self.title_label = set_role(QLabel("SIL run in progress"), role="section-title")
        header.addWidget(self.title_label, 1)
        layout.addLayout(header)
        self.status_label = set_role(QLabel("Waiting for the first steps..."), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.hint_label = set_role(QLabel("Cancel in the status bar stops the run. The comparison shows here when "
                                          "it ends."), tone="secondary")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)
        self.plots = None  # a ResultsWidget (web view), made with the first samples
        self._layout = layout
        self.setVisible(False)

    def start(self, spacecraft: str) -> None:
        """A SIL run of ``spacecraft`` starts."""
        self.state = None
        self.title_label.setText(f"{spacecraft} in the loop: live")
        self.status_label.setText("Starting the program and building the simulation...")
        if self.plots is not None:
            self.plots.set_result(None)
        self.setVisible(True)

    def update_state(self, state) -> None:
        """A progress chunk of the running SIL run."""
        self.state = state
        self.status_label.setText(live_text(state))
        result = state.result
        if result is None or not result.series:
            return
        if self.plots is None:
            from .results_widget import ResultsWidget

            self.plots = ResultsWidget()
            self._layout.addWidget(self.plots, 1)
        self.plots.set_live_result(result)

    def stop(self) -> None:
        """The run ended (or did not start): the comparison takes over."""
        self.setVisible(False)
