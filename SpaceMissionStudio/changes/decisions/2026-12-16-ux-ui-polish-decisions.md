## UX/UI review: the owner's decisions (2026-12)

The owner took the five recommendations of the UX/UI review (2026-12-16,
"yes as per your recommendations").

- **UXP-4 Six type sizes stay.** The brief asks for two or three; each of
  the six sizes (11 caption, 12 small and table, 13 body, 15 section, 18
  page, 22 display) has one role, and tests pin them.
- **UXP-5 One Export... menu on Results › Plots.** Export CSV..., Save
  PNG..., Save SVG... and the Export all submenu (PNG or SVG with CSV,
  Reproduction bundle..., CCSDS ephemeris (OEM)...) are the entries of
  one button's menu, as Run › Thermal's Save... (UI-44). The entries keep
  their names, so the manual's words still find them; the paths now read
  "Results › Plots › Export... › ...". The attributes `export_button`,
  `save_png_button` and `save_svg_button` are the menu's actions, and
  `export_all_button` is the submenu's action, which turns the submenu on
  and off as a whole.
- **UXP-6 A sequential colour scale for temperatures.** Plasma (Plotly's
  "Plasma", matplotlib's plasma) replaces the reversed RdBu: absolute
  temperatures have no natural middle, and a diverging scale's white
  centre read as one. Plasma is perceptually uniform, rises in lightness
  with temperature and holds no grey, so the grey of a part in no node
  stays distinct. Display only: no result or exported file changes.
- **UXP-7 The Inspector stays as it is** when it shows no field: the
  user opens it on purpose.
- **UXP-8 Command names in sentence case** come in a separate pull
  request (menus, the shortcut table and the manual change together).
