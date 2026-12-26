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

"""The application's style: Fusion, with what a style sheet cannot do.

Qt polishes each widget once as it is shown (again on a theme change);
:meth:`AppStyle.polish` then prepares the kinds that need more than the
style sheet:

- every :class:`QComboBox`: a readable, filterable list (theme/combo.py);
- every :class:`QDialog`: as tall as its wrapped text needs, so nothing
  is cut off (theme/dialogs.py);
- Qt's tooltip label: a long plain text wraps like a rich one
  (theme/tooltips.py).

and it gives a message box the theme's status icons (UI audit UI-48):
a confirmation (Qt's question box) shows the caution sign, the theme's
warning, never Qt's "?"; a warning the same sign; an error the critical
sign; a note the info sign. Each is a Lucide icon in its status token,
drawn at :data:`MESSAGE_ICON_PX`.

**No method here that Qt calls while it draws** (decision RESP-2):
``pixelMetric`` and ``styleHint`` are called hundreds of times for one
repaint, and each call of a Python override waits for Python's
interpreter lock, which a calculation in a worker thread holds. What
those two gave is in the style sheet instead (theme/qss.py): a combo box's
list below its field (``combobox-popup``) and the size of a message box's
icon (``icon-size``). Qt reads both without Python.

Set by :func:`theme.apply_theme`; the style sheet goes on top of it.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QProxyStyle, QStyle

from . import combo, dialogs, tooltips
from .icons import icon
from .typography import MESSAGE_ICON_PX  # noqa: F401 -- the size the icons are drawn at, set in the style sheet

# A message box's icon: (Lucide name, token). A confirmation names what it does and its
# consequence (docs/DESIGN.md, "Messages"): it is a caution, not a question mark.
MESSAGE_ICONS = {
    QStyle.StandardPixmap.SP_MessageBoxQuestion: ("triangle-alert", "status.caution"),
    QStyle.StandardPixmap.SP_MessageBoxWarning: ("triangle-alert", "status.caution"),
    QStyle.StandardPixmap.SP_MessageBoxCritical: ("octagon-alert", "status.critical"),
    QStyle.StandardPixmap.SP_MessageBoxInformation: ("info", "text.secondary"),
}


class AppStyle(QProxyStyle):
    """Fusion, with every combo box and dialog prepared (module docstring)."""

    def __init__(self) -> None:
        super().__init__("Fusion")

    def polish(self, arg):  # Qt's overloads: QWidget, QPalette or QApplication
        result = super().polish(arg)
        if isinstance(arg, QComboBox):
            combo.prepare(arg)
        elif isinstance(arg, QDialog):
            dialogs.prepare(arg)
        elif isinstance(arg, QLabel):
            tooltips.prepare(arg)
        return result

    def standardIcon(self, standard_icon, option=None, widget=None):  # noqa: N802 -- Qt's name
        named = MESSAGE_ICONS.get(standard_icon)
        if named is not None:
            return icon(*named)
        return super().standardIcon(standard_icon, option, widget)
