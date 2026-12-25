## Audit remnants: no import cycles, GUI tests through the controls (audit 2026-12 CQ-04, CQ-10, 2026-12-20)

Backlog package P13. The ratchets of F13 (#446) now stand at zero.

- **AR-1 The schema names the pointed items itself.** `schema.operations` checked an activity's
  equipment with `model3d.equipment.mounted_items`, the only upward import of `schema/`.
  `pointed_item_names(sc)` gives the same names from the records: an item has a boresight when its
  mount's boresight, else its default direction, is a non-zero vector (a rotation into a part's frame
  never makes a direction None, so the 3D model is not needed). **Why:** the schema stays the bottom
  layer; `tests/test_model_equipment.py` keeps the two equal for every template.
- **AR-2 The `config` package's `__init__` wires the registry.** It adds the declaration of the
  app's parameters and of the installed plugins (`registry.on_first_use`), and gives the models the
  registry's `value` and `default` (`models.bind`). **Why:** Python runs a package's `__init__`
  before any of its modules, so the wiring is always in place, and the registry, the models, the
  parameters and the plugins no longer import one another in a circle. The one upward import left is
  `config` to `plugins` (in `KNOWN_UPWARD`).
- **AR-3 Hand in rather than import back.** `long_run.run_segmented` takes `service_class` (the
  service passes `type(self)`); `tests/test_solar_degradation.py` passes it too.
- **AR-4 Small modules for what two modules share:** `model3d/part_frames.py` (part placements;
  `model3d/placement.py` already held the editor's placement helpers), `gui/mission_view_payload.py`
  (the 3D View's data, used by the live scene worker), `gui/restart.py` (Restart now). The old
  names stay importable from their former modules.
- **AR-5 GUI tests start a run as a user does.** `tests/gui/run_driver.py` presses Run with a real
  `RunWorker` whose thread does not start, and gives the worker; the test emits `finished_ok`,
  `failed`, `cancelled` or `progress`. `tests/gui/controls.press_ok` clicks a dialog's OK. **Why:**
  the window's connections are tested too, not only its handlers (UX-03's lesson).
- **AR-6 A handler whose control is off is reached as the user reaches it.** Where a test called a
  handler while its control was disabled (Export or Save PNG without a result, Generate with
  thermal off), the test now asserts that the control is off, or turns on what a user turns on.
