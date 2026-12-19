### Added

- **Numbers in the thermal 3D views** (thermal coherence review TC-05,
  slice S4). The 3D views of a thermal result showed colours but no
  numbers. Now the tab **3D model** of the **Thermal** page has:
  - a time bar with **Play** and **Pause** (Space), tied to the time
    cursor of the plots, the **Timeline** and **Results › 3D View**;
  - readouts beside the view: the time, sunlit or eclipse, the heaters'
    power, the hottest and coldest element, and each node's temperature
    now, its range over the run, its margin to the nearer limit, its
    status in words and its heaters;
  - labels in the view for the hottest and the coldest element, and
    labels you pin on a node (click an element) with its temperature
    now and its status;
  - each element's range over the run and its margin in its hover text.
- **Results › 3D View reads out the temperatures too**: the same
  readouts under the colour bar, at the time shown.

### Changed

- **One colour scale for both 3D temperature views** (TC-06). Results ›
  3D View used another scale and painted each part in its node's mean,
  so the same bus had two colours. Now it takes the bands, the palette
  and the range of the tab **3D model**, and draws each element of a
  meshed node in its own colour. **Auto range** now spans the case's
  coldest to hottest element over the whole run in every colour mode,
  so a colour means the same temperature at every time.
- **Show on 3D View** (and choosing a case's temperatures there) moves
  the camera from **Whole orbit**, where the spacecraft is a dot, to
  **Follow** the spacecraft.
