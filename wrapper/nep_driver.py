"""PROTOTYPE ONLY: drive the NEPTUNE wrapper through ctypes in one process.

Usage: python nep_driver.py case.json out.npz
The case JSON has: settings (key -> string), mjd0, mjd1 (UTC MJD), r_km, v_km_s,
cov (6x6, GCRF, km and km/s), step_s, mode ("store" | "chunks" | "steps"),
chunk_s (for "chunks"), workdir.
"""

import ctypes
import json
import os
import sys
import time

import numpy as np

LIB = os.environ.get("NEP_LIB", "/tmp/neptune-build/proto/libsms_neptune.so")
DATA = os.environ.get("NEP_DATA", "/tmp/neptune-build/neptune-tag/work/data")

DEFAULTS = {
    "RUN_ID": "sms",
    "OPT_PROGRESS": "OFF",
    "GEOPOTENTIAL": "0",
    "ATMOSPHERE": "OFF",
    "HORIZONTAL_WIND": "OFF",
    "SUN": "OFF",
    "MOON": "OFF",
    "SRP": "OFF",
    "ALBEDO": "OFF",
    "SOLID_TIDES": "OFF",
    "OCEAN_TIDES": "OFF",
    "MANEUVERS": "OFF",
    "OPT_GEO_MODEL": "2",
    "OPT_ATMOSPHERE_MODEL": "2",
    "OPT_HARMONICS": "OFF",
    "OPT_SHADOW": "CONICAL",
    "OPT_SRP_CORRECT": "OFF",
    "COVARIANCE_PROPAGATION": "OFF",
    "COVARIANCE_GEOPOTENTIAL": "0",
    "COVARIANCE_DRAG": "OFF",
    "COVARIANCE_SUN": "OFF",
    "COVARIANCE_MOON": "OFF",
    "COVARIANCE_SRP": "OFF",
    "CORRELATION_MATRIX": "OFF",
    "OPT_EOP": "ON",
    "OPT_PN_LOOKUP": "ON",
    "OPT_SAT_PROPERTIES": "1",
    "PAR_MASS": "100.0",
    "PAR_CROSS_SECTION": "1.0",
    "PAR_CDRAG": "2.2",
    "PAR_CREFL": "1.3",
    "OPT_AP_FORECAST": "15",
    "OPT_SOL_FORECAST": "150.0",
    "PAR_REENTRY": "50",
    "OUTPUT_FILES": "OFF",
    "PAR_INT_METHOD": "1",
    "PAR_INT_RELEPS": "1.d-10",
    "PAR_INT_ABSEPS": "1.d-11",
    "PAR_INT_COV_STEP": "60.d0",
    "PAR_INT_COV_METHOD": "2",
    "OPT_INT_LOGFILE": "OFF",
}


