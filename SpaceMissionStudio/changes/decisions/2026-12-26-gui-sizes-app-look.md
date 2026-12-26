## STUDY-2: every GUI test that measures a size takes the app's look (2026-12-26)

**Context.** After STUDY-1 a second GUI test failed on Windows for the
same reason: it measured the look that earlier tests in its worker had
left. Which look that is depends on the order of the tests, so such
failures came and went one test at a time.

**Decision.** Each GUI test that compares a width, a height or a line
count with a limit takes the `app_look` fixture. That is the look the
app shows: the Fusion style, the Inter font and the theme's sheet. A
new test of this kind takes `app_look` too.

**Consequence.** These results no longer depend on the order of the
tests. They measure what a user of the app sees.
