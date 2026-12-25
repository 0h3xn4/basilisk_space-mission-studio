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
"""GUI tests reach a handler through its control (audit CQ-10): a test
that calls ``widget._on_add()`` stays green when the Add button is no
longer connected, as UX-03's was. The number of such direct calls in
``tests/gui/`` may only go down: click the button, trigger the action or
emit the signal instead, and lower :data:`HANDLER_CALLS` when you do."""

import re
from pathlib import Path

GUI_TESTS = Path(__file__).resolve().parent / "gui"

#: Direct calls of a private handler (``._on_<name>(``) in tests/gui/: none since 2026-12-20 (audit CQ-10
#: closed). Reach a handler through its control (``controls.press_ok``) or emit the signal it is connected
#: to (``run_driver.start_run`` for a run's worker).
HANDLER_CALLS = 0


def _handler_calls() -> int:
    pattern = re.compile(r"\._on_[a-z0-9_]+\(")
    return sum(len(pattern.findall(path.read_text(encoding="utf-8"))) for path in GUI_TESTS.rglob("*.py"))


def test_gui_tests_call_no_more_private_handlers_than_before():
    """New GUI tests go through the controls; the count of direct handler
    calls only goes down, and :data:`HANDLER_CALLS` follows it."""
    found = _handler_calls()
    assert found <= HANDLER_CALLS, (f"{found} direct calls of private handlers (._on_...()) in tests/gui, more than "
                                    f"{HANDLER_CALLS}: click the control, trigger the action or emit the signal")
    assert found == HANDLER_CALLS, f"fewer direct handler calls ({found}): set HANDLER_CALLS to {found} in this file"
