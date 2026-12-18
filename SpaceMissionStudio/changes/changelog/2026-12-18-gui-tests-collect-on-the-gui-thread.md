### Fixed

- **Closing the Generate dialog starts no new preview.** A change made
  just before Generate or Cancel left the preview's timer running. Its
  preview then started in the closed dialog, and the window waited for
  it. Now the dialog stops the timer and drops the results it no longer
  needs when it closes.
