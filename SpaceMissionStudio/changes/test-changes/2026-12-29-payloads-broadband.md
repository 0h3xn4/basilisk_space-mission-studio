## A broadband antenna with several beams (2026-12-29)

- `tests/test_payload_broadband.py` (new): the pattern, the modulations and
  the speeds against published numbers, the colours, the areas on the
  ground, and a run with places.
- `tests/gui/test_payload_editor.py`: the new entry of the Add menu, and the
  drawing of the beams. `tests/gui/test_field_editability.py`: the fields.
  `tests/test_template_claims.py`: the claims of template 55.
- `tests/field_probe.py`: it knows the unit dB/K of a field name.
