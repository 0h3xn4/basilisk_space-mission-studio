### Changed

- **The model editor's 3D view answers at once on Linux.** Its 3D view
  is now drawn in C++, not in a web page. The same goes for the 3D views of
  the **Thermal** area, of the **Generate** dialog, and of **Relative Motion**
  and **Libration Orbit** in **Results**. The view turns, zooms
  and names what is under the pointer without a delay.

  Choosing a part draws the view again in a few milliseconds. The description
  of the view is no longer checked by the plotting library first.

  The bar over the view, its keys and its menus are the same. **Fit** now
  also shows a long, thin model as a whole. The Windows setup and an install
  from source show the web page, as before (CPP-10).
