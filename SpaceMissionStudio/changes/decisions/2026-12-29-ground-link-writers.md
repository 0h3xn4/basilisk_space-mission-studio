## 2026-12-29: ground link, files for ground tools (GL-48 to GL-53)

Milestone 4 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-48. A writer returns texts, and the app writes them.** In the plan the
  writer wrote the files itself. Now one place checks that a path stays in
  the folder and that no file is lost, also for a plugin's writer.
- **GL-49. The app replaces only files that it wrote and that nobody
  changed.** `ground_link_files.json` has the SHA-256 of each. Another file
  in the way stops the call before it writes anything.
- **GL-50. A plugin adds a writer in the entry point group of today**
  (`spacemissionstudio.models`). A second group would need a second loader
  for the same thing.
- **GL-51. The files for Yamcs are one folder for all spacecraft**, with an
  instance template for each. It has no variables to fill in: the user types
  the name of the instance only.
- **GL-52. The paths in the files for Yamcs are full ones.** Yamcs works in
  the folder of its own package, so a relative path would point there.
- **GL-53. The limits for AIT are moved inward by the smallest step of a
  number** when a value on the limit is out of it. AIT allows the limit
  itself.
