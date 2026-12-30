## Long form probes run in parts (CI-16, 2026-12-30)

- **Decision CI-16: a page whose form probe makes too many edits for one
  test is probed in parts.** `PARTS` in `tests/gui/test_field_editability.py`
  names them. Each part is a test case of its own, so the test workers
  share the parts out.
- A part names the tables it probes, and where needed their rows, or the
  sections of the spacecraft form it probes. The part "rest" probes every
  other widget. Between them the parts change each widget of the page
  once, and each claim of the page is proved by exactly one part.
- A part that proves none of the page's claims has no editability case,
  since that test would check nothing there. The field path test still
  probes it, so each widget's path is still checked.
- In the nightly crash loop of 2026-12-30 the two test runs took 63 and
  119 min of their 120. The tail was the probes of templates 33 and 34,
  430 to 757 s each on Windows.
- One field edit costs about 80 ms in the app here, under the 0.1 s a
  user notices. Template 33's case made about 2,200 edits, so the cost was
  the number of edits, not the app. The faces table alone took 554 edits.
- Templates 33 and 34 are split first. Template 33: the faces table, the
  rest of the thermal model section, and the rest. Template 34: the node
  tables in two parts by rows, the rest of the thermal model section, and
  the rest.
