## Visual sweep (audit 2026-12 VS-01 to VS-17, 2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_facet_editor.py::test_table_keeps_every_digit` | the area cell's text `1.1929350596345136` | `1.19293505963`; the facet still reads back exactly | a cell shows 12 significant digits and saves the exact value (VS-02, DECISIONS VS-2) |
