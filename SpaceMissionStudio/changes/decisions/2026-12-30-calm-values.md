## VAL-9: few values at first, the rest one click away (2026-12-30)

- **The owner**, 2026-12-30, on a picture of the two sheets: "this looks too
  crowded and chaotic". About 20 rows had the same weight, with headings and
  notes between them.
- **One card, two sections.** The spacecraft's name is on top, then "Orbit"
  and "Attitude". Closed, a section has the values that one looks at while
  the run plays: altitude and speed, and yaw, pitch and roll. They have fewer
  digits, so the numbers move less.
- **Open, a section has all values and all digits.** They are in groups with
  a heading each: osculating elements, quaternion, body rate. No value is
  gone.
- **A click on the section opens it**, wherever the click is. A drag still
  turns the view. `Shift+V` and **Show › Every value** open both. The app
  keeps the state of each section.
- **Definitions are in the tooltip** of each section and in the manual, no
  longer in rows of their own.
- **Without room**, an open second section goes beside the first, or is drawn
  closed. The user's choice stays as it is.
- **Copy values** and the state for the tests have all rows with all digits,
  also of a closed section.
- The card is drawn in C++, with the numbers (VAL-1). Python keeps only the
  menu entry and the setting.
