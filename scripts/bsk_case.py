"""PROTOTYPE: run an SMS/Basilisk orbit_only case and write a matching NEPTUNE case.

args: name degree [drag|srp|sunmoon|all] ...
"""
import json, sys, copy
import numpy as np
import erfa
from spacemissionstudio import api
from spacemissionstudio.engine import time_system

name, degree = sys.argv[1], int(sys.argv[2])
extras = set(sys.argv[3:])
EPOCH = "2025-01-15T00:00:00"
DAYS = float(next((x.split("=")[1] for x in extras if x.startswith("days=")), 1.0))  # [day]
a_km = 6878.137  # [km] 500 km altitude
inc = np.radians(51.6)  # [rad]
vc = np.sqrt(398600.436 / a_km)  # [km/s] circular speed with SMS mu
r0 = [a_km, 0.0, 0.0]  # [km] EME2000
v0 = [0.0, vc * np.cos(inc), vc * np.sin(inc)]  # [km/s] EME2000

data = json.load(open(api.template("01_two_body_circular_orbit")))
data["name"] = name
data["epoch_utc"] = EPOCH
data["gravity"]["central_body_degree"] = degree
sc = data["spacecraft"][0]
sc["orbit"] = {"type": "cartesian", "position_km": r0, "velocity_km_s": v0}
sc["dry_mass_kg"] = 100.0  # [kg]
if "drag" in extras or "all" in extras:
    sc["enable_drag"] = True
if "srp" in extras or "all" in extras:
    sc["enable_srp"] = True
if "sunmoon" in extras or "all" in extras:
    data["gravity"]["third_body_perturbers"] = ["sun", "moon"]
data["sim_settings"]["duration_days"] = DAYS
data["sim_settings"]["record_interval_s"] = 60.0  # [s]
path = f"/tmp/neptune-build/cases/{name}.scenario.json"
json.dump(data, open(path, "w"), indent=1)
scn = api.load(path)
import time
t0 = time.perf_counter()
res = api.run(scn)
t_run = time.perf_counter() - t0
pos = res.series["sat-1.position_N"]
vel = res.series["sat-1.velocity_N"]
t = pos.time_s
utc = time_system.elapsed_to_utc(EPOCH, t)
mjd = np.array([(np.datetime64(u if isinstance(u, str) else u.isoformat()) - np.datetime64("1858-11-17T00:00:00")) / np.timedelta64(1, "ns") / 86400e9 for u in utc])
np.savez(f"/tmp/neptune-build/out/{name}_bsk.npz", t=t, mjd=mjd, r=pos.data / 1e3, v=vel.data / 1e3, t_run=t_run)
# Frame bias: SMS EME2000 (J2000 mean) -> NEPTUNE GCRF.
rb, rp, rbp = erfa.bp06(2400000.5, mjd[0])
rg = rb.T @ np.array(r0)
vg = rb.T @ np.array(v0)
settings = {"GEOPOTENTIAL": str(degree), "OPT_GEO_MODEL": "2", "PAR_INT_RELEPS": "1.d-12", "PAR_INT_ABSEPS": "1.d-13"}
if "drag" in extras or "all" in extras:
    settings.update(ATMOSPHERE="ON", OPT_ATMOSPHERE_MODEL="2", PAR_CDRAG="2.2", PAR_CROSS_SECTION="1.0", PAR_MASS="100.0")
if "srp" in extras or "all" in extras:
    settings.update(SRP="ON", PAR_CREFL="1.3", PAR_CROSS_SECTION="1.0", PAR_MASS="100.0")
if "sunmoon" in extras or "all" in extras:
    settings.update(SUN="ON", MOON="ON")
nobias = "nobias" in extras
case = dict(settings=settings, mjd0=float(mjd[0]), mjd1=float(mjd[-1]),
            r_km=list(r0 if nobias else rg), v_km_s=list(v0 if nobias else vg),
            cov=np.diag([1e-6] * 3 + [1e-12] * 3).tolist(), step_s=60.0, mode="steps",
            mjds=[float(x) for x in mjd], workdir=f"/tmp/neptune-build/work-{name}", rb=rb.tolist())
json.dump(case, open(f"/tmp/neptune-build/cases/{name}.json", "w"))
print(f"BSK {name}: points={len(t)} run={t_run:.2f}s")
