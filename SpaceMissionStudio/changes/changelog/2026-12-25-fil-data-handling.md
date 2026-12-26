### Added

- **Firmware in the loop: test the code that runs the data store.** New
  Firmware Test offers the data handling interface for a spacecraft
  with a data store. Your code reads the packets and each partition's
  data. It picks which partitions record, which one goes down the link
  and which one to empty. The bench runs Basilisk's
  `partitionedStorageUnit`, as a normal run does. The cases DHS-01 to
  DHS-06 check recording, a pass, a full store, a dropped link and
  broken readings.
