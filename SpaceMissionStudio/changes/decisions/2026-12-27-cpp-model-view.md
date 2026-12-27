## The model editor's 3D views in C++ (CPP-10, 2026-12-27)

The model editor, the thermal viewer, the mesh workbench and the **Generate**
dialog share one 3D view (`gui/model_view_widget.py`). It was a web page with
Plotly. With it, the last 3D page that needs a web engine is gone from the
Linux package.

- **CPP-10 (the same figure, another painter):** the app still builds the
  figure of a model or of a temperature map (`model_figure`, `map_figure`).
  `gui/native_model_view.py` hands it to the C++ widget as plain data. The
  widget draws it with the renderer of the 3D view of a run (CPP-9).
- **What the user does comes back the same way.** A click names the part, the
  handle or the element. A camera that the user turned to stays while the
  model changes, and has the same numbers as on the web page.
- **Where it is used:** as for CPP-9, with the same library `sms_view3d`.
- **What looks different.** The size of the view's units follows the diagonal
  of the model's box, not the mean of its sides. So **Fit** shows a long, thin
  model as a whole. The numbers and names of the axes lie flat on the screen.
- **The 3D plots of Results too.** **Relative Motion** and **Libration Orbit**
  show their 3D figure in the same widget. It draws a surface of one colour,
  the title, and a legend whose entries hide and show. The native plots
  (CPP-8) draw the other views of these tabs.
- **What lies behind a face** is not found by the pointer. A line or a marker
  within 4 pixels of the pointer is found before the face behind it.
- **One display for all views.** Without a screen, all views share one EGL
  display. A view that closes leaves that display open for the others.
- **Tests.** `tests/gui/model_view.py` clicks and turns in both views, so the
  app's own tests cover both. CI runs them a second time with the library.
  `cpp/tests/test_native_model_view.py` and `cpp/tests/test_view3d.cpp` test
  what only the widget has. `cpp/tests/test_native_scenes.py` tests the 3D
  plots of Results.
