#!/bin/bash
# PROTOTYPE: wrapper-fidelity test with features switched off. args: tag drag albedo ocean cov (1/0 each)
tag=$1; drag=$2; alb=$3; ocean=$4; cov=$5
D=/tmp/neptune-build/sa-$tag
mkdir -p $D && cp -r /tmp/neptune-build/run-sa2/input /tmp/neptune-build/run-sa2/data $D/ 2>/dev/null; mkdir -p $D/output
cd $D
/opt/sms-venv/bin/python - $drag $alb $ocean $cov <<'PY'
import sys, re
drag, alb, ocean, cov = sys.argv[1:]
p='input/neptune.inp'; s=open(p).read()
s=re.sub(r'\n  \d   Atmospheric drag', f'\n  {drag}   Atmospheric drag', s)
s=re.sub(r'\n  \d   Earth albedo', f'\n  {alb}   Earth albedo', s)
s=re.sub(r'\n  \d   Ocean tides', f'\n  {ocean}   Ocean tides', s)
s=re.sub(r'\n  \d     Propagation switch', f'\n  {cov}     Propagation switch', s)
open(p,'w').write(s)
PY
export LD_LIBRARY_PATH=/tmp/neptune-build/neptune-tag/libslam/lib:/tmp/neptune-build/neptune-tag/lib
sed -i "s/^  1.d-11     Störmer-Cowell relative tolerance/  ${REL:-1.d-11}     Störmer-Cowell relative tolerance/; s/^  1.d-12     Störmer-Cowell absolute tolerance/  ${ABS:-1.d-12}     Störmer-Cowell absolute tolerance/" input/neptune.inp
/tmp/neptune-build/neptune-tag/bin/neptune-sa > sa.stdout 2>&1
cd /tmp/neptune-build
/opt/sms-venv/bin/python - $tag $drag $alb $ocean $cov <<'PY'
import json, sys
tag, drag, alb, ocean, cov = sys.argv[1:]
c=json.load(open('/tmp/neptune-build/cases/fid6.json'))
onoff=lambda x: "ON" if x=="1" else "OFF"
import os; c['settings'].update(PAR_INT_RELEPS=os.environ.get('REL','1.d-11'), PAR_INT_ABSEPS=os.environ.get('ABS','1.d-12')); c['settings'].update(ATMOSPHERE=onoff(drag), ALBEDO=onoff(alb), OCEAN_TIDES=onoff(ocean), COVARIANCE_PROPAGATION=onoff(cov))
c['workdir']=f'/tmp/neptune-build/work-fidf-{tag}'
json.dump(c,open(f'/tmp/neptune-build/cases/fidf-{tag}.json','w'))
PY
/opt/sms-venv/bin/python proto/nep_driver.py cases/fidf-$tag.json out/fidf-$tag.npz > out/fidf-$tag.log 2>&1
/opt/sms-venv/bin/python - $tag <<'PY'
import numpy as np, sys
tag=sys.argv[1]
def load(p): return np.array([[float(x) for x in l.split()[2:8]] for l in open(p) if not l.startswith('#') and l.strip()])
a=load(f'/tmp/neptune-build/sa-{tag}/output/neptune.csv'); b=load(f'/tmp/neptune-build/work-fidf-{tag}/output/sms.csv')
n=min(len(a),len(b))
print(f'{tag}: points {len(a)}/{len(b)} max |dr| {np.linalg.norm(a[:n,:3]-b[:n,:3],axis=1).max()*1e3:.6f} m')
PY
