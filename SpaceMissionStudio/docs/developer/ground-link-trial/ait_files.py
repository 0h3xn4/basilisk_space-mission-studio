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
"""What an AIT writer would write (README.md, "The result for AIT"): the
telemetry dictionary, the limits and the server's configuration, from the
trial's description. It imports no code of AIT."""

from __future__ import annotations

from pathlib import Path

from description import STATE_APID, STATE_FIELDS, Description

from spacemissionstudio.fsw_export.packets import SCALARS

_TYPES = {("float", 64): "MSB_D64", ("float", 32): "MSB_F32"}
_HEADER = (("TIME_CODE_PREAMBLE", "U8", 1, 1), ("PACKET_TIME_S", "MSB_U32", 4, 1), ("PACKET_TIME_FRACTION", "U8", 1, 3),
           ("SIMULATION_TIME", "MSB_U64", 8, 1), ("written", "U8", 1, 1))


def _type(sort: str, bits: int) -> str:
    """AIT's name of a big-endian number."""
    if sort == "float":
        return _TYPES[sort, bits]
    return ("U" if sort == "unsigned" else "I") + "8" if bits == 8 else f"MSB_{'U' if sort == 'unsigned' else 'I'}{bits}"


def write(description: Description, folder: Path, port: int) -> None:
    """``tlm.yaml``, ``limits.yaml`` and ``config.yaml``."""
    packets = [(p.apid, p.port.name, [(f.name, _type(SCALARS[f.kind][2], SCALARS[f.kind][1]), SCALARS[f.kind][1] // 8,
                                       f.count) for f in p.fields]) for p in description.packets]
    packets.append((STATE_APID, "SPACECRAFT_STATE", [(name, "MSB_D64", 8, count) for name, count, *_ in STATE_FIELDS]))
    telemetry, handler, limits = [], [], []
    for apid, name, fields in packets:
        telemetry += ["- !Packet", f"  name: {name}", "  fields:"]
        at = 0
        for field, kind, octets, count in [*_HEADER, *fields]:
            end = at + octets * count - 1
            telemetry += ["  - !Field", f"    name: {field}", f"    bytes: {at if at == end else [at, end]}",
                          f"    type: {kind if count == 1 else f'{kind}[{count}]'}"]
            at = end + 1
        handler.append(f"                        '{apid:011b}': {name}")
        if description.wheel_limit_rad_s and name.endswith("rwSpeedOutMsg"):
            largest = description.wheel_limit_rad_s
            limits = ["- !Limit", f"  source: {name}.wheelSpeeds", "  units: rad/s",
                      f"  lower: {{error: {-largest!r}, warn: {-0.9 * largest!r}}}",
                      f"  upper: {{error: {largest!r}, warn: {0.9 * largest!r}}}"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tlm.yaml").write_text("\n".join(telemetry) + "\n")
    (folder / "limits.yaml").write_text("\n".join(limits or ["[]"]) + "\n")
    (folder / "config.yaml").write_text(f"""default:
    tlmdict:
        filename: tlm.yaml
    limits:
        filename: limits.yaml
    server:
        inbound-streams:
            - stream:
                name: sms
                input:
                    - {port}
                handlers:
                    - name: ait.core.server.handlers.CCSDSPacketHandler
                      packet_types:
{chr(10).join(handler)}
        plugins:
            - plugin:
                name: trial_reader.TrialReader
                inputs:
                    - sms
""")
