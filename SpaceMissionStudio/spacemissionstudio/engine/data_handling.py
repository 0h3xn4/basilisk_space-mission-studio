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

r"""
Onboard data generation, storage and downlink for one spacecraft
(``schema.scenario.DataHandlingConfig``).

The chain is Basilisk's own, wired as ``examples/scenarioGroundDownlink.py``
wires it:

* one ``simpleInstrument`` per instrument, at its constant data rate;
* one ``partitionedStorageUnit``, a partition per instrument, holding at
  most ``storage_capacity_gbit``; a step of an instrument's data that
  would not fit is refused whole, so a full memory loses data;
* one ``spaceToGroundTransmitter`` at ``rf_link.data_rate_bps``, which
  empties the fullest partition while any of its access messages says
  there is access, in packets of ``data_handling.packet_size_bits``
  (1 Mbit, the example's size, unless a project configuration sets it).

Two modules of this tool sit around it (in C++, ``cpp/step_modules``,
where the installation has them):

* :class:`_DownlinkGate` re-publishes each ground station's real
  ``groundLocation`` access message to the transmitter, with ``hasAccess``
  cleared unless the link closes: the Eb/N0 margin
  (``engine.link_budget``) for the real slant range and the antenna's gain
  toward the station must be at least ``link.required_margin_db`` (0 dB
  unless a project configuration sets it). That gain comes from the
  simulated attitude: the angle between ``rf_link.antenna_boresight_b``
  and the line of sight to the station, through ``rf_link.antenna_pattern``
  (a patch antenna's cos^n, or a datasheet table). Basilisk's own antenna
  model (``simpleAntenna``) is not used: it refuses directivities below
  9 dB, so it cannot represent the patch antennas most small satellites
  fly.
* :class:`_DataLedger` follows the storage unit step by step and counts
  what was generated, refused (lost) and downlinked, repeating the storage
  unit's own rule: instrument data is added in the order the instruments
  were attached, each step's amount ``round(rate * dt)`` only if it fits,
  then the transmitter removes data, never below zero. It also switches
  the transmitter's power draw.

All of them run at the task's default priority, so in the order they are
added -- after the spacecraft and ground stations, which are added first:
gate, instruments, transmitter, storage, ledger. The gate thus sees this
step's access, and the transmitter reads the storage status of the
previous step, as in the Basilisk example. The power sinks run before the
battery (engine.service), so the transmitter's draw the ledger sets takes
effect one step later.

**Build journal.** :func:`build_link_gate` and :func:`build_data_handling`
record in the build journal (``engine.build_journal``) what they set on
each module, and each power sink that they give the battery.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel
from Basilisk.simulation import partitionedStorageUnit, simpleInstrument, simplePowerSink, spaceToGroundTransmitter
from Basilisk.utilities import RigidBodyKinematics as rbk
from Basilisk.utilities import macros

from ..config import registry
from ..schema.scenario import DataHandlingConfig, GroundStationConfig, RFLinkConfig
from . import build_journal, gaseous_attenuation, link_budget, step_modules
from .orbit_maintenance import LogThinner

BITS_PER_GBIT = 1.0e9  # [bit/Gbit]

# Higher runs first within a task (Basilisk): engine.service's power sinks
# run at 50, before the battery at 40.
PRIORITY_SINKS = 50


def antenna_boresight_b(sc_config) -> np.ndarray | None:
    """The downlink antenna's body-frame boresight (unit vector), from
    ``rf_link`` or else ``comms_pointing``; None if neither gives one."""
    vector = None
    if sc_config.rf_link is not None and sc_config.rf_link.antenna_boresight_b is not None:
        vector = sc_config.rf_link.antenna_boresight_b
    elif sc_config.comms_pointing is not None:
        vector = sc_config.comms_pointing.antenna_boresight_b
    if vector is None:
        return None
    vector = np.asarray(vector, dtype=float)
    return vector / np.linalg.norm(vector)


class _PythonGate(sysModel.SysModel):
    """``LinkGate`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1). The losses come from ``engine.link_budget`` itself."""

    pointing_loss_db: Any  # of _GateSettings
    path_loss_db: Any
    decided: Any

    def __init__(self):
        super().__init__()
        self.scStateInMsg = messaging.SCStatesMsgReader()
        self.accessInMsgs: list = []
        self.groundStateInMsgs: list = []
        self.accessOutMsgs: list = []
        self.requiredMargin, self.logInterval = 0.0, 0.0  # [dB], [s]
        self.tellsDecisions = self.lossByPlugin = False
        self._margins_at_one_metre: list = []  # [dB]
        self._boresight: Any = None
        self._closed: list = []
        self._thinner: Any = None
        self._times: list = []
        self._logs: list = []  # of each station: margins, angles, closings

    def addStation(self, margin):
        self._margins_at_one_metre.append(margin)
        self.accessInMsgs.append(messaging.AccessMsgReader())
        self.groundStateInMsgs.append(messaging.GroundStateMsgReader())
        self.accessOutMsgs.append(messaging.AccessMsg())
        self._closed.append(False)
        self._logs.append(([], [], []))

    def setBoresight(self, boresight):
        self._boresight = np.array(boresight)

    def recordTimes(self):
        return self._times

    def margins(self, station):
        return self._logs[station][0]

    def angles(self, station):
        return self._logs[station][1]

    def closings(self, station):
        return self._logs[station][2]

    def offBoresight(self, position, attitude, station_position) -> float:
        if self._boresight is None:
            return 0.0
        line_of_sight_n = np.asarray(station_position) - np.asarray(position)  # [m]
        dcm_bn = np.asarray(rbk.MRP2C(np.asarray(attitude)))
        line_of_sight_b = dcm_bn @ line_of_sight_n
        cos_angle = float(self._boresight @ line_of_sight_b) / float(np.linalg.norm(line_of_sight_b))
        return float(np.degrees(np.arccos(np.clip(cos_angle, -1.0, 1.0))))

    def UpdateState(self, CurrentSimNanos):
        # Runs every step: the attitude and the link budget are only
        # evaluated in access (both are logged as NaN outside it).
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        self._thinner = self._thinner or LogThinner(self.logInterval)
        due = self._thinner.due(t)
        if due:
            self._times.append(t)
        sc_state = None
        for index in range(len(self.accessInMsgs)):
            access = self.accessInMsgs[index]()
            angle_deg = float("nan")
            margin_db = float("nan")
            closed = False
            if access.hasAccess:
                if sc_state is None:
                    sc_state = self.scStateInMsg()
                angle_deg = self.offBoresight(sc_state.r_BN_N, sc_state.sigma_BN,
                                              self.groundStateInMsgs[index]().r_LN_N)
                margin_db = (self._margins_at_one_metre[index] - 20.0 * math.log10(float(access.slantRange))
                             - self.pointing_loss_db(angle_deg))  # [dB]
                loss_db = self.path_loss_db(index, access)
                if loss_db is not None:
                    margin_db -= loss_db  # [dB]
                closed = link_budget.link_closes(margin_db, required_margin_db=self.requiredMargin)
            if self.tellsDecisions and closed != self._closed[index]:  # a debug run only (TR-4)
                self.decided(t, index, closed, bool(access.hasAccess), margin_db, angle_deg)
            self._closed[index] = closed
            out = messaging.AccessMsgPayload()
            out.hasAccess = 1 if closed else 0
            out.slantRange = access.slantRange
            out.elevation = access.elevation
            out.azimuth = access.azimuth
            self.accessOutMsgs[index].write(out, CurrentSimNanos, self.moduleID)
            if due:
                for log, value in zip(self._logs[index], (margin_db, angle_deg, 1.0 if closed else 0.0)):
                    log.append(value)


class _GateSettings:
    """What a link gate gets from the scenario, and what it calls Python
    for: a plugin's loss, and the decisions of a debug run."""

    ModelTag: str
    addStation: Any  # of the module, in C++ or in Python
    setBoresight: Any
    offBoresight: Any
    margins: Any
    angles: Any
    closings: Any
    recordTimes: Any
    rfLink: Any = None
    scenario: Any = None  # its project configuration's link parameters, if any
    stations: list = []
    boresightB: Any = None  # None: perfect pointing assumed, as engine.link_budget always did
    marginAtOneMetreDb: list = []  # [dB]
    requiredMarginDb = 0.0  # [dB]
    # The atmosphere's loss at an elevation (link.atmospheric_loss), set up once (ITU-R P.676's zenith
    # terms, or a plugin's model), and the chosen attenuation table's (budgets.link_tables). None: neither.
    atmosphericLoss: Any = None
    stationLatitudes: list = []  # [rad] (geocentric, geodetic)
    pluginModel: Any = None  # of a gate in C++, where a plugin gives the atmosphere's loss
    _log: Any = None

    def __init__(self, rf_link: RFLinkConfig, stations: list[GroundStationConfig],
                 boresight_b: np.ndarray | None, record_interval_s: float, scenario=None,
                 station_latitudes: list | None = None):
        super().__init__()
        self.rfLink, self.scenario, self.stations, self.boresightB = rf_link, scenario, stations, boresight_b
        self.marginAtOneMetreDb = [link_budget.margin_at_one_metre_db(rf_link, station) for station in stations]
        self.requiredMarginDb = self.requiredMargin = float(link_budget.rule("required_margin_db", scenario))  # [dB]
        self.atmosphericLoss = link_budget.elevation_loss_function(rf_link, scenario)
        self.stationLatitudes = station_latitudes or [None] * len(stations)
        self.logInterval = float(record_interval_s or 0.0)  # [s]
        for margin_db in self.marginAtOneMetreDb:
            self.addStation(float(margin_db))
        if boresight_b is not None:
            self.setBoresight([float(v) for v in boresight_b])

    def pointing_loss_db(self, off_boresight_deg: float) -> float:
        return link_budget.pointing_loss_db(self.rfLink, off_boresight_deg, self.scenario)

    def path_loss_db(self, index: int, access) -> float | None:
        if self.atmosphericLoss is None:
            return None
        return self.atmosphericLoss(link_budget.access_elevation_deg(access, self.stationLatitudes[index]))

    def pluginLoss(self, elevation_deg: float) -> float:
        """A plugin's model of the atmosphere, asked in access only."""
        return float(self.pluginModel(elevation_deg))

    def decided(self, t, station, closed, access, margin_db, angle_deg) -> None:
        """Log why a link closes or opens, in a debug run only (TR-4)."""
        if closed:
            rule = "the station is in access and the link margin reaches the required margin"
        elif access:
            rule = "the link margin fell below the required margin"
        else:
            rule = "the station is out of access"
        self._log.record(t, rule, f"link {'closes' if closed else 'opens'} to {self.stations[station].name}",
                         ("link margin", margin_db, "dB"), ("required margin", self.requiredMarginDb, "dB"),
                         ("off boresight", angle_deg, "deg"))

    @property
    def decisionLog(self) -> Any:
        """A debug run's engine.decision_log.DecisionLog (TR-R5-17); None otherwise."""
        return self._log

    @decisionLog.setter
    def decisionLog(self, log) -> None:
        self._log, self.tellsDecisions = log, log is not None

    def off_boresight_deg(self, sc_state, ground_state) -> float:
        return self.offBoresight(list(sc_state.r_BN_N), list(sc_state.sigma_BN), list(ground_state.r_LN_N))

    @property
    def logThinner(self) -> step_modules.LogInterval:
        return step_modules.LogInterval(self)

    @property
    def tLog(self):
        return self.recordTimes()

    @property
    def marginDbLog(self) -> list:
        """[dB] of each station, NaN outside access."""
        return [self.margins(index) for index in range(len(self.stations))]

    @property
    def offBoresightDegLog(self) -> list:
        """[deg] of each station, NaN outside access."""
        return [self.angles(index) for index in range(len(self.stations))]

    @property
    def linkClosedLog(self) -> list:
        """1 while the link of each station closes."""
        return [self.closings(index) for index in range(len(self.stations))]


def _set_losses(gate) -> None:
    """The losses of a gate in C++, from the functions of
    ``engine.link_budget`` that the Python one calls."""
    link, scenario = gate.rfLink, gate.scenario
    if link.antenna_pattern == "cosine":
        peak = float(link_budget.peak_gain_dbi(link))
        gate.setCosinePattern(peak, float(link_budget.cosine_exponent(peak)),
                              float(peak - link.antenna_front_to_back_db))
    elif link.antenna_pattern == "table":
        gate.setTablePattern(*([float(row[k]) for row in link.antenna_gain_table] for k in (0, 1)))
    elif link.antenna_beamwidth_deg is not None:
        gate.setBeam(float(link.antenna_beamwidth_deg), float(link_budget.rule("pointing_loss_coeff_db", scenario)),
                     float(link_budget.rule("max_pointing_loss_db", scenario)))
    for index, latitudes in enumerate(gate.stationLatitudes):
        if latitudes is not None:
            gate.setLatitudes(index, *(float(v) for v in latitudes))
    zenith = link_budget.atmospheric_zenith(link, scenario)
    if zenith is not None:
        gate.setGases(float(zenith.total_db), float(gaseous_attenuation.MIN_ELEVATION_DEG))
    if link_budget.atmospheric_model(scenario) not in ("none", "itu_r_p676"):
        gate.pluginModel, gate.lossByPlugin = link_budget.atmospheric_loss_function(link, scenario), True
    table = getattr(link, "path_table", None)
    if table is not None:
        gate.setPathTable(*([float(row[k]) for row in table.rows] for k in (0, 1)),
                          link_budget.MIN_TABLE_ELEVATION_DEG)


_LinkGate: Any = step_modules.base("LinkGate", _PythonGate)


class _DownlinkGate(_GateSettings, _LinkGate):
    """One spacecraft's link to every ground station; see the module docstring."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not isinstance(self, _PythonGate):
            _set_losses(self)


class _PythonLedger(sysModel.SysModel):
    """``DataLedger`` of ``cpp/step_modules``, for an install without it."""

    transmit: Any  # of _LedgerSettings
    filled: Any
    transmitted: Any

    def __init__(self):
        super().__init__()
        self.storageInMsg = messaging.DataStorageStatusMsgReader()
        self.transmitterInMsg = messaging.DataNodeUsageMsgReader()
        self.switchedInMsgs: list = []
        self.capacity, self.level = 0.0, 0.0  # [bit]
        self.drivesPower = self.tellsDecisions = False
        self.logInterval = 0.0  # [s]
        self._rates: list = []  # [bit/s]
        self._previous: float | None = None  # [s]
        self._generated = self._lost = self._downlinked = 0.0  # [bit]
        self._losing = self._transmitting = False
        self._thinner: Any = None
        self._logs: tuple[list, ...] = ([], [], [], [], [])

    def addInstrument(self, rate):
        self._rates.append(rate)
        self.switchedInMsgs.append(messaging.DataNodeUsageMsgReader())

    def recordTimes(self):
        return self._logs[0]

    def downlinkRates(self):
        return self._logs[1]

    def downlinkedBits(self):
        return self._logs[2]

    def lostBits(self):
        return self._logs[3]

    def generatedBits(self):
        return self._logs[4]

    def Reset(self, CurrentSimNanos):
        if self.drivesPower:
            self.transmit(False)

    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        level = float(self.storageInMsg().storageLevel)  # [bit]
        downlink_rate = 0.0  # [bit/s]
        if self._previous is not None and t > self._previous:
            dt = t - self._previous  # [s]
            total = self.level  # [bit]
            lost_before = self._lost  # [bit]
            for rate, reader in zip(self._rates, self.switchedInMsgs):
                if reader.isLinked():
                    rate = float(reader().baudRate)  # [bit/s] 0 while the plan has it off
                delta = float(np.round(rate * dt))  # [bit] DataStorageUnitBase::computeDataDelta
                self._generated += delta
                if total + delta <= self.capacity:
                    total += delta
                else:
                    self._lost += delta
            losing = self._lost > lost_before
            if self.tellsDecisions and losing != self._losing:  # a debug run only (TR-4)
                self.filled(t, losing, level)
            self._losing = losing
            removed = max(0.0, total - level)  # [bit]
            self._downlinked += removed
            downlink_rate = removed / dt
        self._previous = t
        self.level = level
        if self.drivesPower:  # only built together with a transmitter
            transmitting = float(self.transmitterInMsg().baudRate) < 0.0
            if self.tellsDecisions and transmitting != self._transmitting:
                self.transmitted(t, transmitting, level)
            self._transmitting = transmitting
            self.transmit(transmitting)
        self._thinner = self._thinner or LogThinner(self.logInterval)
        if self._thinner.due(t):
            for log, value in zip(self._logs, (t, downlink_rate, self._downlinked, self._lost, self._generated)):
                log.append(value)


class _LedgerSettings:
    """What a data ledger gets from the scenario, and what it calls Python
    for: the transmitter's power, and the decisions of a debug run."""

    ModelTag: str
    addInstrument: Any  # of the module, in C++ or in Python
    recordTimes: Any
    downlinkRates: Any
    downlinkedBits: Any
    lostBits: Any
    generatedBits: Any
    rates: list = []  # [bit/s]
    capacityBits = 0  # [bit]
    transmitterSink: Any = None
    transmitterPowerW = 0.0  # [W]
    _log: Any = None

    def __init__(self, config: DataHandlingConfig, capacity_bits: int, initial_bits: int,
                 transmitter_sink, transmitter_power_w: float, record_interval_s: float):
        super().__init__()
        self.rates = [instrument.data_rate_bps for instrument in config.instruments]
        self.capacityBits, self.capacity, self.level = capacity_bits, float(capacity_bits), float(initial_bits)
        self.transmitterSink, self.transmitterPowerW = transmitter_sink, transmitter_power_w
        self.drivesPower = transmitter_sink is not None
        self.logInterval = float(record_interval_s or 0.0)  # [s]
        for rate in self.rates:
            self.addInstrument(float(rate))

    def transmit(self, on) -> None:
        self.transmitterSink.nodePowerOut = -self.transmitterPowerW if on else 0.0

    def filled(self, t, losing, level) -> None:
        self._log.record(t, "the memory is full: what the instruments make does not fit"
                         if losing else "the memory has room again", "data lost" if losing else "no more data lost",
                         ("stored", level, "bit"), ("capacity", self.capacityBits, "bit"))

    def transmitted(self, t, on, level) -> None:
        self._log.record(t, "the transmitter's data rate is negative (it downlinks)" if on
                         else "the transmitter stopped downlinking", "transmitter on" if on else "transmitter off",
                         ("stored", level, "bit"))

    @property
    def decisionLog(self) -> Any:
        """A debug run's engine.decision_log.DecisionLog (TR-R5-17); None otherwise."""
        return self._log

    @decisionLog.setter
    def decisionLog(self, log) -> None:
        self._log, self.tellsDecisions = log, log is not None

    @property
    def logThinner(self) -> step_modules.LogInterval:
        return step_modules.LogInterval(self)

    @property
    def tLog(self):
        return self.recordTimes()

    @property
    def downlinkRateLog(self):
        """[bit/s] over the last step."""
        return self.downlinkRates()

    @property
    def downlinkedLog(self):
        """[bit] cumulative."""
        return self.downlinkedBits()

    @property
    def lostLog(self):
        """[bit] cumulative, refused by a full memory."""
        return self.lostBits()

    @property
    def generatedLog(self):
        """[bit] cumulative, everything the instruments produced."""
        return self.generatedBits()


_Ledger: Any = step_modules.base("DataLedger", _PythonLedger)


class _DataLedger(_LedgerSettings, _Ledger):
    """Generated, lost and downlinked bits of one storage unit; see the module docstring."""


@dataclass
class DataHandlingHandle:
    """What :func:`build_data_handling` built, for recording and for
    carrying the memory's contents into the next segment of a long run."""

    storage: object | None = None
    storage_recorder: object | None = None
    instrument_names: list[str] = field(default_factory=list)
    ledger: _DataLedger | None = None
    gate: _DownlinkGate | None = None
    station_names: list[str] = field(default_factory=list)
    keep_alive: list = field(default_factory=list)  # Basilisk objects Python must not free


def build_link_gate(scSim, task_name: str, tag: str, sc_config, sc_object, stations: list[GroundStationConfig],
                    access_out_msgs: dict[str, object], ground_state_msgs: dict[str, object],
                    record_interval_s: float, scenario=None,
                    station_latitudes: dict[str, tuple] | None = None, sc_index: int = 0,
                    access_links: dict[str, str] | None = None) -> _DownlinkGate:
    """The live link gate of one spacecraft (see ``engine.link_budget.needs_link_gate``);
    ``scenario`` gives the link parameters (config.parameters), ``station_latitudes``
    each station's (geocentric, geodetic) latitude [rad], for the elevation
    the gases' attenuation takes (``link_budget.access_elevation_deg``).
    ``sc_index`` (the spacecraft's place in the scenario) and
    ``access_links`` (the journal's name of each station's access message)
    are for the build journal only."""
    latitudes = [station_latitudes.get(station.name) for station in stations] if station_latitudes else None
    gate = _DownlinkGate(link_budget.effective_link(sc_config), stations, antenna_boresight_b(sc_config), record_interval_s, scenario,
                         latitudes)
    gate.ModelTag = f"{tag}DownlinkGate"
    gate.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    for index, station in enumerate(stations):
        gate.accessInMsgs[index].subscribeTo(access_out_msgs[station.name])
        gate.groundStateInMsgs[index].subscribeTo(ground_state_msgs[station.name])
    if build_journal.enabled():
        _journal_gate(gate, sc_config, sc_index, stations, access_links or {})
    scSim.AddModelToTask(task_name, gate)
    return gate


def _read_switched_instruments(ledger, config: DataHandlingConfig, nodes: dict, device_status: dict) -> None:
    """The ``ledger`` reads the rate in each step, 0 when off, of the
    instruments that a plan switches."""
    for index, instrument in enumerate(config.instruments):
        if instrument.name in device_status:
            ledger.switchedInMsgs[index].subscribeTo(nodes[instrument.name].nodeDataOutMsg)


def build_data_handling(scSim, task_name: str, tag: str, config: DataHandlingConfig,
                        gate: _DownlinkGate | None, downlink_rate_bps: float, battery,
                        record, record_interval_s: float, scenario=None,
                        device_status: dict | None = None, sc_index: int = 0) -> DataHandlingHandle:
    """Builds one spacecraft's instruments, storage and (with ``gate``)
    transmitter. ``battery`` (or None) receives the instruments' and the
    transmitter's power sinks; ``record(msg)`` makes a recorder;
    ``scenario`` gives the packet size (config.parameters).
    ``device_status``: a flown plan's ``(DeviceCmdMsg, DeviceStatusMsg)``
    per instrument name and ``"transmitter"`` (operations.execution,
    decision O-15): the data nodes read the command, their power sinks the
    status; those devices are on only when the plan says so.
    ``sc_index`` (the spacecraft's place in the scenario) is for the build
    journal only."""
    device_status = device_status or {}
    handle = DataHandlingHandle(instrument_names=[i.name for i in config.instruments])
    nodes = {}
    capacity_bits = int(round(config.storage_capacity_gbit * BITS_PER_GBIT))  # [bit]

    storage = partitionedStorageUnit.PartitionedStorageUnit()
    storage.ModelTag = f"{tag}DataStorage"
    storage.storageCapacity = capacity_bits
    for instrument in config.instruments:
        node = simpleInstrument.SimpleInstrument()
        node.ModelTag = f"{tag}Instrument_{instrument.name}"
        node.nodeBaudRate = instrument.data_rate_bps  # [bit/s]
        node.nodeDataName = instrument.name
        if instrument.name in device_status:
            node.nodeStatusInMsg.subscribeTo(device_status[instrument.name][0])
        nodes[instrument.name] = node
        scSim.AddModelToTask(task_name, node)
        storage.addDataNodeToModel(node.nodeDataOutMsg)
        handle.keep_alive.append(node)

    transmitter = None
    if gate is not None:
        transmitter = spaceToGroundTransmitter.SpaceToGroundTransmitter()
        transmitter.ModelTag = f"{tag}Transmitter"
        transmitter.nodeBaudRate = -downlink_rate_bps  # [bit/s] negative: removes data
        transmitter.packetSize = -registry.value("data_handling.packet_size_bits", scenario)  # [bit]
        transmitter.numBuffers = len(config.instruments)
        if "transmitter" in device_status:
            transmitter.nodeStatusInMsg.subscribeTo(device_status["transmitter"][0])
        for access_msg in gate.accessOutMsgs:
            transmitter.addAccessMsgToTransmitter(access_msg)
        scSim.AddModelToTask(task_name, transmitter)
        storage.addDataNodeToModel(transmitter.nodeDataOutMsg)  # last: removal follows the instruments' additions
        handle.keep_alive.append(transmitter)

    for instrument in config.instruments:
        storage.addPartition(instrument.name)
    initial = [int(round(i.initial_data_gbit * BITS_PER_GBIT)) for i in config.instruments]  # [bit]
    if any(initial):
        storage.setDataBuffer([i.name for i in config.instruments], initial)
    scSim.AddModelToTask(task_name, storage)
    if transmitter is not None:
        transmitter.addStorageUnitToTransmitter(storage.storageUnitDataOutMsg)

    transmitter_sink = None
    if battery is not None:
        for instrument in config.instruments:  # a plan's switched instruments: a sink each, switched with them
            if instrument.name in device_status and instrument.power_w > 0:
                sink = simplePowerSink.SimplePowerSink()
                sink.ModelTag = f"{tag}InstrumentPowerSink_{instrument.name}"
                sink.nodePowerOut = -instrument.power_w  # [W] while on
                sink.nodeStatusInMsg.subscribeTo(device_status[instrument.name][1])
                scSim.AddModelToTask(task_name, sink, PRIORITY_SINKS)
                battery.addPowerNodeToModel(sink.nodePowerOutMsg)
                handle.keep_alive.append(sink)
        instruments_w = sum(i.power_w for i in config.instruments if i.name not in device_status)  # [W]
        if instruments_w > 0:
            sink = simplePowerSink.SimplePowerSink()
            sink.ModelTag = f"{tag}InstrumentsPowerSink"
            sink.nodePowerOut = -instruments_w  # [W] constant
            scSim.AddModelToTask(task_name, sink, PRIORITY_SINKS)
            battery.addPowerNodeToModel(sink.nodePowerOutMsg)
            handle.keep_alive.append(sink)
        if transmitter is not None and config.transmitter_power_w > 0:
            transmitter_sink = simplePowerSink.SimplePowerSink()
            transmitter_sink.ModelTag = f"{tag}TransmitterPowerSink"
            transmitter_sink.nodePowerOut = 0.0  # [W] the ledger switches it while transmitting
            scSim.AddModelToTask(task_name, transmitter_sink, PRIORITY_SINKS)
            battery.addPowerNodeToModel(transmitter_sink.nodePowerOutMsg)
            handle.keep_alive.append(transmitter_sink)

    ledger = _DataLedger(config, capacity_bits, sum(initial), transmitter_sink, config.transmitter_power_w,
                         record_interval_s)
    ledger.ModelTag = f"{tag}DataLedger"
    _read_switched_instruments(ledger, config, nodes, device_status)
    ledger.storageInMsg.subscribeTo(storage.storageUnitDataOutMsg)
    if transmitter is not None:
        ledger.transmitterInMsg.subscribeTo(transmitter.nodeDataOutMsg)
    scSim.AddModelToTask(task_name, ledger)
    if build_journal.enabled():
        _journal_data_handling(f"spacecraft[{sc_index}]", config, storage, nodes, transmitter, gate, ledger,
                               battery, tag, device_status, handle.keep_alive)

    handle.storage = storage
    handle.ledger = ledger
    handle.gate = gate
    handle.storage_recorder = record(storage.storageUnitDataOutMsg)
    scSim.AddModelToTask(task_name, handle.storage_recorder)
    return handle


def _journal_gate(gate, sc_config, sc_index: int, stations, access_links: dict) -> None:
    """Record in the build journal what :func:`build_link_gate` set on the
    link gate of the ``sc_index``-th spacecraft."""
    record = build_journal.record
    at = f"spacecraft[{sc_index}]"
    station_paths = ", ".join(f"ground_stations[{k}]" for k in range(len(stations)))
    record(gate, "stations", [station.name for station in stations], build_journal.FIELD, station_paths)
    record(gate, "marginAtOneMetreDb", list(gate.marginAtOneMetreDb), build_journal.FIELD,
           f"{at}.rf_link, {station_paths} (engine.link_budget.margin_at_one_metre_db)", unit="dB")
    record(gate, "requiredMarginDb", gate.requiredMarginDb, build_journal.PARAMETER, "link.required_margin_db",
           unit="dB")
    table = getattr(gate.rfLink, "path_table", None)
    if table is None:
        record(gate, "atmosphericLoss", None if gate.atmosphericLoss is None else "ITU-R P.676 or a plugin's model",
               build_journal.PARAMETER, "link.atmospheric_loss")
    else:
        record(gate, "atmosphericLoss", f"attenuation table {table.name!r}, added to link.atmospheric_loss "
               f"{link_budget.atmospheric_model(gate.scenario)}", build_journal.FIELD,
               f"{at}.budgets.link_tables.use_attenuation")
    record(gate, "rfLink", None if gate.rfLink is None else asdict(gate.rfLink), build_journal.FIELD,
           f"{at}.rf_link (the gate takes the pointing loss from the antenna in the run)")
    if any(latitude is not None for latitude in gate.stationLatitudes):
        record(gate, "stationLatitudes", [None if latitude is None else [float(v) for v in latitude]
                                          for latitude in gate.stationLatitudes], build_journal.FIELD,
               ", ".join(f"ground_stations[{k}].latitude_deg, ground_stations[{k}].altitude_m"
                         for k in range(len(stations))) + " (geocentric and geodetic latitude of each station)",
               unit="rad")
    record(gate, "logThinner.intervalS", gate.logThinner.intervalS, build_journal.FIELD,
           "sim_settings.record_interval_s (0: every step)", unit="s")
    if gate.boresightB is None:
        record(gate, "boresightB", None, build_journal.ENGINE_DEFAULT, "engine.data_handling: perfect pointing")
    else:
        rf_link = sc_config.rf_link
        path = (f"{at}.rf_link.antenna_boresight_b" if rf_link is not None and rf_link.antenna_boresight_b is not None
                else f"{at}.comms_pointing.antenna_boresight_b")
        record(gate, "boresightB", [float(v) for v in gate.boresightB], build_journal.FIELD, f"{path} (a unit vector)")
    record(gate, "scStateInMsg", f"{sc_config.name}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.data_handling: the spacecraft's state")
    for index, station in enumerate(stations):
        if station.name in access_links:
            record(gate, f"accessInMsgs[{index}]", access_links[station.name], build_journal.ENGINE_DEFAULT,
                   "engine.service: the station's access to this spacecraft")
        record(gate, f"groundStateInMsgs[{index}]", f"groundStation_{station.name}.currentGroundStateOutMsg",
               build_journal.ENGINE_DEFAULT, "engine.service: the station's position")


def _journal_data_handling(at: str, config: DataHandlingConfig, storage, nodes: dict, transmitter, gate, ledger,
                           battery, tag: str, device_status: dict, built: list) -> None:
    """Record in the build journal what :func:`build_data_handling` set on
    the instruments, the storage, the transmitter, the power sinks and the
    ledger of the spacecraft at the scenario path ``at``. ``built`` holds
    the modules that the build made (the power sinks among them)."""
    record, field_kind = build_journal.record, build_journal.FIELD
    block = f"{at}.data_handling"
    for k, instrument in enumerate(config.instruments):
        node = nodes[instrument.name]
        record(node, "nodeBaudRate", node.nodeBaudRate, field_kind, f"{block}.instruments[{k}].data_rate_bps",
               unit="bit/s")
        record(node, "nodeDataName", node.nodeDataName, field_kind, f"{block}.instruments[{k}].name")
        if instrument.name in device_status:
            record(node, "nodeStatusInMsg", f"the plan's command of {instrument.name}", build_journal.ENGINE_DEFAULT,
                   "operations.execution: the flown plan switches it")
        record(storage, "addDataNodeToModel", f"{node.ModelTag}.nodeDataOutMsg", field_kind,
               f"{block}.instruments[{k}]")
    record(storage, "storageCapacity", storage.storageCapacity, field_kind,
           f"{block}.storage_capacity_gbit (Gbit to bit)", unit="bit")
    names = [instrument.name for instrument in config.instruments]
    record(storage, "addPartition", names, field_kind,
           ", ".join(f"{block}.instruments[{k}].name" for k in range(len(names))))
    initial = [int(round(i.initial_data_gbit * BITS_PER_GBIT)) for i in config.instruments]  # [bit]
    if any(initial):
        record(storage, "setDataBuffer", initial, field_kind,
               ", ".join(f"{block}.instruments[{k}].initial_data_gbit" for k in range(len(names))) + " (Gbit to bit)",
               unit="bit")
    if transmitter is not None:
        record(transmitter, "nodeBaudRate", transmitter.nodeBaudRate, field_kind,
               f"{at}.rf_link.data_rate_bps (negative: it removes data)", unit="bit/s")
        record(transmitter, "packetSize", transmitter.packetSize, build_journal.PARAMETER,
               "data_handling.packet_size_bits (negative: it removes data)", unit="bit")
        record(transmitter, "numBuffers", transmitter.numBuffers, field_kind,
               f"{block}.instruments (their count: a partition each)")
        record(transmitter, "groundLocationAccessInMsgs",
               [f"{gate.ModelTag}.accessOutMsgs[{k}]" for k in range(len(gate.accessOutMsgs))],
               build_journal.ENGINE_DEFAULT, "engine.data_handling: the link gate's access, one per station")
        record(transmitter, "storageUnitInMsgs", [f"{storage.ModelTag}.storageUnitDataOutMsg"],
               build_journal.ENGINE_DEFAULT, "engine.data_handling: the spacecraft's storage")
        record(storage, "addDataNodeToModel", f"{transmitter.ModelTag}.nodeDataOutMsg", build_journal.ENGINE_DEFAULT,
               "engine.data_handling: the transmitter, last (it removes data after the instruments add it)")
    if battery is not None:
        _journal_sinks(at, config, battery, tag, device_status, transmitter is not None,
                       {getattr(module, "ModelTag", ""): module for module in built})
    record(ledger, "capacityBits", ledger.capacityBits, field_kind, f"{block}.storage_capacity_gbit (Gbit to bit)",
           unit="bit")
    record(ledger, "rates", list(ledger.rates), field_kind,
           ", ".join(f"{block}.instruments[{k}].data_rate_bps" for k in range(len(names))), unit="bit/s")
    record(ledger, "transmitterPowerW", ledger.transmitterPowerW, field_kind, f"{block}.transmitter_power_w",
           unit="W")
    record(ledger, "logThinner.intervalS", ledger.logThinner.intervalS, field_kind,
           "sim_settings.record_interval_s (0: every step)", unit="s")


def _journal_sinks(at: str, config: DataHandlingConfig, battery, tag: str, device_status: dict,
                   with_transmitter: bool, by_tag: dict) -> None:
    """Record in the build journal the power sinks that
    :func:`build_data_handling` made (``by_tag``: the modules by their
    tags), and the battery inputs that they feed (one
    ``addPowerNodeToModel`` entry each)."""

    def record(name, *args, **kwargs):
        build_journal.record(by_tag.get(name, name), *args, **kwargs)

    block = f"{at}.data_handling"
    sinks = []
    for k, instrument in enumerate(config.instruments):
        if instrument.name in device_status and instrument.power_w > 0:
            name = f"{tag}InstrumentPowerSink_{instrument.name}"
            record(name, "nodePowerOut", -instrument.power_w, build_journal.FIELD,
                   f"{block}.instruments[{k}].power_w (a load: negative; while the plan has it on)", unit="W")
            sinks.append((name, f"{block}.instruments[{k}].power_w"))
    constant = [k for k, instrument in enumerate(config.instruments) if instrument.name not in device_status]
    instruments_w = sum(config.instruments[k].power_w for k in constant)  # [W]
    if instruments_w > 0:
        paths = ", ".join(f"{block}.instruments[{k}].power_w" for k in constant)
        record(f"{tag}InstrumentsPowerSink", "nodePowerOut", -instruments_w, build_journal.FIELD,
               f"{paths} (their sum, a load: negative)", unit="W")
        sinks.append((f"{tag}InstrumentsPowerSink", paths))
    if with_transmitter and config.transmitter_power_w > 0:
        name = f"{tag}TransmitterPowerSink"
        record(name, "nodePowerOut", 0.0, build_journal.ENGINE_DEFAULT,
               f"engine.data_handling: 0 W; the ledger sets -{block}.transmitter_power_w while it transmits",
               unit="W")
        sinks.append((name, f"{block}.transmitter_power_w"))
    for name, paths in sinks:
        build_journal.record(battery, "addPowerNodeToModel", f"{name}.nodePowerOutMsg", build_journal.FIELD, paths)


def stored_bits_by_instrument(storage, names: list[str]) -> dict[str, int]:
    """What each instrument's partition holds now [bit], for carrying a
    long run's memory into its next segment."""
    status = storage.storageUnitDataOutMsg.read()
    stored = dict(zip(list(status.storedDataName), list(status.storedData)))
    return {name: int(stored.get(name, 0)) for name in names}
