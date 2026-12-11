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
"""Where the installers put the PDF editions of the documents, for
Help › PDF Documents (decision PDF-29).

The files are found, not written: the Windows setup puts them in the
``docs`` folder beside its bundled Python (``{app}\\docs``, and
``sys.prefix`` is ``{app}\\python``); the .deb puts them in
``/usr/share/doc/spacemissionstudio/pdf``. A source checkout or a wheel has
no such folder, so the command is off. No network, no Qt.
"""

from __future__ import annotations

import sys
from pathlib import Path

#: Where the .deb installs the PDF editions (``packaging/build_deb.sh``).
DEB_FOLDER = Path("/usr/share/doc/spacemissionstudio/pdf")
#: Why Help › PDF Documents is off when no folder is found.
NOT_INSTALLED = ("Off: this installation has no PDF documents. The .deb and the Windows setup carry them; "
                 "a source checkout has them in docs/pdf/.")


def _has_pdfs(folder: Path) -> bool:
    try:
        return folder.is_dir() and any(folder.glob("SMS-*.pdf"))
    except OSError:
        return False


def installed_folder(prefix: Path | None = None, deb_folder: Path | None = None) -> Path | None:
    """The folder of the installed PDF editions, or None. ``prefix`` and
    ``deb_folder`` are for tests (default: ``sys.prefix`` and
    :data:`DEB_FOLDER`)."""
    prefix = Path(sys.prefix) if prefix is None else prefix
    deb_folder = DEB_FOLDER if deb_folder is None else deb_folder
    return next((folder for folder in (prefix.parent / "docs", deb_folder) if _has_pdfs(folder)), None)
