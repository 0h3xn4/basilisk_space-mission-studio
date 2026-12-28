"""Probe only (never merged): print SPICE's kernel count when it changes after a test."""
_last = [None]


def pytest_runtest_teardown(item, nextitem):
    from Basilisk.simulation import spiceInterface

    count = spiceInterface.countKernelsLoaded()
    if count != _last[0]:
        print(f"\nKERNELS {count} after {item.nodeid}", flush=True)
        _last[0] = count
