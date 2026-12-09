"""PROTOTYPE: compare NEPTUNE two-body output with an analytical Kepler solution."""
import sys
import numpy as np

MU = 398600.4415  # [km^3/s^2] NEPTUNE's value (slam_astro initAstroConstants)


def kepler(r0, v0, dt, mu=MU):
    """Propagate r0, v0 (km, km/s) by dt (s) with f and g functions (elliptic)."""
    r0 = np.asarray(r0, float); v0 = np.asarray(v0, float)
    rn = np.linalg.norm(r0); vn2 = v0 @ v0
    a = 1.0 / (2.0 / rn - vn2 / mu)
    n = np.sqrt(mu / a**3)
    ecosE0 = 1 - rn / a
    esinE0 = (r0 @ v0) / np.sqrt(mu * a)
    out = []
    for t in np.atleast_1d(dt):
        M = n * t
        dE = M
        for _ in range(50):
            f = dE - ecosE0 * np.sin(dE) + esinE0 * (1 - np.cos(dE)) - M
            fp = 1 - ecosE0 * np.cos(dE) + esinE0 * np.sin(dE)
            step = f / fp
            dE -= step
            if abs(step) < 1e-15:
                break
        r = a + (rn - a) * np.cos(dE) + np.sqrt(a**3 / mu) * (r0 @ v0) / np.sqrt(a) * np.sin(dE) / np.sqrt(a) * np.sqrt(a)
        # use standard f, g
        F = 1 - a / rn * (1 - np.cos(dE))
        G = t - np.sqrt(a**3 / mu) * (dE - np.sin(dE))
        rv = F * r0 + G * v0
        rr = np.linalg.norm(rv)
        Fd = -np.sqrt(mu * a) / (rr * rn) * np.sin(dE)
        Gd = 1 - a / rr * (1 - np.cos(dE))
        out.append(np.concatenate([rv, Fd * r0 + Gd * v0]))
    return np.array(out)


for path in sys.argv[1:]:
    z = np.load(path)
    t = (z["mjd"] - z["mjd"][0]) * 86400.0
    ref = kepler(z["r"][0], z["v"][0], t)
    dr = np.linalg.norm(z["r"] - ref[:, :3], axis=1) * 1e3  # [m]
    dv = np.linalg.norm(z["v"] - ref[:, 3:], axis=1) * 1e3  # [m/s]
    print(f"{path}: n={len(t)} span={t[-1]/86400:.3f} d  max|dr|={dr.max():.3e} m  final|dr|={dr[-1]:.3e} m  max|dv|={dv.max():.3e} m/s  t_prop={float(z['t_prop']):.3f}s")
