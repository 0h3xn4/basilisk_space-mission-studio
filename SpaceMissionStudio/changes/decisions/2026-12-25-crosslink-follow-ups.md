## Crosslink follow-ups (2026-12-25)

Follow-up FU-XL of the 42 review idea I42-17. The work ran under the
owner's standing permission (2026-12-13). Schema version 25 (the next
free number at the time; renumbered at merge if another step lands
first).

- **Decision XL-7: a body-fixed antenna at a spacecraft end, with the
  main-lobe falloff the downlinks already use.** `tx_`/`rx_antenna_boresight_b`
  (body frame) and `tx_`/`rx_antenna_beamwidth_deg` go together; the
  boresight turns with the nearest sample of the recorded
  `attitude_sigma_BN` (an MRP set does not interpolate across its
  shadow switch), and the loss is
  `min(link.max_pointing_loss_db, link.pointing_loss_coeff_db (angle /
  beamwidth)^2)`, the rule `engine.link_budget` applies to a spacecraft's
  own downlink (SMAD's 12 (e / theta)^2). **Why:** one pattern rule in
  the app, and no new parameter. A ground end is refused (a station
  tracks its spacecraft), and so is an orbit-only run, which records no
  attitude. Unset, the antennas point at each other, as before, so no
  result moves.
- **Decision XL-8: store-and-forward as a link that names the link it
  forwards, with an unlimited store.** `forward_from` names a link whose
  receiver is this link's transmitter, a spacecraft; in each recording
  interval the link sends at most `data_rate_bps` while it closes at the
  interval's start, never more than it holds; `stored` records what
  waits. The source is evaluated first whatever the order, and a loop is
  refused. A run in segments makes the store again over the whole run
  (`engine.links.forward_again`), so data does not vanish at a segment
  edge. **Why:** the relay case the 42 review named, with nothing new on
  the spacecraft; a store's capacity was left out until a scenario needs
  it (the data handling's memory model is the spacecraft's own
  downlink's, not a link's).
- **Decision XL-9: a link contact is an event, named by the link.** Each
  span `link_closed` is 1, with the data volume sent in it (the volume at
  the sample after the span less at its first sample) and its trace
  (`events.link_data`). The event's "spacecraft" is the link's name, so
  its Timeline row reads "<link> link contact"; the headline figures
  skip it so a link is not counted as a spacecraft. **Why:** the series
  carry the link's name, not its ends, and a link is what a planner
  looks for on the Timeline. Template 49 gains nine events
  (docs/changes.md).
