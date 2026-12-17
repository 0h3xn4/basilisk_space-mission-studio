# STEP test files

`boxes_mm.step` is a hand-written ISO 10303-21 file (AP214, automotive
design schema) with two products, each a manifold solid B-rep box, in
millimetres: "bus" (1000 x 800 x 600 mm at the origin) and "boom"
(2000 x 100 x 100 mm, from x = 1000 mm). The STEP reader tests
(`tests/test_mesh_files_step.py`) read it through the optional STEP
reader (cascadio).
