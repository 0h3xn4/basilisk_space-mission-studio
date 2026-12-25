## Set a value while paused (transparency R5, slice TR-R5-19)

- **DR-20 A value set while paused is kept in the run's provenance,**
  as `RunProvenance.debug_edits` (time, UTC, kind, target, field,
  index, value before and after, unit). The key is left out of a run
  without edits, so every other run's record and the golden files stay
  as they are; a record from before reads as no edits.
- **DR-21 What can be set:** the four hub states (`StateData.setState`,
  the integrator starts the next step from it) and a number of a linked
  output message (written back with the current time; it holds until
  its producer writes again, so only the modules that read it before
  that see it). A value that is not a finite number, an element that is
  not there and an unlinked message are refused with the reason.
- **DR-22 A deep trace refuses a run with values set by hand:** a run
  again from the scenario would not have them (as for a Monte Carlo
  case, decision TR-4's rule that a trace reproduces the run).
