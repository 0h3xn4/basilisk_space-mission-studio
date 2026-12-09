"""PROTOTYPE: Basilisk vs NEPTUNE differences in RSW (radial, along-track, cross-track)."""
import json, sys
import numpy as np

name = sys.argv[1]
b = np.load(f"/tmp/neptune-build/out/{name}_bsk.npz")
n = np.load(f"/tmp/neptune-build/out/{name}_nep.npz")
case = json.load(open(f"/tmp/neptune-build/cases/{name}.json"))
rb = np.array(case["rb"]) if "nobias" not in sys.argv else np.eye(3)
if np.allclose(case["r_km"], b["r"][0]):
    rb = np.eye(3)
assert np.allclose(b["mjd"], n["mjd"], atol=1e-11), "epoch mismatch"
rn = n["r"] @ rb.T  # GCRF -> EME2000
vn = n["v"] @ rb.T
dr = (rn - b["r"]) * 1e3  # [m]
dv = (vn - b["v"]) * 1e3  # [m/s]
R = b["r"] / np.linalg.norm(b["r"], axis=1)[:, None]
W = np.cross(b["r"], b["v"]); W /= np.linalg.norm(W, axis=1)[:, None]
S = np.cross(W, R)
ric = np.stack([(dr * R).sum(1), (dr * S).sum(1), (dr * W).sum(1)], 1)
mag = np.linalg.norm(dr, axis=1)
i = np.argmax(mag)
days = (b["mjd"][-1] - b["mjd"][0])
print(f"{name}: span={days:.2f} d  max|dr|={mag.max():.3f} m (R {ric[i,0]:.3f}, S {ric[i,1]:.3f}, W {ric[i,2]:.3f})"
      f"  final|dr|={mag[-1]:.3f} m (R {ric[-1,0]:.3f}, S {ric[-1,1]:.3f}, W {ric[-1,2]:.3f})"
      f"  max|dv|={np.linalg.norm(dv,axis=1).max():.2e} m/s  t_bsk={float(b['t_run']):.2f}s t_nep={float(n['t_prop'])+float(n['t_init']):.2f}s")
