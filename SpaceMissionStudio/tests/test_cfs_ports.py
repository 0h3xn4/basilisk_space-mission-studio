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
"""What the app says about a port of cFS that it cannot take (end-to-end
test 2027-01, E2E-30): a port that another program has, and one that the
system refuses, are not the same."""

import errno
import socket

from spacemissionstudio.cfs import control


def test_a_port_with_a_program_and_one_without():
    """A port is used while a socket has it, and free after that."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as program:
        program.bind((control.ADDRESS, 0))
        port = program.getsockname()[1]
        assert control.port_state(port) == "used"
        assert "Another tool may have taken its telemetry" in control._silence(port, 2234)
    assert control.port_state(port) == "free"
    assert control._silence(port, 2234).startswith("cFS does not answer")


def test_a_refused_port_is_not_called_used(monkeypatch):
    """Windows refuses the ports that it keeps for itself (error 10013, a PermissionError in Python)."""

    class Refusing(socket.socket):
        def bind(self, address):
            raise OSError(errno.EACCES, "refused")

    monkeypatch.setattr(control.socket, "socket", Refusing)
    assert control.port_state(1234) == "refused"
    text = control._silence(1234, 2234)
    assert "the system refuses this port" in text and "Another tool" not in text and "cFS runs" not in text
