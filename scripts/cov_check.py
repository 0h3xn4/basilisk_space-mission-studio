"""PROTOTYPE: NEPTUNE two-body covariance vs Phi P0 Phi^T with Phi from Kepler (central differences)."""
import sys
import numpy as np
sys.argv, files = ["x"], sys.argv[1:]
sys.path.insert(0, "/tmp/neptune-build/scripts")
from kepler_check import kepler

def stm(x0, t):
    h = np.array([1e-3] * 3 + [1e-6] * 3)  # [km, km/s] perturbation sizes
    P = np.zeros((6, 6))
    for j in range(6):
        e = np.zeros(6); e[j] = h[j]
        xp = kepler((x0 + e)[:3], (x0 + e)[3:], [t])[0]
        xm = kepler((x0 - e)[:3], (x0 - e)[3:], [t])[0]
        P[:, j] = (xp - xm) / (2 * h[j])
    return P

for f in files:
    z = np.load(f)
    x0 = np.concatenate([z["r"][0], z["v"][0]])
    P0 = z["cov"][0]
    worst_rel, worst_sym, min_eig = 0.0, 0.0, np.inf
    for k in range(0, len(z["mjd"]), 30):
        t = (z["mjd"][k] - z["mjd"][0]) * 86400
        Phi = stm(x0, t)
        Pref = Phi @ P0 @ Phi.T
        P = z["cov"][k]
        sig_ref = np.sqrt(np.diag(Pref)); sig = np.sqrt(np.diag(P))
        worst_rel = max(worst_rel, np.max(np.abs(sig / sig_ref - 1)))
        worst_sym = max(worst_sym, np.max(np.abs(P - P.T)) / np.max(np.abs(P)))
        min_eig = min(min_eig, np.min(np.linalg.eigvalsh((P + P.T) / 2)) / np.max(np.abs(P)))
    print(f"{f}: points={len(z['mjd'])} max |sigma/sigma_ref - 1| = {worst_rel:.2e}; max asymmetry (rel) = {worst_sym:.1e}; min eigenvalue / max|P| = {min_eig:.1e}; final sigma_pos [m] = {np.sqrt(np.diag(z['cov'][-1])[:3])*1e3}")
