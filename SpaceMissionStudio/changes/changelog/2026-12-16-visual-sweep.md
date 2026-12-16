### Fixed

- **The Results area no longer scrolls sideways after a run** (visual sweep VS-01). The 3D View's control bar needed 1054 px, so every page of the **Results** area, Compare too, scrolled sideways with the Inspector open. The bar now puts its view choices on a second row when the page is narrow.
- **The facet table shows 0.64, not 0.6400000000000001** (VS-02). A cell shows at most 12 significant digits, numbers are on the right, and the normal's columns say `[-]`. An unedited cell still saves every digit.
- **The initial body rate shows its whole value** (VS-03). The three fields go under their label, each as wide as a single number, so a rate converted from rad/s is no longer cut.
- **Long tooltips wrap** (VS-04). A long plain tooltip was one line up to the screen's width; it now wraps at the width of the other long tooltips.
- **The thermal pages' Spacecraft choice says why it is empty** (VS-05). Before a run it reads "No run yet", on a run without a thermal model "No thermal model", and it is off in both cases.
- **The 3D View's camera choice reads "Camera" until a run is shown** (VS-06), instead of a blank field.
- **Smaller layout fixes** (VS-07 to VS-12). No dark mark in the corner between two scroll bars. Software › SIL runs and Settings › Firmware each show one empty state and one button. The device editor keeps the device choice under its heading, and Budgets table columns have room between their texts. The Mass source column, shown after an item is added, is no longer a few pixels wide. The Timeline's colour swatches stand apart from their check boxes.
- **More layout fixes** (VS-13 to VS-17). The Run mode menu shows no icon beside one mode. The Simulation mode choice shows its whole entry. Export Project's path fields show the start of the path, with the full path as tooltip. The ROE formation dialog's note sits right under its fields. The 3D page has no scroll bars before its style arrives.
