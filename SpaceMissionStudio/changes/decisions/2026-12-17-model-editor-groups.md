## 3D model editor: groups of parts (2026-12-17)

Model editor review 2026-12, slice S12 (finding ME-11). New `model3d/groups.py` and `gui/model_groups_tab.py`; `model3d.model.placements` composes every part's pose.

| ID | Decision | Rationale |
|---|---|---|
| GR-1 | Groups are additive optional fields (`model.groups[]` with `name`, `position_b_m`, `rotation_deg`, `parent`; `parts[].group`), written only when set. No schema version step and no migration. | Burki's card asked for a schema step with a migration; the migration rules (`schema/migrations.py`) say additive fields with a default need none, as for D-01. Files without groups stay byte-identical and still open in 2.28; a file with groups is refused there with "unexpected field", never read wrongly. |
| GR-2 | A part's position and rotation are in its group's frame; a group's in its parent's frame (the body frame for none). Body pose = group chain composed outermost first. | The usual CAD assembly rule; moving a group moves its contents without rewriting them. |
| GR-3 | A part in no group takes exactly the old path (`rotation_matrix(rot)`, `position`), so every derived result is bit-identical for models without groups. | Checked over all 126 template derives (old and new code, fresh and cached). Golden files unchanged. |
| GR-4 | Putting a part in a group, taking it out, making, nesting and taking apart a group keep every part where it is in the body frame (values rounded to 10 significant digits, as the editor writes). | Grouping is organisation, not a move; a moved part would be a surprise. |
| GR-5 | A stowed pose of a part in a group is in the group's frame and is reframed with the part. | One rule for both configurations. |
| GR-6 | Moving the model's origin moves the parts in no group and the outer groups only. | The groups inside move with their parents; moving them too would move their parts twice. |
| GR-7 | Mirror copy of a group: the copy's frame is `M F L` (body reflection, group frame, the group's own y reflection) and everything inside is mirrored about its frame's own x-z plane, as `placement.mirrored` mirrors one part. Names swap `+plane` and `-plane`. | The exact mirror image with proper rotations only, nested groups included. |
| GR-8 | The placement helpers (turn, place against, point an axis, mirror) work on the body pose and write back in the group's frame. | The buttons mean the same for every part. |
| GR-9 | The parts list keeps model order (a row is a part's index); groups show as "in <group>" on the row and as a tree in the Groups tab. The filter hides rows, it does not reorder them. | Every editor action addresses parts by row; a tree in the list would change all of them. |
| GR-10 | Bulk edit is a **Selected parts** menu (an icon button beside the filter) with the flags, the material and the group; each choice is one undo step. Delete and Duplicate still act on the current part. | The editor's minimum height must stay within 416 px at 150 % (dialog fit test); a header button adds no row. |
| GR-11 | Known limit: an IDM-CIC re-import's origin shift and the launcher envelope read body-frame values through `placements`; the IDM import itself writes parts in no group. | IDM-CIC has its own assembly tree; mapping it to groups is a later slice. |
