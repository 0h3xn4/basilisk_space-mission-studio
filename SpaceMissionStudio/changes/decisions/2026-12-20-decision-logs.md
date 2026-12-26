## Decision logs of the controllers (transparency R5, slices TR-R5-17, -18)

- **DR-23 A controller's decision log is None outside a debug run**
  (decision TR-4). Each place that decides tests it first, so a normal
  run computes nothing more and its results stay bit for bit. The debug
  session gives each controller of the built run a log
  (`engine.decision_log.attach`), once per segment of a long run, with
  the segment's mission time offset.
- **DR-24 A decision is recorded when the controller's state changes**
  (a burn starts or ends, a link closes or opens, the transmitter
  switches, the memory starts or stops losing data, the tank is empty),
  not at each step. The GEO controller's "no east-west burn" is said
  once until the next burn or until the condition no longer holds. A log
  keeps at most 10,000 decisions and counts the ones it drops.
- **DR-25 The decisions travel with the run's results**
  (`ResultSet.decisions`, in time order), not in the provenance: they are
  outputs of the run, not inputs. They are kept for the app's session;
  the run store does not save them.
- **DR-26 A point trace names the decision** of the series' controller
  at or before the sample (the second part of a series name gives the
  controller: `station_keeping`, `phasing_keeping`,
  `geo_station_keeping`, `data_handling`; a link series gives its
  spacecraft and station), as notes, and the values compared as
  intermediates with the source "last run: decision log of ...".
