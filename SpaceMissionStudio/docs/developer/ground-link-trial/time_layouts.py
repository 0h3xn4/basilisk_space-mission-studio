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
"""Compares four layouts of the packet time in Yamcs and in a second
reader (README.md, "The time layouts").

Usage::

    python time_layouts.py --yamcs ~/yamcs-5.14.3 --work /tmp/ground-link

It needs ``space-packet-parser==6.2.0`` in the environment. Each layout
gets one run across the last leap second and one in 2030; the table gives
the largest error of the time that each reader finds.
"""

from __future__ import annotations

import argparse
import json
import socket
import struct
import time
from datetime import datetime, timedelta, UTC
from pathlib import Path

import space_packet_parser as spp
from trial_yamcs import Yamcs

TAI_EPOCH = datetime(1958, 1, 1, tzinfo=UTC)
LEAP = datetime(2017, 1, 1, tzinfo=UTC)  # the last leap second is just before
NS = 10**9
DAY = 86400 * NS
# Yamcs spreads a leap second over a day in the times of its API, so the first run's packets keep a day away from it.
RUNS = {"across the leap second": (datetime(2016, 12, 30, tzinfo=UTC), (0, 1_250_000_000, 4 * DAY, 4 * DAY + 123_456)),
        "in 2030": (datetime(2030, 1, 1, tzinfo=UTC), (0, 1_000_000, 123_456_789, 4320 * NS, 4320_999_999_999))}


