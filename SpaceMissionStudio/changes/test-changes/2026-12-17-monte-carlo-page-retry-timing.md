## Monte Carlo plot page retry: the test says when the retry runs (2026-12-17)

- `tests/gui/test_monte_carlo_results_widget.py`,
  `test_a_page_the_web_view_still_holds_is_deleted_a_little_later`:
  the nightly Windows stress run 50010521031 (develop a2e834f) failed
  with `plot._stale == [first]` found `[]`. On the slow runner the
  250 ms retry timer of `InsightPlot` (`_RETRY_MS`) fired before the
  test checked, so the page was already deleted. The test now sets the
  timer's interval to one hour right after it makes the plot, checks
  that the first delete failed and that the retry timer is active, then
  sets the interval to 0 and starts the timer, and waits until only the
  newest page is left and nothing waits for a retry. The timer itself
  still runs the retry, so the test still proves that the timer is
  connected to `_remove_stale`. The app does not change.
- Evidence: with `_RETRY_MS = 0` (a slow runner, made certain) the old
  test failed 3 times in 3 runs with the CI message; the new test passed
  15 times in 15 runs with it and 15 in 15 without it. With
  `_remove_stale` replaced by a function that does nothing, the new test
  fails. No check was removed and no check is weaker.
