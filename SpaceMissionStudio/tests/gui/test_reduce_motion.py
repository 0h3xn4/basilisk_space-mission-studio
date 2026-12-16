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
"""Reduce motion follows the system and stills busy bars (audit 2026-12
VC-14, docs/DECISIONS.md "Visual comfort and layout")."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.requires_gui


def test_reduce_motion_follows_the_system_until_the_user_sets_it(monkeypatch):
    """Unset, Reduce motion is the system's setting; once the user sets it,
    theirs."""
    from spacemissionstudio.gui.theme import apply

    monkeypatch.setattr(apply, "system_reduces_motion", lambda: True)
    assert apply.reduce_motion()
    apply.set_reduce_motion(False)
    assert not apply.reduce_motion()
    apply.set_reduce_motion(True)
    assert apply.reduce_motion()


@pytest.mark.parametrize(("output", "reduced"), [("false\n", True), ("true\n", False)])
def test_gnomes_enable_animations_is_read(monkeypatch, output, reduced):
    """On Linux the GNOME setting ``enable-animations`` is read with
    gsettings: false means reduce motion."""
    from spacemissionstudio.gui.theme import apply

    calls = []

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs.get("timeout")
        return subprocess.CompletedProcess(command, 0, stdout=output, stderr="")

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/gsettings")
    monkeypatch.setattr(subprocess, "run", run)
    assert apply._read_system_motion() is reduced
    assert calls == [["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"]]


def test_no_settings_tool_means_animations_on(monkeypatch):
    """Where the system cannot tell, motion is not reduced."""
    from spacemissionstudio.gui.theme import apply

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert apply._read_system_motion() is False


def test_busy_bars_stand_still_with_reduce_motion(qtbot):
    """VC-14: the run's busy bar and the startup fetch's bar kept moving
    with Reduce motion on. With it on, a bar that does not know how long
    it takes is hidden (the words beside it say what runs); a run's bar
    shows once the run reports how far it is."""
    from spacemissionstudio.gui.app_shell import RunProgressStrip
    from spacemissionstudio.gui.startup_fetch_dialog import ReferenceDataCard
    from spacemissionstudio.gui.theme import set_reduce_motion

    set_reduce_motion(True)
    strip = RunProgressStrip()
    qtbot.addWidget(strip)
    strip.start("Running")
    assert strip.bar.isHidden() and not strip.time_label.isHidden()
    strip.set_fraction(0.25)
    assert not strip.bar.isHidden() and strip.bar.value() == 25
    card = ReferenceDataCard()
    qtbot.addWidget(card)
    card._show_running(True)
    assert card.progress.isHidden() and not card.progress_label.isHidden()
    set_reduce_motion(False)
    strip.start("Running")
    assert not strip.bar.isHidden()
    card._show_running(True)
    assert not card.progress.isHidden()
