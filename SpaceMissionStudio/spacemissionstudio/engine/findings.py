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
"""The structured warnings, at their old place: :mod:`schema.findings`
holds them (audit CQ-04: the scenario's validation, at the bottom layer,
raises them, so they live in that layer). Every name is the same object,
so ``engine.findings.RULES`` is the table that plugins add to."""

from __future__ import annotations

from ..schema.findings import (LEVELS, NOT_FLYABLE_RULES, NOTE_RULES, RESULTS_AFFECTED_RULES, RULES,  # noqa: F401
                               Finding, Rule, explanation_lines, level, not_flyable, results_affected)
