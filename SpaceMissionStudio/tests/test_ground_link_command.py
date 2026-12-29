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

"""The ground link's command, API and settings without its part in C++: the
files for the ground tool, and what a run says when it cannot send."""

from __future__ import annotations

from pathlib import Path

import pytest

from spacemissionstudio import api, cli
from spacemissionstudio.ground_link import extension
from spacemissionstudio.ground_link.model import Limits
from spacemissionstudio.ground_link.files import limit_words
from spacemissionstudio.ground_link.session import GroundLinkError, LinkSettings, settings_from
from spacemissionstudio.ground_link.xtce import xtce

_TEMPLATES = Path(cli.__file__).resolve().parent / "scenarios" / "templates"


@pytest.fixture(scope="module")
def crosslinks():
    return next(_TEMPLATES.glob("49_*.json"))


def test_the_files_are_those_of_the_run(crosslinks, tmp_path, capsys):
    """A folder for each spacecraft; the page of text has the address that the run will have."""
    out = tmp_path / "files"
    assert cli.main(["ground-link", "files", str(crosslinks), "--out", str(out), "--ground-link", "udp:4000"]) == 0
    printed = capsys.readouterr().out
    described = api.ground_link_description(api.load(crosslinks), crosslinks.parent)
    assert len(described) == 3
    for index, description in enumerate(described):
        folder = out / description.spacecraft
        assert (folder / "ground_link.xtce.xml").read_text(encoding="utf-8") == xtce(description)
        text = (folder / "ground_link.txt").read_text(encoding="utf-8")
        assert f"UDP. The run sends to 127.0.0.1, port {4000 + index}." in text
        assert f"Description {description.identifier:08X}." in text
        assert all(f"0x{packet.apid:03X}  {packet.name}, " in text for packet in description.packets)
        assert str(folder / "ground_link.xtce.xml") in printed
    written = api.ground_link_files(api.load(crosslinks), tmp_path / "api", base_dir=crosslinks.parent)
    assert len(written) == 6
    assert "TCP. The run listens on 127.0.0.1, port 10016." in written[3].read_text(encoding="utf-8")


def test_the_packets_are_listed(capsys):
    """Each packet with its values and their limits, the events included."""
    assert cli.main(["ground-link", "describe", str(next(_TEMPLATES.glob("07_*.json")))]) == 0
    printed = capsys.readouterr().out
    assert "0x201  WHEELS, every 1 s: " in printed and "  WHEELS__speed_0 " in printed and "critical below -" in printed
    assert "0x301  EVENT, when there is one: " in printed


def test_limits_in_words():
    """A side without a limit is not named."""
    assert limit_words(Limits("the wheel", critical=(None, 3.0), warning=(-1.0, 2.0))) == (
        "warning below -1 or above 2, critical above 3 (the wheel)")


@pytest.mark.parametrize("text", ["10015", "tcp", "tcp:", "tcp:x", "serial:1", "tcp:0", "udp:65536", "tcp:1:2", "udp:1:2:3"])
def test_a_wrong_address_is_refused(text, capsys):
    """By the settings, and by the command before it reads the scenario."""
    with pytest.raises(ValueError):
        settings_from(text)
    with pytest.raises(SystemExit):
        cli.main(["run", "scenario.json", "--out-dir", "out", "--ground-link", text])
    assert "argument --ground-link" in capsys.readouterr().err


def test_an_address_is_read():
    """The transport and the port; times below 0 are refused."""
    assert settings_from("tcp:10015") == LinkSettings()
    assert settings_from("udp:4000") == LinkSettings(4000, "udp")
    assert settings_from("udp:4000:4100") == LinkSettings(4000, "udp", command_port=4100)
    for wrong in ({"interval_s": -1.0}, {"wait_s": float("nan")}, {"port": None}, {"command_port": 0},
                  {"commands": True, "transport": "udp"}, {"commands": True, "repeat": (("sat-1", ""),)}):
        with pytest.raises(ValueError):
            LinkSettings(**wrong)


def test_an_installation_without_the_part_in_cpp_says_so(monkeypatch, tmp_path, capsys):
    """The run does not start without its link: nobody would see that the packets are missing."""
    monkeypatch.setattr(extension, "extension", lambda: None)
    path = next(_TEMPLATES.glob("07_*.json"))
    with pytest.raises(GroundLinkError, match="has no ground link"):
        api.run(api.load(path), ground_link=LinkSettings())
    assert cli.main(["run", str(path), "--out-dir", str(tmp_path / "out"), "--ground-link", "tcp:10015"]) == 3
    assert "has no ground link" in capsys.readouterr().err
