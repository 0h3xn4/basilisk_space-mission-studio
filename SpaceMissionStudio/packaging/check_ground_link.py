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
"""Check the ground link of an installed app (decision GL-67): run with the
installed Python, outside the checkout::

    <installed python> -I packaging/check_ground_link.py

It runs the first minute of template 07 with the ground link and receives
the packets on a socket of this computer, as a ground tool does. The run
has a point mass for the Earth, no albedo and no drag. The packages leave
out the files for them (audit 2026-12 Q-02), and the check downloads
nothing. It exits with 0 when the extension of Basilisk loads, every
packet that the run reports arrives, and the results are those of a run
without the link.
"""

import socket
import struct
import sys
import threading
import time
from pathlib import Path

DURATION_DAYS = 60.0 / 86400.0  # [day]
WAIT_S = 60.0  # [s] for the run to open its port, and for a packet


def _free_port(host: str) -> int:
    with socket.socket() as found:
        found.bind((host, 0))
        return found.getsockname()[1]


def _receive(host: str, port: int, data: bytearray) -> None:
    """Connect to the run once it listens, and read until it closes."""
    end_s = time.monotonic() + WAIT_S
    while True:
        try:
            connection = socket.create_connection((host, port), timeout=WAIT_S)
            break
        except OSError:
            if time.monotonic() > end_s:
                return
            time.sleep(0.05)  # [s]
    with connection:
        while block := connection.recv(65536):
            data += block


def count_packets(data: bytes) -> int:
    """How many whole CCSDS space packets ``data`` is (CCSDS 133.0-B: bytes 4 and 5 hold the length less one)."""
    count = at = 0
    while at < len(data):
        if at + 6 > len(data):
            raise ValueError(f"{len(data) - at} bytes after the last whole packet")
        at += struct.unpack_from(">H", data, at + 4)[0] + 7
        count += 1
    if at != len(data):
        raise ValueError("the last packet is cut")
    return count


def use_packaged_data_only(scenario) -> None:
    """Switch off what needs a file that the packages leave out (Q-02)."""
    scenario.gravity.central_body_degree = 0  # the gravity field file
    scenario.gravity.albedo = False  # the albedo map
    for spacecraft in scenario.spacecraft:
        spacecraft.enable_drag = False  # the space weather


def main() -> int:
    from spacemissionstudio import api
    from spacemissionstudio.ground_link.extension import extension
    from spacemissionstudio.ground_link.session import ADDRESS, LinkSettings
    from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR

    if extension() is None:
        print("ERROR: the ground link's extension of Basilisk does not load", file=sys.stderr)
        return 1
    scenario = api.load(next(Path(TEMPLATES_DIR).glob("07_*.json")))
    scenario.sim_settings.duration_days = DURATION_DAYS
    use_packaged_data_only(scenario)
    alone = api.run(scenario)
    port, data = _free_port(ADDRESS), bytearray()
    tool = threading.Thread(target=_receive, args=(ADDRESS, port, data), daemon=True)
    tool.start()
    result = api.run(scenario, ground_link=LinkSettings(port))
    tool.join(WAIT_S)
    (report,) = result.ground_link
    received = count_packets(bytes(data))
    print(f"ground link: {report.packets_sent} packets sent, {report.packets_not_sent} not sent, {received} received")
    if tool.is_alive() or not received or received != report.packets_sent or report.packets_not_sent:
        print("ERROR: not every packet arrived", file=sys.stderr)
        return 1
    different = [name for name, series in alone.series.items()
                 if result.series[name].data.tobytes() != series.data.tobytes()]
    if different:
        print("ERROR: the link changed the results of", ", ".join(different), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
