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
"""The data handling interface, version 1 (slice FIL-35, phase P2i of
design section 15.1). The firmware runs the spacecraft's onboard data
store: the instruments' packets and the store's state in; which
partitions record, which one goes down the link and which one to delete
out.

One partition per instrument, up to :data:`PARTITIONS_MAX`, in the order
of the spacecraft's ``data_handling`` instruments; ``num_partitions``
says how many there are. ``record_mask`` holds one bit per partition,
partition 0 in bit 0. Status bits of ``status_flags``: see
:data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

PARTITIONS_MAX = 8  # [-] the array size of the partitions' signals
NO_PARTITION = -1  # [-] downlink_partition or delete_partition: none
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"storage_high": 0, "data_lost": 1, "downlinking": 2, "partition_deleted": 3, "internal_fault": 5,
               "sensor_fault": 6}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_DHS_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_DHS_PARTITIONS_MAX", f"{PARTITIONS_MAX}u", "the array size of the partitions' signals"),
    ("FIL_DHS_NO_PARTITION", f"({NO_PARTITION})", "downlink_partition or delete_partition: none"))

DATA_HANDLING_V1 = register(Interface(
    kind="data_handling",
    version=1,
    title="Data handling, version 1",
    prefix="dhs",
    description=("The onboard data store: the instruments' packets, each partition's data and the link in; the "
                 "partitions that record, the one to downlink and the one to delete out."),
    default_rate_hz=1.0,  # [Hz]
    min_rate_hz=0.1,  # [Hz]
    max_rate_hz=100.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "10 000 000 to 10 000 000 000"),
        Signal("num_partitions", "uint32_t", "[-]", "How many partitions there are; the arrays' first elements",
               "1 to 8"),
        Signal("packet_size_bits", "uint32_t", "[bit]", "One packet's size", "more than 0"),
        Signal("capacity_Mbit", "float", "[Mbit]", "The store's size"),
        Signal("downlink_rate_Mbps", "float", "[Mbit/s]", "The link's rate while it closes; 0: no link"),
        Signal("high_fill_fraction", "float", "[-]", "Above this share of the store, it is nearly full", "0 to 1"),
        Signal("low_fill_fraction", "float", "[-]", "Below this share, it is no longer nearly full", "0 to 1"),
        Signal("priority", "uint32_t", "[-]", "Each partition's rank: 0 is the most important", count=PARTITIONS_MAX),
        Signal("data_rate_Mbps", "float", "[Mbit/s]", "Each partition's instrument's data rate",
               count=PARTITIONS_MAX),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("packets_in", "uint32_t", "[-]", "The packets each instrument finished over the period that ends "
               "now, kept or not", count=PARTITIONS_MAX),
        Signal("stored_Mbit", "float", "[Mbit]", "Each partition's data in the store", count=PARTITIONS_MAX),
        Signal("free_Mbit", "float", "[Mbit]", "The store's free space"),
        Signal("link_access", "uint32_t", "[-]", "1 while the downlink closes, else 0"),
        Signal("downlinked_Mbit", "float", "[Mbit]", "The data sent down over the period that ends now"),
        Signal("lost_packets", "uint32_t", "[-]", "The packets the full store refused over the period that ends now"),
    ),
    outputs=(
        Signal("record_mask", "uint32_t", "[-]", "The partitions whose instruments' data the store keeps, one bit "
               "each"),
        Signal("downlink_partition", "int32_t", "[-]", "The partition to send down while the link closes; -1: none",
               "-1 to 7"),
        Signal("delete_partition", "int32_t", "[-]", "The partition to empty now; -1: none", "-1 to 7"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 store nearly full, 1 data lost, 2 downlinking, "
               "3 partition deleted, 5 internal fault, 6 sensor fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: the bench reads the store and the packets of the period that ends now; the "
        "firmware's delete acts at once; its record mask and its downlink partition hold over the period that "
        "starts now, when Basilisk's partitionedStorageUnit takes the instruments' data and the link's.",
        "Over a period, a recording instrument's data goes in whole or not at all: data that does not fit is lost, "
        "as in the storage unit. The link takes at most the partition's data.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
