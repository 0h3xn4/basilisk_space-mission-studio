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
"""The data handling bench's plant (slice FIL-35, design section 15.1
P2i): the spacecraft's onboard data store as Basilisk's
``partitionedStorageUnit``, one partition per instrument, fed by a
``simpleInstrument`` per instrument and emptied by the link, and the kit
that runs it on the sensor bench (:mod:`..sensor_bench`).

Each step, in this order:

1. Basilisk's storage unit takes the period that ends now: each
   recording instrument's data, whole or not at all, then the link's
   (a ``simpleInstrument`` at minus the link's rate on the partition the
   firmware chose, while the case's ``access`` closes the link);
2. :meth:`DataStoreKit.inputs` reads each partition, the free space, the
   packets each instrument finished, the packets refused and the data
   sent;
3. the firmware's delete empties its partition at once, and its record
   mask and downlink partition set the nodes' rates for the period that
   starts now.

The downlink gate is the case's: ``access`` is 1 while the link closes.
The ledger (:class:`Ledger`) counts what was made, kept, lost (refused by
a full store), dropped (not recorded), sent down and deleted, repeating
the storage unit's rule as ``engine.data_handling`` does.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ...schema.firmware import PARTITIONS_MAX, DataHandlingParameters

MBIT = 1.0e6  # [bit]
NO_PARTITION = -1


@dataclass(frozen=True)
class PartitionSet:
    """The data store's instruments (``InstrumentConfig``) as the bench's
    units, its size and the link's rate."""

    kind: str
    sensors: tuple
    capacity_bits: int
    downlink_bps: float

    @property
    def count(self) -> int:
        return len(self.sensors)


def partitions_of(spacecraft) -> PartitionSet:
    """The spacecraft's data store; ``ValueError`` when it has none or more
    than :data:`PARTITIONS_MAX` instruments."""
    data = spacecraft.data_handling
    if data is None or not data.instruments:
        raise ValueError("the spacecraft has no data store with instruments (its data_handling section)")
    if len(data.instruments) > PARTITIONS_MAX:
        raise ValueError(f"the interface runs 1 to {PARTITIONS_MAX} partitions, not {len(data.instruments)}")
    downlink = float(spacecraft.rf_link.data_rate_bps) if spacecraft.rf_link is not None else 0.0
    return PartitionSet("data_handling", tuple(data.instruments), int(round(data.storage_capacity_gbit * 1.0e9)),
                        downlink)


class Ledger:
    """Each partition's made, kept, lost, dropped, sent and deleted bits."""

    def __init__(self, count: int):
        self.made = np.zeros(count)
        self.lost = np.zeros(count)
        self.dropped = np.zeros(count)
        self.sent = np.zeros(count)
        self.deleted = np.zeros(count)

    def period(self, before: np.ndarray, deltas: np.ndarray, recording: list[bool], capacity: int) -> np.ndarray:
        """The partitions after the instruments' data of one period: each
        recording instrument's ``delta`` in order, whole if it fits."""
        after, total = before.copy(), float(before.sum())
        for i, delta in enumerate(deltas):
            self.made[i] += delta
            if not recording[i]:
                self.dropped[i] += delta
            elif total + delta <= capacity:
                after[i] += delta
                total += delta
            else:
                self.lost[i] += delta
        return after


