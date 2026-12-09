"""PROTOTYPE: NEPTUNE linear covariance vs the spread of a Monte Carlo batch (same process, same settings)."""
import ctypes, json, os, sys, time
sys.path.insert(0, "/tmp/neptune-build/proto")
import numpy as np
import nep_driver as nd

N = int(sys.argv[1]) if len(sys.argv) > 1 else 200
SPAN_H = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0  # [h]
wd = os.environ.get("MC_WD", "/tmp/neptune-build/work-mc")
os.makedirs(wd + "/output", exist_ok=True); os.makedirs(wd + "/input", exist_ok=True)
if not os.path.exists(wd + "/data"): os.symlink(nd.DATA, wd + "/data")
os.chdir(wd)
log = os.open(wd + "/stdout.log", os.O_WRONLY | os.O_CREAT | os.O_TRUNC); os.dup2(log, 1)
lib = ctypes.CDLL(nd.LIB); d = ctypes.c_double
lib.smsn_set_initial.argtypes = [d, d, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
lib.smsn_step.argtypes = [d, d, ctypes.c_int, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(d)]
lib.smsn_create((wd + "/n.log").encode())
s = dict(nd.DEFAULTS)
s.update(GEOPOTENTIAL="2", OPT_GEO_MODEL="2", PAR_INT_RELEPS="1.d-12", PAR_INT_ABSEPS="1.d-13", OUTPUT_STEP="60.0", OPT_STORE_DATA="0.0",
         COVARIANCE_PROPAGATION="ON", COVARIANCE_GEOPOTENTIAL="2", PAR_INT_COV_METHOD="2", PAR_INT_COV_STEP="60.d0",
         PATH_DATA=nd.DATA, PATH_INPUT=wd + "/input", PATH_OUTPUT=wd + "/output", FILE_SOLMAG="fap_day.dat", FILE_SOLMAG_MONTHLY="fap_mon.dat",
         FILE_QDGRID="apexgrid.dat", FILE_DWIND="dwm07b_104i.dat", FILE_HWIND="hwm071308e.dat", FILE_EOP="eop19620101.txt")
for k, v in s.items(): assert lib.smsn_set(k.encode(), v.encode()) == 0, k
a = 6878.137; inc = np.radians(51.6); vc = np.sqrt(398600.4415 / a)
x0 = np.array([a, 0, 0, 0, vc * np.cos(inc), vc * np.sin(inc)])  # [km, km/s]
P0 = np.diag([0.1**2, 0.1**2, 0.1**2, 1e-4**2, 1e-4**2, 1e-4**2])  # [km^2, km^2/s^2] 100 m, 0.1 m/s
mjd0, mjd1 = 60690.0, 60690.0 + SPAN_H / 24.0
ro, vo, co = (d*3)(), (d*3)(), (d*36)()
def run(x, P):
    assert lib.smsn_set_initial(mjd0, mjd1, (d*3)(*x[:3]), (d*3)(*x[3:]), (d*36)(*P.ravel())) == 0
    rc = lib.smsn_step(mjd0, mjd1, 1, ro, vo, co)
    assert rc == 0, rc
    return np.concatenate([list(ro), list(vo)]), np.array(list(co)).reshape(6, 6)
xm, Pn = run(x0, P0)
rng = np.random.default_rng(1)
L = np.linalg.cholesky(P0)
t0 = time.perf_counter()
xs = np.array([run(x0 + L @ rng.standard_normal(6), P0)[0] for _ in range(N)])
dt = time.perf_counter() - t0
Ps = np.cov(xs.T)
sig_n = np.sqrt(np.diag(Pn)); sig_s = np.sqrt(np.diag(Ps))
# RSW position sigmas
r, v = xm[:3], xm[3:]; R = r / np.linalg.norm(r); W = np.cross(r, v); W /= np.linalg.norm(W); S = np.cross(W, R)
T = np.array([R, S, W])
pr_n = np.sqrt(np.diag(T @ Pn[:3, :3] @ T.T)) * 1e3; pr_s = np.sqrt(np.diag(T @ Ps[:3, :3] @ T.T)) * 1e3
print(f"N={N}, span={SPAN_H} h, {dt:.1f}s for the batch")
print("RSW position sigma [m], linear:", np.round(pr_n, 1), " Monte Carlo:", np.round(pr_s, 1), " ratio:", np.round(pr_s / pr_n, 3))
print(f"expected sampling uncertainty of a sigma estimate with N={N}: about {100/np.sqrt(2*(N-1)):.1f} %")
