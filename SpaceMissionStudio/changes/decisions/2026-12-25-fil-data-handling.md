## Firmware in the loop: data handling on Basilisk's store (slice FIL-35)

- **DH-1 The data handling interface, version 1, runs up to eight
  partitions.** In: each instrument's finished packets, each partition's
  data, the free space, the link's access, the data sent and the packets
  lost. Out: the record mask, the partition to send down, the partition
  to empty and the status bits. **Why:** design section 15.1, P2i:
  packets and the storage state in, packets out and storage commands.
- **DH-2 The store is Basilisk's `partitionedStorageUnit`.** One
  partition per instrument, fed by a `simpleInstrument` at its rate
  while it records. The link is a `simpleInstrument` at minus the link's
  rate on the chosen partition. **Why:** the normal run's store, so the
  same rule loses data: a period's data goes in whole or not at all.
- **DH-3 The downlink gate is the case's `access`.** The link's rate is
  the spacecraft's `rf_link` rate. **Why:** the sensor bench has no
  orbit or ground station. A case opens and closes the link where it
  wants.
- **DH-4 A delete acts at once; the record mask and the downlink hold
  over the next period.** **Why:** a delete is a command to the memory,
  while recording and sending are rates.
- **DH-5 The ledger repeats the storage unit's rule.** It counts each
  partition's made, kept, lost, dropped, sent and deleted data, as
  `engine.data_handling` does. Dropped data is what a partition that
  does not record would have made. **Why:** the criteria judge losses,
  and a dropped packet is the firmware's choice, not a loss.
- **DH-6 The first instrument is the most important.** The priority
  config holds the instruments' order. **Why:** the scenario has no
  priority field. The order is the user's to set.
- **DH-7 The store is read through a recorder emptied each step.**
  **Why:** the status message's vectors need SWIG wrappers that only
  some other Basilisk modules bring, so a plain read fails on the bench.
- **DH-8 A bit flip in an integer input flips the integer.** The packet
  counters, the link flag and the power bench's `sections_on` are
  integers on the wire. **Why:** a float with the same bits is not
  what the firmware reads. `sections_on` was missed in slice FIL-33.