class DataStoreKit:
    fault_arrays = ("stored_Mbit",)

    def __init__(self, partitions: PartitionSet, parameters, seed: int):
        self.parameters = parameters or DataHandlingParameters()
        self.instruments = partitions.sensors
        self.capacity = int(partitions.capacity_bits)
        self.downlink_bps = float(partitions.downlink_bps)
        self.ledger = Ledger(len(self.instruments))
        self.record_mask = (1 << len(self.instruments)) - 1  # every instrument records until the first step
        self.downlink = NO_PARTITION
        self.expected: np.ndarray | None = None  # the partitions before the link took its share
        self.lost_packets = 0
        self.sent_bits = 0.0
        self.period_s = 0.0
        self.packets_made = np.zeros(len(self.instruments), dtype=np.int64)

    def build(self, sim, task: str, links) -> None:
        from Basilisk.simulation import partitionedStorageUnit, simpleInstrument

        storage = partitionedStorageUnit.PartitionedStorageUnit()
        storage.ModelTag = "filDataStore"
        storage.storageCapacity = self.capacity
        self.nodes, self.links = [], []
        for instrument in self.instruments:
            storage.addPartition(instrument.name)
        for kind, nodes in (("Instrument", self.nodes), ("Downlink", self.links)):
            for instrument in self.instruments:
                node = simpleInstrument.SimpleInstrument()
                node.ModelTag = f"fil{kind}_{instrument.name}"
                node.nodeBaudRate = float(instrument.data_rate_bps) if kind == "Instrument" else 0.0
                node.nodeDataName = instrument.name
                sim.AddModelToTask(task, node, None, 60)
                storage.addDataNodeToModel(node.nodeDataOutMsg)  # the instruments first, the link last
                nodes.append(node)
        sim.AddModelToTask(task, storage, None, 50)
        # Read through a recorder, emptied each step: the status message's vectors need SWIG wrappers that
        # only some other Basilisk modules bring.
        self.recorder = storage.storageUnitDataOutMsg.recorder()
        sim.AddModelToTask(task, self.recorder, None, 40)
        self.storage = storage
        self.current = np.zeros(len(self.instruments))

    def prepare(self, truth, time_ns: int, first: bool) -> None:
        """At the start, each partition's first fill: the case's share of
        the store, else the instrument's ``initial_data_gbit``."""
        if not first:
            return
        fill = [int(round(float(truth.wanted[f"initial_fill[{i}]"]) * self.capacity))
                if f"initial_fill[{i}]" in truth.wanted else int(round(instrument.initial_data_gbit * 1.0e9))
                for i, instrument in enumerate(self.instruments)]
        if any(fill):
            self.storage.setDataBuffer([i.name for i in self.instruments], fill)

    def stored(self) -> np.ndarray:
        """[bit] Each partition's data after this step's update (in the
        order the partitions were added)."""
        rows = np.asarray(self.recorder.storedData, dtype=float)
        self.recorder.clear()
        if rows.size:
            self.current = rows.reshape(len(rows), -1)[-1, :len(self.instruments)].copy()
        return self.current.copy()

    def config(self, rate_ns: int) -> dict:
        p, n = self.parameters, len(self.instruments)
        self.period_s = rate_ns * 1e-9
        pad = PARTITIONS_MAX - n
        return {"rate_ns": rate_ns, "num_partitions": n, "packet_size_bits": int(p.packet_size_bits),
                "capacity_Mbit": self.capacity / MBIT, "downlink_rate_Mbps": self.downlink_bps / MBIT,
                "high_fill_fraction": p.high_fill_fraction, "low_fill_fraction": p.low_fill_fraction,
                "priority": list(range(n)) + [0] * pad,
                "data_rate_Mbps": [float(i.data_rate_bps) / MBIT for i in self.instruments] + [0.0] * pad}

    def _packets(self) -> list[int]:
        size = float(self.parameters.packet_size_bits)
        total = np.floor(self.ledger.made / size).astype(np.int64)
        finished, self.packets_made = total - self.packets_made, total
        return [int(v) for v in finished]

    def inputs(self, time_ns: int, truth) -> dict:
        stored = self.stored()
        if self.expected is not None and 0 <= self.downlink < len(stored):
            self.sent_bits = max(float(self.expected[self.downlink] - stored[self.downlink]), 0.0)
            self.ledger.sent[self.downlink] += self.sent_bits
        else:
            self.sent_bits = 0.0
        pad = PARTITIONS_MAX - len(stored)
        return {"time_ns": time_ns, "packets_in": self._packets() + [0] * pad,
                "stored_Mbit": [float(v) / MBIT for v in stored] + [0.0] * pad,
                "free_Mbit": (self.capacity - float(stored.sum())) / MBIT,
                "link_access": 1 if float(truth.wanted.get("access", 0.0)) >= 0.5 else 0,
                "downlinked_Mbit": self.sent_bits / MBIT,
                "lost_packets": self.lost_packets}

    def _delete(self, partition: int) -> None:
        stored = self.current
        if 0 <= partition < len(stored) and stored[partition] > 0.0:
            self.storage.setDataBuffer([self.instruments[partition].name], [-int(stored[partition])])
            self.ledger.deleted[partition] += stored[partition]
            stored[partition] = 0.0

    def record(self, truth, outputs: dict) -> dict:
        n = len(self.instruments)
        self._delete(int(outputs.get("delete_partition", NO_PARTITION)))
        before = self.current.copy()
        ledger = self.ledger
        row = {"stored_total_Mbit": float(before.sum()) / MBIT, "made_total_Mbit": float(ledger.made.sum()) / MBIT,
               "lost_Mbit": list(ledger.lost / MBIT), "lost_total_Mbit": float(ledger.lost.sum()) / MBIT,
               "dropped_total_Mbit": float(ledger.dropped.sum()) / MBIT, "sent_Mbit": list(ledger.sent / MBIT),
               "sent_total_Mbit": float(ledger.sent.sum()) / MBIT,
               "deleted_total_Mbit": float(ledger.deleted.sum()) / MBIT,
               "used_fraction": float(before.sum()) / self.capacity}
        self.record_mask = int(outputs.get("record_mask", 0)) & ((1 << n) - 1)
        downlink = int(outputs.get("downlink_partition", NO_PARTITION))
        access = float(truth.wanted.get("access", 0.0)) >= 0.5
        self.downlink = downlink if access and 0 <= downlink < n and self.downlink_bps > 0.0 else NO_PARTITION
        scale = max(float(truth.wanted.get("rate_scale", 1.0)), 0.0)
        recording = [bool(self.record_mask >> i & 1) for i in range(n)]
        for i, (node, link) in enumerate(zip(self.nodes, self.links, strict=True)):
            node.nodeBaudRate = float(self.instruments[i].data_rate_bps) * scale if recording[i] else 0.0
            link.nodeBaudRate = -self.downlink_bps if i == self.downlink else 0.0
        deltas = np.round(np.array([float(i.data_rate_bps) * scale for i in self.instruments]) * self.period_s)
        lost_before = float(ledger.lost.sum())
        self.expected = ledger.period(before, deltas, recording, self.capacity)
        size = float(self.parameters.packet_size_bits)
        self.lost_packets = int(round((float(ledger.lost.sum()) - lost_before) / size))
        return row
