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

"""Reach a handler through its control, as a user does (audit CQ-10):
a test that calls the accept handler itself stays green when the OK button
is no longer connected."""


def press_ok(dialog) -> None:
    """Click the dialog's OK (or Save) button, as a user does: the test then
    goes through the button's connection, not the handler (audit CQ-10)."""
    from PySide6.QtWidgets import QDialogButtonBox

    for box in dialog.findChildren(QDialogButtonBox):
        for standard in (QDialogButtonBox.StandardButton.Ok, QDialogButtonBox.StandardButton.Save):
            button = box.button(standard)
            if button is not None:
                button.click()
                return
    raise AssertionError(f"{type(dialog).__name__} has no OK or Save button")
