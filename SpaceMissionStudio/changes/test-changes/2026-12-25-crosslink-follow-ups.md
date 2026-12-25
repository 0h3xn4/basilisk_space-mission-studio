## Crosslink follow-ups (2026-12-25)

- `tests/test_links.py`: five new tests (a body-fixed antenna's pointing loss at 0, 15 and 90 deg; store-and-forward totals; the forwarding order and the store over a long run; the schema 19 checks and compact saving; link contacts as events with their trace) (XL-7 to XL-9).
- `tests/golden/49_relay_crosslinks_and_doppler.json`: nine link contact events (docs/changes.md, 2026-12-25).
- `tests/data/scenario_hashes.json`: recorded again for schema version 19 (each template's version line).
- `tests/test_trace.py::test_every_event_is_found_again_from_its_trace`: the made-up run also has a link contact, so it again has an event of every kind. Nothing is loosened.
- `tests/gui/test_link_editor.py::test_every_link_field_has_a_widget`: a boresight's components are edited by one widget each (`field[i]`), so the check compares field names without the index. Every field still needs a widget.
