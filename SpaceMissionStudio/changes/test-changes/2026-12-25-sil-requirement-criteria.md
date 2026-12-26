## SIL requirement criteria (slice SW-11)

- New in `test_fil_schema.py`: SIL criteria read, save in their compact
  form and follow a rename. Signals, metrics and scales of the bench are
  refused, as are an unknown spacecraft, an empty list and a second
  entry.
- New in `test_sil.py`: the criteria judge a run of template 07. The
  pointing error matches the guidance message, the report keeps the
  verdicts, and a failed criterion gives exit status 5.
- New in `gui/test_sil_widgets.py`: the verdict table shows the overall
  verdict and one row per criterion above the tabs, and hides without
  criteria.
