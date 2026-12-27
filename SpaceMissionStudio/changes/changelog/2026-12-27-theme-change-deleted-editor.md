### Fixed

- **A theme change no longer logs an error for an editor that is gone.**
  A page that builds itself again for the new theme can delete a text
  editor. The app still told that editor of the change, and the error stopped
  the rest of the pages from taking the new theme.
