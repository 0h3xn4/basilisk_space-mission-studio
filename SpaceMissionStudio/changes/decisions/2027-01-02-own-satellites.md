## The user's own satellites in the gallery (OWN-1 to OWN-7, 2027-01-02)

The gallery had the satellites of the templates only (GAL-1 to GAL-8). A
user who built a satellite had to copy the whole scenario to use it again.

- **Decision OWN-1: a saved satellite belongs to the user, not to a
  scenario.** It is in `~/.spacemissionstudio/satellites/<key>/`. The
  scenario format has no new field and no schema step, and no result
  changes: a scenario that is made with the satellite has its own copy.
- **Decision OWN-2: the satellite is saved as an ordinary scenario file
  with one spacecraft.** Thus the migrations and the checks of scenarios
  read a satellite of an older version, and the app can open the file.
  `satellite.json` beside it has what the gallery shows without reading
  the model. It takes its place last, so that a save that fails leaves no
  half satellite, and one that was to be replaced stays as it was.
- **Decision OWN-3: what belongs to the mission is not saved.** This is
  the list of the gallery's own satellites: the orbit, the maneuvers,
  station keeping, and the settings of the ground link and of NASA cFS. A
  pointing mode that needs a ground station or another spacecraft is left
  out, because the new scenario does not have them. Payloads belong to the
  scenario in the file format, so they are not saved.
- **Decision OWN-4: the gallery offers the dynamics step that the
  satellite flew with**, for the reason of GAL-7: moving parts and
  controllers can be unstable with a longer one.
- **Decision OWN-5: imported 3D files are copied two times.** A save to
  the gallery copies them there, each in a folder named after its content.
  A save of a scenario that uses the satellite copies them beside the
  scenario, as it does for a satellite of the app (SAF-1). Thus a saved
  scenario does not need the gallery. The files that a mesh reads go with
  it in each copy. They were left behind before.
- **Decision OWN-6: the same name replaces.** The button then says
  **Replace**, and a line says what happens. A spacecraft that was made of
  one's own satellite offers its name again, so that "add, change, save"
  improves the satellite. There are no versions: another name keeps both.
- **Decision OWN-7: the picture is drawn at the save, from the side that
  the user turned to.** The C++ 3D view draws it, as it draws the pictures
  of the app's satellites. Without that view, or without a 3D model, the
  satellite is saved without a picture and the gallery shows a sign. The
  save runs in the window's thread, because the view draws there: 0.28 s
  for a model of 222 parts, above the 0.05 s of the design rules, one time
  per save.

Left out: a button that writes one satellite to a file for another
computer. A scenario or a project file takes it there, and **Save to
gallery...** puts it into the gallery of that computer.
