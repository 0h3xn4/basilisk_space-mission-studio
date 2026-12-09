"""PROTOTYPE: inspect the stored-ephemeris counter across consecutive calls."""
import ctypes, json, os, sys
sys.path.insert(0, "/tmp/neptune-build/proto")
import numpy as np
import nep_driver as nd
case = json.load(open("/tmp/neptune-build/cases/tb_chunks.json"))
wd = os.environ.get("DBG_WD", "/tmp/neptune-build/work-dbg"); os.makedirs(wd + "/output", exist_ok=True); os.makedirs(wd + "/input", exist_ok=True)
if not os.path.exists(wd + "/data"): os.symlink(nd.DATA, wd + "/data")
os.chdir(wd)
lib = ctypes.CDLL(nd.LIB); d = ctypes.c_double
lib.smsn_set_initial.argtypes = [d, d, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
lib.smsn_step.argtypes = [d, d, ctypes.c_int, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
lib.smsn_get_stored.argtypes = [ctypes.c_int, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
lib.smsn_create(b"/tmp/neptune-build/work-dbg/n.log")
s = dict(nd.DEFAULTS); s.update(OUTPUT_STEP="60.0", OPT_STORE_DATA="60.0", PATH_DATA=nd.DATA, PATH_INPUT=wd+"/input", PATH_OUTPUT=wd+"/output",
  FILE_SOLMAG="fap_day.dat", FILE_SOLMAG_MONTHLY="fap_mon.dat", FILE_QDGRID="apexgrid.dat", FILE_DWIND="dwm07b_104i.dat", FILE_HWIND="hwm071308e.dat", FILE_EOP="eop19620101.txt")
for k, v in s.items(): assert lib.smsn_set(k.encode(), v.encode()) == 0, k
mjd0 = case["mjd0"]
lib.smsn_set_initial(mjd0, case["mjd1"], (d*3)(*case["r_km"]), (d*3)(*case["v_km_s"]), (d*36)(*np.ravel(case["cov"])))
lib.smsn_init()
ro, vo, co, m = (d*3)(), (d*3)(), (d*36)(), d()
prev = mjd0
for i in range(1, 4):
    nxt = mjd0 + i * 3600 / 86400
    rc = lib.smsn_step(prev, nxt, 1 if i == 1 else 0, ro, vo, co)
    n = lib.smsn_n_stored()
    lib.smsn_get_stored(1, ctypes.byref(m), ro, vo, co); first = (m.value - mjd0) * 86400
    lib.smsn_get_stored(n, ctypes.byref(m), ro, vo, co); last = (m.value - mjd0) * 86400
    print(f"chunk {i} rc={rc} nstored={n} first_t={first:.1f} last_t={last:.1f}", file=sys.stderr)
    prev = nxt
print("returned end state |r| =", np.linalg.norm(list(ro)), file=sys.stderr)
for k in [1, 60, 61, 62, 63, 64, 122, 123, 124, 184]:
    lib.smsn_get_stored(k, ctypes.byref(m), ro, vo, co)
    print(f"k={k} t={(m.value-mjd0)*86400:.1f} r={list(np.round(list(ro),3))} |r|={np.linalg.norm(list(ro)):.3f}", file=sys.stderr)
