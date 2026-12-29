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

"""A configuration folder for Yamcs, tested with version 5.14.3.

The user starts Yamcs with the folder and makes one instance for each run,
from the template of the spacecraft. An instance is what Yamcs itself has for
runs whose times overlap: each one has its own archive.

``speed: 0`` keeps the clock of an instance at its last packet. The
time in a packet is a CCSDS unsegmented time code from the TAI epoch, so
nothing here depends on the start of the scenario.
"""

from __future__ import annotations

import json

from .interface import GroundToolWriter, RunLinks, SpacecraftLink

HTTP_PORT = 8090  # the one that the documentation of Yamcs uses

_SERVER = """# The Yamcs server, for this computer only. No instance is defined here:
# each run gets its own, from a template in the folder instance-templates.
services:
  - class: org.yamcs.http.HttpServer
    args:
      address: 127.0.0.1
      port: {port}
dataDir: {data}
"""
# As in the sample file of the Yamcs package: alarms on, for the limits of the values.
_PROCESSOR = """realtime:
  services:
    - class: org.yamcs.StreamTmPacketProvider
    - class: org.yamcs.StreamTcCommandReleaser
    - class: org.yamcs.tctm.StreamParameterProvider
    - class: org.yamcs.algorithms.AlgorithmManager
    - class: org.yamcs.parameter.LocalParameterManager
  config:
    subscribeAll: true
    generateEvents: true
    alarm:
      parameterCheck: true
      parameterServer: enabled
    parameterCache:
      enabled: true
      cacheAll: true
Archive:
  services:
    - class: org.yamcs.tctm.ReplayService
ParameterArchive:
  services:
    - class: org.yamcs.tctm.ReplayService
  config:
    generateEvents: false
ArchiveRetrieval:
  services:
    - class: org.yamcs.tctm.ReplayService
  config:
    generateEvents: false
"""
_TCP_LINK = """  # The run listens, Yamcs connects. One connection carries both ways.
  - name: run
    class: org.yamcs.tctm.TcpTcTmDataLink
    host: {address}
    port: {port}
    tmStream: tm_realtime
    tcStream: tc_realtime
    packetInputStreamClassName: org.yamcs.tctm.CcsdsPacketInputStream
    commandPostprocessorClassName: org.yamcs.tctm.IssCommandPostprocessor
"""
_UDP_COMMAND_LINK = """  - name: run-commands
    class: org.yamcs.tctm.UdpTcDataLink
    host: {address}
    port: {command_port}
    stream: tc_realtime
    commandPostprocessorClassName: org.yamcs.tctm.IssCommandPostprocessor
"""
_UDP_LINK = """  - name: run
    class: org.yamcs.tctm.UdpTmDataLink
    stream: tm_realtime
    port: {port}
"""
_INSTANCE = """# One instance for one run, with its own archive.
services:
  - class: org.yamcs.archive.XtceTmRecorder
  - class: org.yamcs.archive.ReplayServer
  - class: org.yamcs.archive.ParameterRecorder
  - class: org.yamcs.archive.AlarmRecorder
  - class: org.yamcs.archive.EventRecorder
  - class: org.yamcs.archive.CommandHistoryRecorder
  - class: org.yamcs.parameterarchive.ParameterArchive
    args:
      realtimeFiller:
        enabled: true
  - class: org.yamcs.ProcessorCreatorService
    args:
      name: realtime
      type: realtime

# The packets set the clock: with speed 0 it stays at the last packet.
timeService:
  class: org.yamcs.time.SimulationTimeService
  args:
    speed: 0

dataLinks:
{links}    updateSimulationTime: true
    packetPreprocessorClassName: org.yamcs.tctm.GenericPacketPreprocessor
    packetPreprocessorArgs:
      timestampOffset: 6
      seqCountOffset: 0
      timeEncoding:
        type: CUC
        epoch: TAI

mdb:
  - type: xtce
    args:
      file: {mdb}

streamConfig:
  tm:
    - name: tm_realtime
      processor: realtime
  cmdHist: [cmdhist_realtime]
  event: [events_realtime]
  param: [pp_realtime, sys_param]
  parameterAlarm: [alarms_realtime]
  tc:
    - name: tc_realtime
      processor: realtime
"""


def template_name(craft: SpacecraftLink) -> str:
    return f"sms-{craft.name}"


def write(run: RunLinks) -> dict[str, str]:
    """The folder that ``yamcsd --etc-dir`` takes. Yamcs works in the folder
    of its own package, so the paths in the files are full ones."""
    found = {"yamcs.yaml": _SERVER.format(port=HTTP_PORT, data=_quoted((run.folder / "yamcs-data").as_posix())),
             "processor.yaml": _PROCESSOR}
    for craft in run.spacecraft:
        mdb, template = f"mdb/{craft.name}.xtce.xml", f"instance-templates/{template_name(craft)}"
        found[mdb] = craft.xtce
        found[f"{template}/meta.yaml"] = f"description: {_quoted(f'A run of {run.scenario}, {craft.description.spacecraft}')}\n"
        found[f"{template}/template.yaml"] = _INSTANCE.format(
            links=_links(run, craft), mdb=_quoted((run.folder / mdb).as_posix()))
    return found


def _links(run: RunLinks, craft: SpacecraftLink) -> str:
    """The data links; the telemetry is the last one, as the packets' format follows it."""
    if run.transport == "tcp":
        return _TCP_LINK.format(address=run.address, port=craft.port)
    commands = "" if craft.command_port is None else _UDP_COMMAND_LINK.format(address=run.address,
                                                                               command_port=craft.command_port)
    return commands + _UDP_LINK.format(port=craft.port)


def _quoted(text: str) -> str:
    """A text in YAML (a JSON text is one)."""
    return json.dumps(text, ensure_ascii=False)


def next_steps(run: RunLinks) -> str:
    names = " and ".join(template_name(craft) for craft in run.spacecraft)
    return "\n".join((
        "1. Start Yamcs with this folder, from the folder of its package:",
        f'   Linux:    bin/yamcsd --etc-dir "{run.folder}"',
        f'   Windows:  java -cp "lib/*" org.yamcs.YamcsServer --etc-dir "{run.folder}"',
        f"2. Open http://127.0.0.1:{HTTP_PORT} in a browser on this computer.",
        f"3. Choose Create instance and the template {names}. Give the instance a name, one for each run.",
        "4. Start the run with the ground link on. Yamcs shows its packets, parameters, alarms and events.",
        "5. Stop the instance before the next run, and make a new one for it: else both take the same port."))


WRITER = GroundToolWriter("yamcs", "Yamcs", ("tcp", "udp"), True, write, next_steps)
