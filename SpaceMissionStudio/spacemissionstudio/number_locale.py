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
"""The decimal sign that compiled code uses: always a point.

On Linux, Qt takes over the desktop's language when the app starts
(``setlocale(LC_ALL, "")``). In German, French and many other languages
the C library then reads and writes "0,5", and ``atof("0.5")`` is 0.
Basilisk and SPICE are compiled code that read "0.5" from files and write
epochs, so no scenario could run (end-to-end test 2027-01, E2E-28). Qt's
documentation gives the remedy: set ``LC_NUMERIC`` back to "C". Python
and the app's own number fields do not use it.
"""

from __future__ import annotations

import locale
import logging

logger = logging.getLogger(__name__)


def use_decimal_point() -> bool:
    """Make the C library of this process read and write a decimal point;
    returns whether that was a change. Called when the app has started and
    before each simulation is built, as a library can set it again (GTK
    does for its file dialogs)."""
    if locale.localeconv()["decimal_point"] == ".":
        return False
    previous = locale.setlocale(locale.LC_NUMERIC)
    locale.setlocale(locale.LC_NUMERIC, "C")
    logger.debug("LC_NUMERIC was %s, which has a decimal comma; now C", previous)
    return True
