"""PROTOTYPE: write a case JSON. args: name mode [settings-json] [extra-json]"""
import json, sys, math
name, mode = sys.argv[1], sys.argv[2]
settings = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
mu = 398600.4415  # [km^3/s^2] placeholder; the state is what matters
a = 6878.137  # [km] 500 km altitude
inc = math.radians(51.6)  # [rad]
vc = math.sqrt(398600.4418 / a)  # [km/s]
case = dict(settings=settings, mjd0=60690.0, mjd1=60691.0,
            r_km=[a, 0.0, 0.0], v_km_s=[0.0, vc*math.cos(inc), vc*math.sin(inc)],
            cov=[[1e-6 if i == j and i < 3 else (1e-12 if i == j else 0.0) for j in range(6)] for i in range(6)],
            step_s=60.0, mode=mode, chunk_s=3600.0, workdir=f"/tmp/neptune-build/work-{name}")
case.update(extra)
json.dump(case, open(f"/tmp/neptune-build/cases/{name}.json", "w"), indent=1)
