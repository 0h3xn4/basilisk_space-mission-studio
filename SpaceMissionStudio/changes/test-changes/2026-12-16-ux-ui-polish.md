## UX/UI polish (2026-12): spacing tokens

- `tests/gui/test_design_rules.py`: new `test_layout_gaps_come_from_the_spacing_tokens` (no bare pixel number in `setSpacing`, `setHorizontalSpacing`, `setVerticalSpacing`, `setContentsMargins` or `addSpacing` outside `gui/theme/`; 0 is allowed) and `test_every_spacing_token_is_on_the_grid` (every `SPACE` and `FORM_SPACING` value is a multiple of 4 px). No existing test changed.
