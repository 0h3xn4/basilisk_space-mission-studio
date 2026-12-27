## The children that build the Results page are stopped by the test (2026-12-27)

- `tests/gui/test_run_worker.py::test_a_plot_built_while_a_worker_imports_pandas_waits_for_the_import`
  and `tests/gui/test_results_widget.py::test_the_figure_warm_up_loads_what_the_first_plot_needs`
  now use the marker pattern of decision F12-21. Their children build a
  `ResultsWidget`, which holds Qt WebEngine. On Windows, on 2026-12-27,
  the first child printed the right result and then ended with
  0xC0000005 at interpreter exit. What the two tests check is the same.
