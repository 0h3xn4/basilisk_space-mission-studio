### Fixed

- **Export evidence works for a long firmware test with dropped steps.** On
  a busy computer, such a run can have a stretch without any number. The
  report then failed with "All-NaN slice encountered". Now the plots leave
  out the stretch.
