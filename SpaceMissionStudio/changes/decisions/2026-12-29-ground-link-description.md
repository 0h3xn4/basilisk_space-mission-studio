## 2026-12-29: ground link, the description, its file and the extension (GL-21 to GL-29)

Milestone M1 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-21. The packets of the ports keep their order and names.** They are
  those of the export's `icd.xtce.xml`, in layout 2. The export's own file
  keeps layout 1, byte for byte.
- **GL-22. The description comes from the built simulation, not from the
  scenario alone.** Thus a packet exists exactly when the run has the part,
  and the link gets the place of each value from the same reading. The
  build takes about 0.1 s.
- **GL-23. A flight software that the export cannot take has no packets of
  ports.** The reason is kept, so the app can show it. The state packets
  exist.
- **GL-24. The direction of the Sun is that of the navigation message.** No
  message of the simulation gives it alone. The results use the same
  message. A run without an attitude flight software has the illumination
  only.
- **GL-25. The packet of the wheels has no commanded torque.** The torque
  message of the flight software is a packet of a port already. A second
  copy could differ when the wheels limit it.
- **GL-26. A value on its limit is an alarm**, except the lowest planned
  charge of the battery, which the plan allows.
- **GL-27. The warning fraction is a parameter of the app**
  (`ground_link.warning_fraction`, 0.9), as each rule of the app is.
- **GL-28. The extension is a folder beside the five C++ libraries**
  (`_native/ground_link`), with a build of its own: it needs Python and no
  Qt. `build_core.sh` makes it for both installers. Its tools are pinned with
  hashes and are in no package. On Windows, SWIG and NumPy come from MSYS2.
  On Linux it uses the system's `libstdc++`, as Basilisk does. One small file
  lets it load with that of GCC 12. An install from source has no ground
  link, because NP-1 allows no version in Python. An independent reader
  (`space-packet-parser`, a tool of CI) reads the packets of all templates.
- **GL-29. A quaternion has its vector part first and its scalar last**, `q1`
  to `q4`, as Markley and Crassidis write it (the owner, 2026-12-29). One
  message of Basilisk has a quaternion, that of the star tracker, with the
  scalar first. The link changes the order of its packet. This is the one
  exception to GL-21. A test finds each new message with four numbers.
