## Copy as script on Compare and Monte Carlo (TR-135, 2026-12-26)

- New: `tests/gui/test_copy_as_script.py::test_the_copied_comparison_script_gives_the_compare_pages_figures`.
  Two runs of template 02 (0.05 day) are compared. The second run has a
  semi-major axis 50 km larger. The copied script runs in a new process.
  It must print each summary figure of both runs as the page has it
  (relative tolerance 1e-9). With one run ticked the button is off.
- New: `tests/gui/test_copy_as_script.py::test_the_copied_monte_carlo_script_gives_the_batchs_spreads`.
  The page shows a batch of template 25 (2 runs, 0.01 day). With another
  scenario open, the button is off. Then the batch's own scenario is
  given. The copied script must print the runs, the failed runs and the
  spreads at the end that the page shows (relative tolerance 1e-9).
- Changed: `test_the_button_makes_no_page_wider_and_goes_below_its_row_when_narrow`
  also checks the Compare and Monte Carlo pages.
