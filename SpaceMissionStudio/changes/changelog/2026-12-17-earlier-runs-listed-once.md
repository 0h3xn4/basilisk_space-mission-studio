### Fixed

- **The runs of earlier sessions are listed once.** The window reads
  them in a worker. When a run ended, or the window closed, before the
  worker's result was handled, the window read them itself. The
  worker's result came after that and listed every earlier run a
  second time. Now the late result changes nothing.