def main(case_path, out_path):
    out_path = os.path.abspath(out_path)
    case = json.load(open(case_path))
    workdir = case["workdir"]
    os.makedirs(os.path.join(workdir, "output"), exist_ok=True)
    os.makedirs(os.path.join(workdir, "input"), exist_ok=True)
    if not os.path.exists(os.path.join(workdir, "data")):
        os.symlink(case.get("paths", {}).get("PATH_DATA", DATA), os.path.join(workdir, "data"))
    os.chdir(workdir)
    lib = ctypes.CDLL(LIB)
    d = ctypes.c_double
    lib.smsn_set_initial.argtypes = [d, d, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
    lib.smsn_step.argtypes = [d, d, ctypes.c_int, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
    lib.smsn_get_stored.argtypes = [ctypes.c_int, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d),
                                    ctypes.POINTER(d)]
    lib.smsn_error.argtypes = [ctypes.c_char_p, ctypes.c_int]

    def check(code, what):
        if code != 0:
            buf = ctypes.create_string_buffer(512)
            lib.smsn_error(buf, 512)
            raise RuntimeError(f"{what}: NEPTUNE error {code}: {buf.value.decode(errors='replace').strip()}")

    check(lib.smsn_create(os.path.join(workdir, "neptune.log").encode()), "create")
    settings = dict(DEFAULTS)
    settings.update(case.get("settings", {}))
    step = float(case["step_s"])
    mode = case["mode"]
    settings["OUTPUT_STEP"] = str(step)
    settings["OPT_STORE_DATA"] = str(step) if mode in ("store", "chunks") and not case.get("no_store") else "0.0"
    paths = {
        "PATH_DATA": DATA, "PATH_INPUT": os.path.join(workdir, "input"),
        "PATH_OUTPUT": os.path.join(workdir, "output"),
        "FILE_SOLMAG": "fap_day.dat", "FILE_SOLMAG_MONTHLY": "fap_mon.dat",
        "FILE_QDGRID": "apexgrid.dat", "FILE_DWIND": "dwm07b_104i.dat",
        "FILE_HWIND": "hwm071308e.dat", "FILE_EOP": "eop19620101.txt",
    }
    paths.update(case.get("paths", {}))
    settings.update(paths)
    for k, v in settings.items():
        check(lib.smsn_set(k.encode(), str(v).encode()), f"set {k}={v}")
    mjd0, mjd1 = case["mjd0"], case["mjd1"]
    r = (d * 3)(*case["r_km"])
    v = (d * 3)(*case["v_km_s"])
    cov = (d * 36)(*np.asarray(case["cov"], float).ravel())
    check(lib.smsn_set_initial(mjd0, mjd1, r, v, cov), "set_initial")
    lib.smsn_set_coeff.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, d]
    for kind, nn, mm, val in case.get("coeffs", []):
        lib.smsn_set_coeff(kind, nn, mm, val)
    t0 = time.perf_counter()
    check(lib.smsn_init(), "init")
    t_init = time.perf_counter() - t0
    if case.get("dump"):
        lib.smsn_dump(case["dump"].encode())
    ro, vo, co = (d * 3)(), (d * 3)(), (d * 36)()
    t0 = time.perf_counter()
    mjds, rs, vs, cs = [], [], [], []
    span_s = (mjd1 - mjd0) * 86400.0
    if mode == "store":
        check(lib.smsn_step(mjd0, mjd1, 1, ro, vo, co), "propagate")
    elif mode == "chunks":
        chunk = float(case["chunk_s"])
        reset_each = bool(case.get("reset_each", False))
        n = int(round(span_s / chunk))
        prev = mjd0
        m = d()
        for i in range(1, n + 1):
            nxt = mjd0 + i * chunk / 86400.0
            reset = 1 if (i == 1 or reset_each) else 0
            check(lib.smsn_step(prev, nxt, reset, ro, vo, co), f"chunk {i}")
            nstored = lib.smsn_n_stored()
            first = 1 if (i == 1 or not reset_each) else 2
            start = first if reset_each else len(mjds) + 1
            for k in range(start, nstored + 1):
                check(lib.smsn_get_stored(k, ctypes.byref(m), ro, vo, co), f"get {k}")
                if mjds and m.value <= mjds[-1] + 1e-9:
                    continue
                mjds.append(m.value)
                rs.append(list(ro))
                vs.append(list(vo))
                cs.append(list(co))
            prev = nxt
    elif mode == "steps":
        targets = case.get("mjds") or [mjd0 + i * step / 86400.0 for i in range(1, int(round(span_s / step)) + 1)]
        if targets and abs(targets[0] - mjd0) < 1e-12:
            targets = targets[1:]
        n = len(targets)
        prev = mjd0
        mjds.append(mjd0)
        rs.append(list(case["r_km"]))
        vs.append(list(case["v_km_s"]))
        cs.append(np.asarray(case["cov"], float).ravel())
        for i in range(1, n + 1):
            nxt = targets[i - 1]
            check(lib.smsn_step(prev, nxt, 1 if i == 1 else 0, ro, vo, co), f"step {i}")
            mjds.append(nxt)
            rs.append(list(ro))
            vs.append(list(vo))
            cs.append(list(co))
            prev = nxt
    t_prop = time.perf_counter() - t0
    if mode == "store":
        m = d()
        for i in range(1, lib.smsn_n_stored() + 1):
            check(lib.smsn_get_stored(i, ctypes.byref(m), ro, vo, co), f"get {i}")
            mjds.append(m.value)
            rs.append(list(ro))
            vs.append(list(vo))
            cs.append(list(co))
    np.savez(out_path, mjd=np.array(mjds), r=np.array(rs), v=np.array(vs),
             cov=np.array(cs).reshape(-1, 6, 6), t_init=t_init, t_prop=t_prop)
    print(f"OK points={len(mjds)} init={t_init:.3f}s prop={t_prop:.3f}s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
