"""Probe only (never merged): print SPICE's kernel count after each test, before and after gc.collect()."""
import gc


def pytest_runtest_teardown(item, nextitem):
    from Basilisk.simulation import spiceInterface

    before = spiceInterface.countKernelsLoaded()
    gc.collect()
    print(f"\nKERNELS {before} then {spiceInterface.countKernelsLoaded()} after gc.collect(), after {item.nodeid}",
          flush=True)
