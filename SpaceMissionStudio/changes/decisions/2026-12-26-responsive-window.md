## The window stays usable during a calculation (RESP-1 to RESP-3, 2026-12-26)

The owner reported that the app is very slow to use. Measured in a cloud
container (offscreen, 4 processors), the pages, tabs and forms answer in
5 to 50 ms with nothing else running. With a calculation in a worker
thread, one repaint of the window took 0.6 s to 4.8 s.

- **Decision RESP-1: Python hands its interpreter over after 0.1 ms, not
  5 ms** (`sys.setswitchinterval`, set by `gui.background_threads.install`).
  **Why:** Qt calls Python back many times in one repaint, and each call
  waited the full interval for the worker. Windows rounds a wait of 1 ms
  or more up to its timer's tick (up to 15.6 ms). Below 1 ms it does not
  wait at all. One busy worker keeps its speed; two busy at once lose about
  8 %, four about 21 %. 0.01 ms was tried and dropped: two busy workers
  lost 17 %.
- **Decision RESP-2: the app's style answers no question of Qt's drawing
  in Python.** `AppStyle.pixelMetric` and `styleHint` are gone. The style
  sheet had the combo box's rule already (`combobox-popup`), and it now
  has the size of a message box's icon (`icon-size`). **Why:** 346 of the
  399 calls into Python of one repaint of the Environment page were these
  two methods, for two constant answers.
- **Decision RESP-3: the thinning of a long line works on all stretches at
  once.** The points kept are the same, bit by bit. **Why:** the loop over
  5000 stretches took 70 ms for each line, on every update of a live plot.
