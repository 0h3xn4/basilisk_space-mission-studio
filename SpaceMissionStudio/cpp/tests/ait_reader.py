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

"""A plugin of AIT's server for the tests: it decodes each packet with the
dictionary that the app's writer made, checks the limits, and writes the
values to ``SMS_AIT_VALUES``, one JSON object a line. It runs in AIT's own
environment, not in that of the app."""

import json
import os

from ait.core import limits, tlm
from ait.core.server.plugin import Plugin


class Reader(Plugin):
    def __init__(self, inputs, outputs, **kwargs):
        super().__init__(inputs, outputs, **kwargs)
        self.packets = {packet.uid: packet for packet in tlm.getDefaultDict().values()}
        self.limits = limits.getDefaultDict()
        self.out = open(os.environ["SMS_AIT_VALUES"], "w", encoding="utf-8")  # noqa: SIM115 -- open as long as the server

    def process(self, input_data, topic=None, **kwargs):
        definition = self.packets[int(input_data[0])]
        packet = tlm.Packet(definition, data=bytearray(input_data[1]))
        values, alarms = {}, []
        for field in definition.fields:
            value = getattr(packet, field.name)
            values[field.name] = value if isinstance(value, (int, float, str)) else list(value)
            limit = self.limits.get(f"{definition.name}.{field.name}")
            if limit is not None and (limit.error(value) or limit.warn(value)):
                alarms.append(field.name)
        self.out.write(json.dumps({"packet": definition.name, "values": values, "alarms": alarms}) + "\n")
        self.out.flush()
