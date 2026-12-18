## Links between two terminals (XL-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it` | the hub mass is set in 47 templates | in 48 templates | template 49 is new and sets it too |
| `gui/test_field_editability.py` | `EditorPage` knows no Links page; no page claims `LinkConfig` | `EditorPage` reaches `editor.links_page` as "links"; the new page "links" (template 49) claims `Scenario.links` and every `LinkConfig` field | the new fields need a form row (`test_every_field_has_a_page_or_a_reason`) |

New: `tests/test_links.py` (the light time against its closed form, the
Doppler shift, range and range rate on straight-line motion, the margin
against the link budget's equation, blocking by the central body, the
grazing altitude and the Moon, a ground end's pass, missing series, the
series names, the long-run data volume, validation, the schema 10 to 11
migration, references and renames) and `tests/gui/test_link_editor.py`
(every link field has a widget, template 49's links round-trip through
the editor, editing, adding and removing a link, renaming a spacecraft).