def tai_ns(utc: datetime) -> int:
    """[ns] of TAI since 1958 at ``utc`` (2015-07 or later, no leap second itself)."""
    return ((utc - TAI_EPOCH) // timedelta(microseconds=1)) * 1000 + (37 if utc >= LEAP else 36) * NS


def utc_ns(tai: int) -> int:
    """[ns] of UTC since 1958, without leap seconds, at ``tai``; none of the runs has a packet in the leap second."""
    return tai - (37 if tai >= tai_ns(LEAP) else 36) * NS


def cuc(tai: int, octets: int) -> bytes:
    """Four octets of seconds and ``octets`` of the fraction, to the nearest."""
    scale = 1 << 8 * octets
    return ((tai * scale + NS // 2) // NS).to_bytes(4 + octets, "big")


def cds(tai: int) -> bytes:
    """Day of 1958 (UTC), millisecond of the day, picosecond of the millisecond."""
    day, rest = divmod(utc_ns(tai), 86400 * NS)
    ms, ns = divmod(rest, 10**6)
    return struct.pack(">HII", day, ms, ns * 1000)


def _absolute(name: str, bits: int, scale: str, epoch: str) -> str:
    return (f'<AbsoluteTimeParameterType name="{name}"><Encoding units="seconds" scale="{scale}">'
            f'<IntegerDataEncoding sizeInBits="{bits}" encoding="unsigned"/></Encoding>'
            f"<ReferenceTime>{epoch}</ReferenceTime></AbsoluteTimeParameterType>")


# name: (the bytes after the primary header, the parameters in their order with the absolute time as TIME, the
# variables of the Yamcs template). ``{epoch}`` is the start of the scenario.
LAYOUTS = {
    "today: 64-bit ns from the start": (
        lambda start, t: struct.pack(">Q", t),
        [("TIME", _absolute("TIME_t", 64, "1.0E-9", "<Epoch>{epoch}</Epoch>"))],
        ({"epoch": "{epoch}"}, {"epoch": "{epoch}", "leap": "yes"})),
    "CUC, 4 + 4 octets, P-field 9F04": (
        lambda start, t: b"\x9f\x04" + cuc(tai_ns(start) + t, 4),
        [("P_FIELD", '<IntegerParameterType name="P_FIELD_t" signed="false"><UnitSet/>'
                     '<IntegerDataEncoding sizeInBits="16" encoding="unsigned"/></IntegerParameterType>'),
         ("TIME", _absolute("TIME_t", 64, "2.3283064365386963E-10", "<Epoch>TAI</Epoch>"))],
        ({},)),
    "CUC, 4 + 3 octets, P-field 1F": (
        lambda start, t: b"\x1f" + cuc(tai_ns(start) + t, 3),
        [("P_FIELD", '<IntegerParameterType name="P_FIELD_t" signed="false"><UnitSet/>'
                     '<IntegerDataEncoding sizeInBits="8" encoding="unsigned"/></IntegerParameterType>'),
         ("TIME", _absolute("TIME_t", 56, "5.9604644775390625E-8", "<Epoch>TAI</Epoch>"))],
        ({},)),
    "CDS, 16-bit day, ps, P-field 42": (
        lambda start, t: b"\x42" + cds(tai_ns(start) + t),
        [("P_FIELD", '<IntegerParameterType name="P_FIELD_t" signed="false"><UnitSet/>'
                     '<IntegerDataEncoding sizeInBits="8" encoding="unsigned"/></IntegerParameterType>'),
         ("DAY", _absolute("DAY_t", 16, "86400", "<Epoch>1958-01-01T00:00:00</Epoch>")),
         ("TIME", _absolute("TIME_t", 32, "0.001", '<OffsetFrom parameterRef="DAY"/>')),
         ("PICOSECOND", '<IntegerParameterType name="PICOSECOND_t" signed="false"><UnitSet/>'
                        '<IntegerDataEncoding sizeInBits="32" encoding="unsigned"/></IntegerParameterType>')],
        ({"cds": "yes"},)),
}
HEADER = (("CCSDS_VERSION", 3), ("CCSDS_TYPE", 1), ("CCSDS_SECONDARY_HEADER_FLAG", 1), ("CCSDS_APID", 11),
          ("CCSDS_SEQUENCE_FLAGS", 2), ("CCSDS_SEQUENCE_COUNT", 14), ("CCSDS_DATA_LENGTH", 16))


def xtce(fields) -> str:
    """The header, the time parameters, and SIMULATION_TIME as a 64-bit count of ns."""
    integer = ('<IntegerParameterType name="u{0}" signed="false"><UnitSet/><IntegerDataEncoding sizeInBits="{0}" '
               'encoding="unsigned"/></IntegerParameterType>')
    types = "".join(integer.format(b) for b in sorted({b for _, b in HEADER} | {64})) + "".join(t for _, t in fields)
    names = [(n, f"u{b}") for n, b in HEADER] + [(n, f"{n}_t") for n, _ in fields] + [("SIMULATION_TIME", "u64")]
    parameters = "".join(f'<Parameter name="{n}" parameterTypeRef="{t}"/>' for n, t in names)
    entries = "".join(f'<ParameterRefEntry parameterRef="{n}"/>' for n, _ in names)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<SpaceSystem xmlns="http://www.omg.org/spec/XTCE/20180204" name="trial">'
            f"<TelemetryMetaData><ParameterTypeSet>{types}</ParameterTypeSet><ParameterSet>{parameters}</ParameterSet>"
            f'<ContainerSet><SequenceContainer name="CCSDSPacket"><EntryList>{entries}</EntryList></SequenceContainer>'
            "</ContainerSet></TelemetryMetaData></SpaceSystem>\n")


def packet(data: bytes, count: int) -> bytes:
    return struct.pack(">HHH", 0x0900, 0xC000 | count, len(data) - 1) + data


def _since_1958(text: str) -> int:
    """[ns] of UTC since 1958 of a Yamcs time."""
    return ((datetime.fromisoformat(text) - TAI_EPOCH) // timedelta(microseconds=1)) * 1000


def _second_reader(path: Path, data: list[bytes], start: datetime) -> list[float]:
    """The absolute time that a program finds with the XTCE file alone:
    the reader's seconds, from the epoch that the file names [ns]."""
    definition = spp.load_xtce(str(path))
    found = []
    for one in data:
        read = definition.parse_bytes(one)
        offset = read["TIME"] * NS
        name = definition.parameter_types["TIME_t"].epoch
        if name == "TAI":
            found.append(utc_ns(round(offset)))
        elif name is None:  # CDS: from the day
            found.append(round(read["DAY"] * NS + offset) + read["PICOSECOND"] / 1000)
        else:
            found.append(utc_ns(tai_ns(start) + round(offset)))
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--yamcs", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    results = []
    with Yamcs(args.yamcs, args.work) as yamcs:
        for index, (layout, (encode, fields, options)) in enumerate(LAYOUTS.items()):
            for number, (label, (start, times)) in enumerate(RUNS.items()):
                epoch = start.strftime("%Y-%m-%dT%H:%M:%SZ")
                for variant, chosen in enumerate(options):
                    name = f"layout-{index}-{number}-{variant}"
                    path = args.work / f"{name}.xml"
                    path.write_text(xtce(fields).replace("{epoch}", epoch))
                    data = [packet(encode(start, t) + struct.pack(">Q", t), k) for k, t in enumerate(times)]
                    truth = [utc_ns(tai_ns(start) + t) for t in times]
                    yamcs.new_run(name, path, **{k: v.replace("{epoch}", epoch) for k, v in chosen.items()})
                    for one in data:
                        out.sendto(one, ("127.0.0.1", 10015))
                        time.sleep(0.02)
                    yamcs.wait_for_packets(name, len(data))
                    got = [_since_1958(p["generationTime"]) for p in yamcs.packets(name)]
                    parameter = [v and _since_1958(str(v)) for _, v in yamcs.history(name, "/trial/TIME", source="replay")]
                    second = _second_reader(path, data, start)
                    yamcs.end_run(name)

                    def worst(values, truth=truth):
                        if None in values:
                            return None  # not decoded
                        return max((a - b for a, b in zip(values, truth, strict=True)), key=abs) / 1e6  # [ms]

                    results.append({"layout": layout, "run": label, "variables": sorted(chosen), "time_octets": len(data[0]) - 14,
                                    "yamcs_packet_time_ms": worst(got), "yamcs_xtce_time_ms": worst(parameter),
                                    "second_reader_ms": worst(second)})
                    print(json.dumps(results[-1]))
    (args.work / "time_layouts.json").write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
