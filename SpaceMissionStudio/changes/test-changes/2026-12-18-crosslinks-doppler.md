## Links between two terminals (XL-1, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it` | the hub mass is set in 47 templates | in 48 templates | template 49 is new and sets it too |
| `gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | 48 template files | 49 | template 49 is new |
| `gui/test_home.py` (the filter test) | "6 of 48", then 48 cards | "6 of 49", then 49 cards | template 49 is new; "monte carlo" still finds the same six |
| `test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | 48 templates | 49 | template 49 is new |
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the Scenario tree's pages without Links | "Links" after the ground stations | the new Links page |
| `gui/test_dialogs_fit_the_screen.py` (`_FACTORIES`) | no entry for `link_editor.LinkEditorDialog` | an entry that opens template 49's first link | every dialog class needs one (`test_every_dialog_class_is_checked`) |
| `test_array_drive.py::test_the_step_to_11_only_sets_the_version` | a version 10 file migrates to version 11 | to `CURRENT_SCHEMA_VERSION` (12 now), the rest unchanged | `migrate` walks every step; links are schema 12 |
| `gui/test_field_editability.py` | `EditorPage` knows no Links page; no page claims `LinkConfig` | `EditorPage` reaches `editor.links_page` as "links"; the new page "links" (template 49) claims `Scenario.links` and every `LinkConfig` field | the new fields need a form row (`test_every_field_has_a_page_or_a_reason`) |

New: `tests/test_links.py` (the light time against its closed form, the
Doppler shift, range and range rate on straight-line motion, the margin
against the link budget's equation, blocking by the central body, the
grazing altitude and the Moon, a ground end's pass, missing series, the
series names, the long-run data volume, validation, the schema 11 to 12
migration, references and renames) and `tests/gui/test_link_editor.py`
(every link field has a widget, template 49's links round-trip through
the editor, editing, adding and removing a link, renaming a spacecraft).
