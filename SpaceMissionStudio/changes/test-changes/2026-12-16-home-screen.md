## Home screen review (2026-12-16)

Burki approved the review's changes on 2026-12-16 (decisions HOME-1 to HOME-8). These tests check the same thing as before; only how they reach the widget, or what they expect, follows the approved change. New tests are in `gui/test_home_start.py`.

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_main_window.py::test_check_autosave_recovery_user_accepts_restores_and_marks_dirty` | answered the modal box with Open | clicks the Recovered work card's **Restore** | HOME-5: the offer is a card on Home |
| `gui/test_main_window.py::test_check_autosave_recovery_user_declines_clears_file_and_leaves_editor_untouched` | answered the modal box with Discard | clicks the card's **Discard** | HOME-5 |
| `gui/test_landing_page.py::test_a_template_and_a_restored_autosave_open_a_scenario` | answered the modal box with Open | clicks the card's **Restore** | HOME-5 |
| `gui/test_mission_guide.py::test_the_templates_page_offers_a_blank_scenario_first` | Start from scratch was the Start column's first item | the start card (Continue or Start here) comes before New blank scenario | HOME-1 |
| `gui/test_primary_action.py::test_home_has_its_own_primary_only_while_nothing_is_open` | Home's accent was Open template | Home's accent is the start card's button | HOME-2 |
| `gui/test_settings_page.py::test_the_settings_forms_share_one_label_column` | two visible choice boxes | three (Layout › At start), each checked the same way and reset after | HOME-6 |
| `gui/test_home.py::test_the_start_up_question_is_a_card_on_home_not_a_dialog` | the card showed at every start; waited 5 s | `reference_data.needs_attention` patched to True (a file is missing); waits up to 60 s for the files' read | HOME-4: the card asks only when a file needs it, after the read in its worker. `gui/test_home_start.py` checks that it stays hidden when nothing needs it |
