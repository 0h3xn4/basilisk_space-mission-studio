## STUDY-1: Thermal page sizes are measured in the app's own look (2026-12-26)

**Context.** The Thermal page width test failed now and then: 739 px on
Linux and 914 px on Windows, against a limit of 680 px. The test
measured the font and style that earlier tests in its worker had left.
In the app's own look the page was 742 px wide, so the limit only held
in Qt's plain look.

**Decision.** The three tests that measure the page take `app_look`.
The goal seek row of the Studies tab is split in two, as the
correlation row was before. The page is now 656 px wide at its least
in the app's look on Linux, under the 680 px limit. Windows measures
its own fonts, so its limit is the 740 px window of the geometry test.

**Consequence.** The result no longer depends on which tests ran first
in the worker. A row that makes the page too wide fails the test on
every run.
