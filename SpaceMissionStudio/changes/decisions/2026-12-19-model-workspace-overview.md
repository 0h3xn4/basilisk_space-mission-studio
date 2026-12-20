## The Spacecraft model area's Overview, budgets and checks (MDL-1 to MDL-6, 2026-12-19)

Slice M-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.5 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19, which approves
the pages that move. No file format, command line or simulation result
changes.

- **MDL-1: the Equipment and Mass pages move; they do not show in two
  places.** Budgets › Equipment and Budgets › Mass are gone; Spacecraft
  model › Equipment list and Mass budget are the same `EquipmentPage` and
  `MassPage`, each under a spacecraft picker. The Budgets area keeps
  Power, Pointing and Propellant until their slices move them and X-1
  removes it. **Why:** the review folds Budgets into the workspaces
  (D-4), as the Pointing page did (AW-1); one place is easier to find
  than two.
- **MDL-2: Design Checks moves from Run to Spacecraft model › Design
  checks.** The Run area keeps Run, End of Life, Plan, Thermal, Pipeline,
  History and Log. `analyses.design_checks` keeps its id and its menu
  place and now leads to the new page. **Why:** WK-11 and WK-12: the
  checks are of the 3D model, and Run is about running.
- **MDL-3: the command ids stay.** `budgets.add_item` and
  `budgets.remove_item` keep their ids, keys (`Ctrl+Shift+N`, `Ctrl+Del`),
  menu (Tools › Budgets) and palette group, and their area is the
  Spacecraft model now. `budgets.copy_csv` (`Ctrl+Shift+C`) copies the
  Equipment list or Mass budget page while one is shown in the Spacecraft
  model area, and the Budgets page shown otherwise. A Problems entry or a
  trace of a `budgets.*` field (not a pointing one) opens Spacecraft
  model › Equipment list of its spacecraft. **Why:** the ids are in saved
  keyboard settings and in the docs; only where the commands lead
  changes.
- **MDL-4: the Overview computes nothing new.** Its row per spacecraft has
  the model's state ("Modelled", "No model", "Model problems"), the parts,
  the mass and centre of mass the model gives (`model3d.derive`), the
  facets, whether the spacecraft's values match the model
  (`model3d.stale_fields`: "Match", "Differ: ...", "Not applied") and the
  launcher check (`analyses.launcher.launcher_check`: "Fits",
  "Outside: N parts", "Over limits: N", "No launcher"). A status is a
  word with an icon, never a colour alone. **Why:** the same functions as
  the Problems panel's `model.stale` and `design.envelope_protrusion`
  checks and the Design checks page, so the numbers agree.
- **MDL-5: the pages fill from the scenario only while they are shown**
  (as the Budgets area, B-23), and the Overview reads mesh files through
  one `model3d.MeshCache` of its own. **Why:** deriving a mesh model and
  checking the launcher can take a while; an edit elsewhere should cost
  nothing.
- **MDL-6: the spacecraft picked on one page of the area is picked on the
  others** (Overview, Parts and the editor's pages, Equipment list, Mass
  budget). Design checks keeps its own list, because changing it there
  would drop the report shown. **Why:** the pages are one subject; moving
  between them should not change the spacecraft.
