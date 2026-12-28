## Detailed satellites for the templates (SM-1 to SM-11, 2026-12-28)

The owner found the 3D models too simple in shape and in content
(2026-12-27). On 2026-12-28 the owner saw one new model with its changed
results and chose "Yes, build the rest like this". Every template, each
new spacecraft and the spacecraft presets now have a detailed satellite.
These decisions replace MDL-1 and the part of MDL-2 about the hidden
"internal equipment" block.

- **SM-1 (what a satellite is made of):** the project's own modular bus of
  sandwich panels on shelves and corner posts. On it are solar wings with
  yoke and hinges, blankets, radiators, heat pipes, a separation ring and
  the harness. Each unit has its own size, place and mass. No block stands
  for units that are not modelled. The bus panels weigh 10 to 30 % of the
  dry mass. Four small trim masses put the centre of mass where the
  template needs it.
- **SM-1, sources:** the designs are the project's own and copy no real
  satellite. `kit.PUBLISHED` has the size and the mass that a manufacturer
  or an agency publishes for each kind of unit, with the page.
  `docs/sources.md` lists the pages. The code calls a size without a
  source an estimate.
- **SM-2 (the list and the model agree):** some templates have an
  equipment list. There, the parts of the 3D model weigh what the list
  says, item by item. The list then counts no mass a second time
  (`mass_in_model`). Template 23's list held its own mass before.
- **SM-3 (which parts act in a run):** only the bus, the panels of the
  wings and the large payload parts are in the surface model. Drag and
  sunlight act on those. The small parts are drawn and have mass, but add
  no facet, so a run is not slower. No scenario field and no shape is new.
- **SM-4 (no Earth hardware far from the Earth):** satellites in
  geostationary orbit, at Mars, at Eros and at L2 carry no torque rods.
  Those at Mars, Eros and L2 have no GNSS receiver either.
- **SM-5 (a drawn cover does not shade):** a blanket, the cells of a panel
  or the tape of a radiator is the face under it. Such a
  cover is not in the surface model, and lies within 25 mm over a face
  that is. It no longer blocks the light of that face,
  nor a view. A part beside a face still shades.
- **SM-6 (Generate on a detailed model):** a model of up to 40 parts with
  mass gets one thermal node per part, as before. In a larger model, each
  part of the surface model gets a node, and each group of the other parts
  gets one. That gives 5 to 20 nodes instead of hundreds. These are the
  proposals of the Generate dialog. Every choice can be changed.
- **SM-7 (the mass properties of a shape are kept):** the checks after each
  edit work out the mass properties of every part again. With 200 parts
  that took 40 ms per spacecraft. The app now keeps the result for a shape
  with the same size and mass, so it takes 14 ms. The numbers are the
  same.
- **SM-8 (what Customize offers for a detailed model):** the dialog showed
  every number of each part. With 240 parts that is about 5000 numbers,
  and the dialog took 11 s to open. Now it leaves out the parts of a model
  with more than 40 parts. The page of the spacecraft tells how many parts
  there are, and that the 3D model editor changes them. All other settings
  stay in the dialog.
- **SM-9 (the temperature map shows the face under a cover):** the blankets
  and the cells of a detailed satellite hid most colours of the map.
  The map, the preview of Generate and the temperatures in Results › 3D
  View now leave out the parts that SM-5 calls covers. The thermal model
  and its results stay the same.
- **SM-10 (one round of checks builds each model once):** the detailed
  satellites made the checks after an edit slow. They took up to 205 ms
  (template 32), and about 10 ms before. They placed all parts again for each mounted item,
  and built the model once more for the thermal checks. Now each is done
  once for a round. The key of the kept results is made without a copy of
  every value. The checks take 16 to 48 ms, and every finding, position and
  mass is the same to the last bit.
- **SM-11 (solar array drive mechanisms):** the wings of template 51 hang
  on drives that are parts of the model. wing-1 has a one-axis drive with
  a slip ring. It stands on four legs and turns a yoke. wing-2 has two
  small drives. The first turns a boom, and the second sits in the root of
  the wing and tips it.

  The sizes and masses of the drives are published
  (`docs/sources.md`). The stand, the yoke, the boom and the split of a
  drive's mass over its parts are estimates.

  Rationale: the owner asked for a satellite with a dedicated drive
  mechanism on 2026-12-28. Template 51 already has arrays that follow the
  Sun. The drives stand outside the bus, so they can be seen, and the tank
  keeps its place inside. The roots of the wings move out by 0.45 m for
  them, which changes the results (`docs/changes.md`). The mass of the
  drives, the yoke and the boom stays with the body. The run takes it at
  the drive's angle 0.

  Two joints name each array, one along the drive's axis and one along the
  hinge line. For a two-axis drive, the parts that only the first one
  carries turn in the view and do not tip. An array with one joint moves
  as before. The glTF export for STK takes the panels of the inner joint.
- **K44-17 (garbage collection in the window tests):** the fixture that
  collects garbage on the GUI thread only now covers a whole test file.
  Rationale: pytest makes a file's shared window before the fixtures of its
  first test. The workers of that window could still free a widget of an
  earlier test. The app is not affected, because it does this from its
  start.
