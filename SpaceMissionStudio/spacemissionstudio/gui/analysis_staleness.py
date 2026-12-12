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

"""Whether an analysis shown on a page was computed for the scenario as it
is now (audit 2026-12, HF-02).

The End of Life, re-entry, Design Checks and Propellant pages compute on
request and keep what they computed. Budgets elsewhere refresh by
themselves, so an analyst who changed the orbit or the mass read the old
"5-year rule: met" as the new one. Each of these pages now records the
scenario it computed for (:func:`scenario_key`, the run provenance's hash)
and, while the editor's scenario differs, shows :class:`StaleAnalysisBanner`
above the result with the button that computes it again, and sets its
verdicts to a neutral "not current". Undoing back to the scenario the
result was computed for hides the banner again.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from .feedback import StaleResultsBanner

NOT_CURRENT = "not current"  # a verdict's text while its result is stale


def scenario_key(scenario) -> str | None:
    """The scenario's SHA-256 (``output_provenance.scenario_sha256``), or
    None for no scenario (one that does not validate). Under 1 ms for the
    largest template; computed only for a page that shows a result."""
    if scenario is None:
        return None
    from ..output_provenance import scenario_sha256

    return scenario_sha256(scenario)


class StaleAnalysisBanner(StaleResultsBanner):
    """The stale-results banner of an analysis page: what is shown no
    longer matches the scenario, and ``action`` (the page's own button
    text) computes it again. ``rerun_requested`` is that button."""

    def __init__(self, action: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._action = action
        self.rerun_button.setText(action)
        self.rerun_button.setToolTip(f"{action} for the scenario as it is now")

    def show_stale(self, scenario_valid: bool) -> None:
        if scenario_valid:
            self.label.setText("Computed for an earlier version of the scenario: these figures and verdicts are "
                               f"not current. {self._action} to compute them again.")
        else:
            self.label.setText("Computed for an earlier version of the scenario, which now has a problem: these "
                               f"figures and verdicts are not current. Fix it in the Scenario Editor, then "
                               f"{self._action.lower()}.")
        self.rerun_button.setEnabled(scenario_valid)
        self.show()

    def set_stale(self, computed_key: str | None, current_scenario) -> bool:
        """Show or hide the banner for a result computed for the scenario
        ``computed_key`` (None: no result) against the editor's
        ``current_scenario``; returns whether the result is stale."""
        if computed_key is None:
            self.hide()
            return False
        current = scenario_key(current_scenario)
        if current == computed_key:
            self.hide()
            return False
        self.show_stale(scenario_valid=current is not None)
        return True
