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
"""Every test in ``tests/gui`` collects garbage on the GUI thread only, as
the app does (``gui.background_threads``, SRelD K-44, decision K44-14),
whether its file is marked ``requires_gui`` or not.

This file has no ``requires_gui`` mark on purpose: 24 GUI test files had
none, so the automatic collection stayed on in them, and a worker thread
that passed the threshold freed widgets that earlier tests had dropped
while the GUI thread used them (the Generate dialog's preview worker,
Windows nightly job 155003185785: an access violation, "Garbage-collecting")."""

import gc
import threading
from pathlib import Path

import pytest

from spacemissionstudio.gui import background_threads
from spacemissionstudio.gui.thermal_generate_dialog import GenerateThermalDialog
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(scope="module")
def automatic_when_the_file_started():
    """Whether the automatic collection was on when pytest made this file's
    shared fixtures, before the fixtures of its first test."""
    return gc.isenabled()


def test_a_files_shared_window_is_made_with_the_collection_off(automatic_when_the_file_started):
    """K44-17: a shared main window started its data panel's worker while the
    automatic collection was still on, and that worker freed another test's
    widget (Windows CI, ``test_shell_reachability.py``)."""
    assert not automatic_when_the_file_started


def test_a_test_without_the_mark_collects_on_the_gui_thread_only():
    """This file has no ``requires_gui`` mark: the automatic collection is
    off all the same, and the collector runs on the GUI thread."""
    assert background_threads.is_installed() and not gc.isenabled()


def test_the_generate_dialogs_preview_worker_never_collects(qtbot):
    """The preview of template 33 (about 2500 elements, many small
    objects) is made in a worker; with a low threshold the automatic
    collection would run there hundreds of times. Every collection is on
    the GUI thread."""
    threads = []

    def seen(phase, _info):
        if phase == "start":
            threads.append(threading.current_thread() is threading.main_thread())

    thresholds = gc.get_threshold()
    gc.set_threshold(100, 2, 2)  # [-] objects, collections: a collection is due every few hundred allocations
    gc.callbacks.append(seen)
    try:
        spacecraft = load_scenario(next(_TEMPLATES.glob("33_*.json"))).spacecraft[0]
        dialog = GenerateThermalDialog(spacecraft)
        qtbot.addWidget(dialog)
        qtbot.waitUntil(lambda: dialog.generate_button.isEnabled() and not dialog.busy(), timeout=60000)
    finally:
        gc.callbacks.remove(seen)
        gc.set_threshold(*thresholds)
    assert dialog.generated is not None and dialog.generated.mesh is not None
    assert threads and all(threads), f"{threads.count(False)} of {len(threads)} collections in a worker"
