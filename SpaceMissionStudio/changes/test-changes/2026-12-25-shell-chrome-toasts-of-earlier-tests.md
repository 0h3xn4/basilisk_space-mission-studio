## Shell chrome tests: each starts with no toast of an earlier one (2026-12-25)

`test_shell_chrome.py::test_the_new_scenario_toast_covers_no_guide_link`
timed out in its 2 s wait on loaded machines, and passed alone. It
failed on develop eae4f41 (test 4/4), in PR 545's CI and in a local full
suite. It was not the
load. The module's tests share one window, and a toast stays for 2.6 s
or more. In CI's order, the status bar test had reported an export: a
toast 166 px tall, with its long path. The fixture had also opened a
scenario twice.

With the new toast, the stack of four found no place free of the page's
controls. So it stayed at the bottom, as designed, until the older ones
went. In that run a column of the page's guide was 1 px wider, which moved
Go to Ground stations under the stack. The CI worker's last 40 tests and
the toast test, run in that order, failed every time. Narrowed to the
templates editor test, the status bar test and the toast test. A toast
shown alone moves off the button as the app intends.

- The `window` fixture hides the toasts still showing on the module's
  window before each test. The toast test itself is unchanged.
- New `test_a_test_starts_with_no_toast_of_an_earlier_one` leaves the
  export report showing and checks that the fixture gives a window with
  no toast. It fails without the change.
- No app code changes.
