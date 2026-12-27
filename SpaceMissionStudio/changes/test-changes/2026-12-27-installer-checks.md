## More checks of the Windows setup program (WIN-8, 2026-12-27)

- `tests/test_release_notes.py`:
  `test_the_notes_name_the_bundled_versions_and_space_weather_of_this_checkout`
  is now `test_the_notes_name_the_bundled_versions_and_the_data_left_out`.
  The notes listed data as part of the installers that the installers leave
  out (Q-02).
- The workflow "SpaceMissionStudio Windows installer" now also opens the
  main window of the installed app, as the release workflow does.
- The repeated full-suite runs of "SIL stress (Windows)" may take 180
  minutes, not 120. On 2026-12-27 three of six were stopped at 120 with no
  failed test. The suite has 11,552 tests there, and the longest run last.
