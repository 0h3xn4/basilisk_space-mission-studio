### Fixed
- **The app no longer risks a crash when the ground map draws for the first
  time.** The map draws in the background. Its first drawing and the
  window's could make the same part of Qt at the same moment, and a test
  ended with a crash there. The app now makes those parts at start-up
  (decision K44-19).
