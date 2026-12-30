## Form probes of templates 33 and 34 in parts (2026-12-30)

- `tests/field_probe.py`: a surface may say which widgets the probe
  changes (`keep`) and which rows of a table (`table_rows`). By default
  the probe changes every widget, as before (decision CI-16).
- `tests/gui/test_field_editability.py`: the cases `spacecraft_33` and
  `spacecraft_34` are now one case per part, such as
  `spacecraft_33-faces` and `spacecraft_33-thermal`. The claims checked
  are unchanged. A part that proves none of the claims has no editability
  case.
- `tests/gui/test_field_paths.py` probes each part, so every widget's
  path is still checked.
- New test: a part probes only its widgets and its rows. It failed before
  the change. Another new test checks that the parts prove each claim of
  their page once.
