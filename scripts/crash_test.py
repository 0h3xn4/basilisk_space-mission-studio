"""PROTOTYPE: a Fortran `stop` inside NEPTUNE, run in a spawned worker process.

Shows what the parent sees: exit code, no result, and whether the parent survives.
"""
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, "/tmp/neptune-build/proto")


def worker(case_path, out_path, conn):
    # Silence the library's console output at the file-descriptor level.
    log = os.open("/tmp/neptune-build/out/crash_worker.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    os.dup2(log, 1)
    os.dup2(log, 2)
    import nep_driver
    nep_driver.main(case_path, out_path)
    conn.send("done")


if __name__ == "__main__":
    c = json.load(open("/tmp/neptune-build/cases/tb_store.json"))
    c["settings"] = {"PAR_INT_METHOD": "2"}   # fixed-step Gauss-Jackson: library calls `stop`
    c["workdir"] = os.environ.get("CRASH_WD", "/tmp/neptune-build/work-crash")
    json.dump(c, open("/tmp/neptune-build/cases/crash.json", "w"))
    ctx = mp.get_context("spawn")
    parent, child = ctx.Pipe()
    t0 = time.perf_counter()
    p = ctx.Process(target=worker, args=("/tmp/neptune-build/cases/crash.json", "/tmp/neptune-build/out/crash.npz", child))
    p.start()
    p.join(60)
    got = parent.poll() and parent.recv()
    print(f"parent alive; worker exitcode={p.exitcode}; message={got!r}; elapsed={time.perf_counter()-t0:.2f}s")
    print("worker log tail:", open("/tmp/neptune-build/out/crash_worker.log").read()[-300:].replace("\n", " | "))
