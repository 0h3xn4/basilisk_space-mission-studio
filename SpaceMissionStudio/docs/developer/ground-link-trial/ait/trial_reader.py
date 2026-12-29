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
"""A plugin of AIT's server for the trial: it decodes each packet with
AIT's own telemetry dictionary and writes the values to ``TRIAL_VALUES``,
one JSON object a line. It runs in AIT's environment (Python 3.11)."""

import json
import os

from ait.core import tlm
from ait.core.server.plugin import Plugin


class TrialReader(Plugin):
    def __init__(self, inputs, outputs, **kwargs):
        super().__init__(inputs, outputs, **kwargs)
        self.packets = {packet.uid: packet for packet in tlm.getDefaultDict().values()}
        self.out = open(os.environ["TRIAL_VALUES"], "w")  # noqa: SIM115 -- open as long as the server runs

    def process(self, input_data, topic=None, **kwargs):
        definition = self.packets[int(input_data[0])]
        packet = tlm.Packet(definition, data=bytearray(input_data[1]))
        values = {"packet": definition.name}
        for field in definition.fields:
            value = getattr(packet, field.name)
            values[field.name] = value if isinstance(value, (int, float)) else list(value)
        self.out.write(json.dumps(values) + "\n")
        self.out.flush()
