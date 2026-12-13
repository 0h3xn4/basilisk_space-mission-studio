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

"""The network log is rotated at a fixed size (audit 2026-12 BLD-13): it
keeps the current log and one older generation, so a refusal that repeats
on every redraw cannot fill the disk."""

from spacemissionstudio import network


def test_the_log_is_rotated_when_it_is_full(monkeypatch):
    """At the limit, the log becomes ``network.log.1`` and a new log starts
    with the next line; an older ``.1`` is replaced, never a third file."""
    monkeypatch.setattr(network, "LOG_MAX_BYTES", 200)
    path = network.log_path()
    for i in range(30):
        network._log("refused", "web view", f"host{i:02d}.example")
    rotated = path.with_name("network.log.1")
    assert rotated.exists()
    assert sorted(p.name for p in path.parent.glob("network.log*")) == ["network.log", "network.log.1"]
    assert path.stat().st_size < 200 + 100 and rotated.stat().st_size < 200 + 100
    assert "host29.example" in path.read_text(encoding="utf-8")


def test_a_small_log_is_only_appended_to():
    """Below the limit nothing is renamed: every line stays in one file."""
    for i in range(3):
        network._log("permit", "space_weather", "celestrak.org")
    path = network.log_path()
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3
    assert not path.with_name("network.log.1").exists()
