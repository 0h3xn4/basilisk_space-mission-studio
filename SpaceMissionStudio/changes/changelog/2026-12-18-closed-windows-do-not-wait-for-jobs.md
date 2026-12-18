### Fixed

- **Closing the 3D model editor during a long import no longer freezes
  the window.** The editor waited for the file read (a large STEP or
  OBJ file can take seconds) before it closed, and the whole window
  stopped answering until the read ended. Now the editor closes at once,
  and the read ends in the background without effect. The same applies
  to the editor's other slow steps and to the thermal Generate dialog.
