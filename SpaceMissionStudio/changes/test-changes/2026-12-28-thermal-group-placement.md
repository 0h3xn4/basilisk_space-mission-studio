## Meshed parts of a moved group (2026-12-28)

New test, no old test changed:
`tests/test_thermal_mesh.py::test_a_part_in_a_moved_group_is_meshed_where_it_sits`
(MG-1). It fails without the fix: the elements lie at the body's origin.
