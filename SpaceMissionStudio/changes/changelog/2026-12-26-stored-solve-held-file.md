### Fixed

- **A stored thermal solve reads even while a virus scanner checks it.**
  On Windows, another program such as a virus scanner can hold a file
  for a moment right after it is written. Showing a solve stored with
  its run then failed with "does not read". Now the app tries again for
  up to about a second (STORE-1).
