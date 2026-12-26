## The window stays usable during a calculation (2026-12-26)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_home_palette_run.py::test_a_confirmation_shows_the_theme_caution_sign_not_a_question_mark` | read the message icon's size from a bare `AppStyle`, and checked a real question box only when an earlier test had left the app's style | takes `app_look`, reads the size from the question box's own style, and always checks the box's sign and its size in pixels | the size comes from the style sheet now (decision RESP-2); the check is stricter |
