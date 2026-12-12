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
"""Screenshots of Help › User Manual, for the help window's redesign
(``docs/ui/screens/help-redesign/``): chapter 2 (a table, lists and a
screenshot) at its top and at its screenshot, and a search, in both themes.
Offscreen::

    QT_QPA_PLATFORM=offscreen python scripts/capture_help_window.py OUT --prefix after

Each file is ``OUT/<prefix>_<theme>_<view>.png``.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

WINDOW_SIZE = (1280, 820)  # [px] a common laptop window
CHAPTER = "2-install-and-start-the-app"  # a table, lists and a screenshot
IMAGE_HEADING = "fetch-or-update-the-reference-data"  # the heading after the screenshot
SEARCH = "ground station"  # a search with results in several chapters


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--prefix", default="after")
    args = parser.parse_args(argv)
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from spacemissionstudio.gui.help_dialog import ManualDialog
    from spacemissionstudio.gui.theme import apply_theme

    def spin(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()

    args.out.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        apply_theme(app, theme)
        dialog = ManualDialog()
        dialog.resize(*WINDOW_SIZE)
        dialog.show()
        spin(0.8)  # [s]
        dialog.show_section(CHAPTER)
        if hasattr(dialog, "wait_for_images"):  # the redesigned window decodes screenshots in a worker
            dialog.wait_for_images()
        spin(0.8)  # [s]
        dialog.grab().save(str(args.out / f"{args.prefix}_{theme}_chapter.png"))
        dialog.show_section(IMAGE_HEADING)
        bar = dialog.browser.verticalScrollBar()
        bar.setValue(bar.value() - dialog.browser.viewport().height() + 120)  # [px] the screenshot above it
        spin(0.8)  # [s]
        dialog.grab().save(str(args.out / f"{args.prefix}_{theme}_image.png"))
        if hasattr(dialog, "search_field"):  # the redesigned window: a search across the manual
            dialog.search_field.setText(SEARCH)
            spin(0.8)  # [s]
            dialog.grab().save(str(args.out / f"{args.prefix}_{theme}_search.png"))
        dialog.close()
        dialog.deleteLater()
        spin(0.2)  # [s]
    print(f"saved the screenshots to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
