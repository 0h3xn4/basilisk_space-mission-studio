## The visual review of January 2027 (LK-1 to LK-22, 2027-01-01)

Burki asked on 2027-01-01 for a full test of the app, with a better visual
appearance. About 900 pictures of every area, page, tab, dialog, menu and
empty state were taken and looked at, in Light and in Dark, at 1440 x 900, at
1280 x 720 and at two pixels per point. This list is what was changed. No
function, file format or result is changed. All of it holds in both looks of
the app: Qt with the style sheet, and the C++ style and pages.

- **LK-1. A group's title belongs to its fields.** It has 12 px over it and
  only the layout's margin under it, 33 px in all
  (`theme.GROUP_TITLE_HEIGHT`). Before, the check box of the first group on a
  page lost its upper edge. A group that is off is as high as its title.
- **LK-2. A label is level with its field.** A form's label stands at the
  middle of a field of one line, and at the first line of a higher one. In a
  row that wraps (`FlowLayout`), all items stand at the middle of the line.
- **LK-3. A list or a table in a stack of pages has the surface's colour,**
  and the text of a cell starts where its header's does.
- **LK-4. The icon of a button is 8 px from its text,** and a button that
  opens a menu has the chevron of a drop-down list.
- **LK-5. The Customize window.** It leaves out the lists of a detailed 3D
  model (parts, groups, joints, faces, equipment) and the facets that the
  model writes, because the 3D model editor has them. This extends decision
  SM-8, which did so for the parts. The other generated fields have pages for
  each section, and their units come from the whole end of the field's name.
  Before, `rate_deg_s` was shown in seconds.
- **LK-6. Badges have round ends.** Their radius was larger than half their
  height, and Qt then draws none.
- **LK-7. A page's scroll bar is at the window's edge,** not beside the text.
- **LK-8. The event kinds of the Timeline wrap.**
- **LK-9. An icon has the colour of the text beside it.**
- **LK-10. A template's card shows its satellite.** The pictures are the
  app's own, those of the satellite gallery. A test compares the 3D model of
  each template with the one in the picture. A picture is read when its card
  is first painted, so Home starts as fast as before. A dark theme has the
  new token `bg.picture` under it, as solar arrays are nearly black.
- **LK-11. Small screens.** At 1280 x 720 the icons of the side bar stand
  closer, so none needs a scroll bar. The play slider of the 3D View is at
  least 96 px long.
- **LK-12. Labels of the Sky View** take the first free place around their
  point, on a dark plate.
- **LK-13. `flow_layout.CappedColumn`** holds a form that is narrower than
  its page. In a plain column, Qt asks for the height at the page's width,
  where a text has fewer lines, and then cuts the last ones.
- **LK-14. A list without entries says "None".**
- **LK-15. The sections of the Run page** are 12 px further apart.
- **LK-16. A cell of the budgets shows nine digits.** Its editor, its
  tooltip, a copy and the files have all of them.
- **LK-17. The status bar's message** ends in "…" before the other entries.
- **LK-18. The 3D model editor.** The filter has a line of its own, and Add
  and Mirror copy have the frame of the buttons beside them.
- **LK-19. Icons in a field** stand at its middle.
- **LK-20. The sort arrow of a number's column** stands at the left edge, as
  the heading is right-aligned with its numbers.
- **LK-21. The commands of a debug run** have the frame of an area's commands
  (UI-11).
- **LK-22. A Monte Carlo tile** gives a spread below 10 m in metres. Files and
  reports keep kilometres.

**Not changed:** the bands of passes and of eclipses behind a plot have the
same grey, on purpose (SRelD K-46). The pictures come from Linux without a
screen. A Windows desktop was not available for this review.
