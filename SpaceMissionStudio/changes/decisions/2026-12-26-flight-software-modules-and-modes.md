## Modules and pointing modes of a spacecraft's flight software (SW-22, 2026-12-26)

- **FCM-1 One optional section, `flight_software`, on the spacecraft.** It
  is written only when it says something. An absent or empty section gives
  the same run, bit for bit.
- **FCM-2 The order of the list is the wiring.** Each input takes the
  newest earlier message of its type. This covers each chain that the
  catalogue can make, and needs no editor for connections.
- **FCM-3 Eight modules of Basilisk, unchanged.** `inertial3DSpin` is left
  out: its first-order integration drifts. The attitude estimators are
  left out: the app does not build the sensor chains that they need.
- **FCM-4 The mode manager is a Python module of the app.** All guidance
  runs, and the manager passes on the one in force. Such a spacecraft has
  no C export and does not fly in SIL, and both say so. The alternative, a
  C module, would need a build step for each installation.
- **FCM-5 Reference modules act on the spacecraft's own mode only.** A
  further mode has its own settings for its attitude.
- **FCM-6 The read-outs use the loop that flies.** Control margins, the
  wheel jitter and the slew planner work out K and P of the steering law
  and its servo near zero error, with the feed-forward. A test compares
  them with Basilisk's modules.
- **FCM-7 The page is in the Software area, not in the spacecraft's form.**
  The form gives the pointing mode. The page needs three tables, and the
  form has no room for them.
- **FCM-8 One schema step, 36, for the three new optional parts.** They
  are `flight_software`, the commands of a SIL run and a firmware
  project's own build commands. An older app refuses a file with any of
  them, so the version tells which files it cannot read. The step only
  sets the version. The `firmware` section's own version stays 1.
