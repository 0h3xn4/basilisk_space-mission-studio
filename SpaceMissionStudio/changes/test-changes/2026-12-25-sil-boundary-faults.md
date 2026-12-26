## SIL boundary faults (slice SW-14)

- New in `test_fil_schema.py`: a fault saves without its defaults and
  needs no criterion. Unknown kinds, bad signals and values a fault
  cannot use are refused.
- New in `test_sil.py`: on template 07, a bias acts from its start, and
  dropped steps are not sent. A stuck command changes the flight while
  the residuals stay 0, and noise repeats with its seed. Frozen, delayed
  and dropped inputs change the answers. A fault on a port the run lacks
  stops before the program starts.
