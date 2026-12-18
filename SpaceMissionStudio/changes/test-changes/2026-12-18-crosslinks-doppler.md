## Links between two terminals (XL-1, 2026-12-18)

No existing test changes.

New: `tests/test_links.py` (the light time against its closed form, the
Doppler shift, range and range rate on straight-line motion, the margin
against the link budget's equation, blocking by the central body, the
grazing altitude and the Moon, a ground end's pass, missing series, the
series names, the long-run data volume, validation, the schema 10 to 11
migration, references and renames) and `tests/gui/test_link_editor.py`
(every link field has a widget, template 49's links round-trip through
the editor, editing, adding and removing a link, renaming a spacecraft).
