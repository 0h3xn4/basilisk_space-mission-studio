#!/bin/bash
# PROTOTYPE: fidelity with chosen switches. args: tag sun moon srp  (drag/albedo/tides/cov off, tol 1e-12/1e-13, store off)
tag=$1; sun=$2; moon=$3; srp=$4
D=/tmp/neptune-build/sa-$tag; mkdir -p $D/output; cp -r /tmp/neptune-build/run-sa2/input /tmp/neptune-build/run-sa2/data $D/
cd $D
/opt/sms-venv/bin/python - $sun $moon $srp <<'PY'
import sys, re
sun, moon, srp = sys.argv[1:]
p='input/neptune.inp'; s=open(p).read()
for k, v in [("Atmospheric drag","0"),("Earth albedo","0"),("Ocean tides","0"),("Sun gravity",sun),("Moon gravity",moon),("Solar radiation pressure",srp)]:
    s=re.sub(r'\n  \d   '+k, f'\n  {v}   '+k, s)
s=re.sub(r'\n  \d     Propagation switch', '\n  0     Propagation switch', s)
s=s.replace("  1.d-11     Störmer-Cowell relative","  1.d-12     Störmer-Cowell relative").replace("  1.d-12     Störmer-Cowell absolute","  1.d-13     Störmer-Cowell absolute")
open(p,'w').write(s)
PY
LD_LIBRARY_PATH=/tmp/neptune-build/neptune-tag/libslam/lib:/tmp/neptune-build/neptune-tag/lib /tmp/neptune-build/neptune-tag/bin/neptune-sa > sa.stdout 2>&1
cd /tmp/neptune-build
/opt/sms-venv/bin/python - $tag $sun $moon $srp <<'PY'
import json, sys
tag, sun, moon, srp = sys.argv[1:]
o=lambda x: "ON" if x=="1" else "OFF"
c=json.load(open('/tmp/neptune-build/cases/fid6.json'))
c['settings'].update(ATMOSPHERE="OFF", ALBEDO="OFF", OCEAN_TIDES="OFF", COVARIANCE_PROPAGATION="OFF", SUN=o(sun), MOON=o(moon), SRP=o(srp), PAR_INT_RELEPS="1.d-12", PAR_INT_ABSEPS="1.d-13")
c['workdir']=f'/tmp/neptune-build/work-fs-{tag}'
json.dump(c,open(f'/tmp/neptune-build/cases/fs-{tag}.json','w'))
PY
/opt/sms-venv/bin/python proto/nep_driver.py cases/fs-$tag.json out/fs-$tag.npz > out/fs-$tag.log 2>&1
/opt/sms-venv/bin/python - $tag <<'PY'
import numpy as np, sys
tag=sys.argv[1]
def load(p): return np.array([[float(x) for x in l.split()[2:8]] for l in open(p) if not l.startswith('#') and l.strip()])
a=load(f'/tmp/neptune-build/sa-{tag}/output/neptune.csv'); b=load(f'/tmp/neptune-build/work-fs-{tag}/output/sms.csv')
n=min(len(a),len(b)); print(f'{tag}: points {len(a)}/{len(b)} max |dr| {np.linalg.norm(a[:n,:3]-b[:n,:3],axis=1).max()*1e3:.6f} m')
PY
