## Signal receiver (2026-12-29)

- `tests/test_payload_receiver.py` (new): the collisions, the reach and the
  link against Reports ITU-R M.2084 and M.2413, the area of a round beam and
  ALOHA against their formulas, and a region along a run.
- `tests/gui/test_payload_editor.py`: a new payload of each entry of the
  Add menu (before: of each kind) has numbers and no note. A receiver shows
  its regions after a run. `tests/gui/test_field_editability.py`: the fields
  of a receiver. `tests/test_template_claims.py`: the claims of template 55
  about its receiver.
