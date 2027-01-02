## App preferences (PREF-1 to PREF-8, 2027-01-02)

- **New:** `tests/gui/test_preferences.py`: the values and their checks,
  the preferences file, the page (list, search, palette, narrow window),
  and what each preference does.
- **Changed:** `tests/gui/test_settings_page.py::test_the_settings_forms_share_one_label_column`
  counted three drop-down lists on the page; it has eleven now. Each of
  them still has to show its entries whole within the field width. The
  test puts each list back as it was.
