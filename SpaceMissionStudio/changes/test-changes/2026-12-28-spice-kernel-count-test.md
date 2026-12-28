## test_multipleInterfaces counts from the kernels already loaded (2026-12-28)

`src/simulation/environment/spiceInterface/_UnitTest/test_multipleInterfaces.py`
no longer asserts that no kernel is loaded at its start (KRN-1). It counts the
kernels loaded then and checks that the count is back to that number at its
end. Steps 2 and 3 are unchanged. It failed before the change after
`test_scenarioStationKeepingMultiSat.py` in one process.
