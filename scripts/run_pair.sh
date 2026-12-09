#!/bin/bash
# PROTOTYPE: run a Basilisk case and the matching NEPTUNE case (GGM03S coefficients, SMS space weather).
name=$1; shift
cd /home/user/basilisk_space-mission-studio/SpaceMissionStudio && /opt/sms-venv/bin/python /tmp/neptune-build/scripts/bsk_case.py ${name}_b "$@" 2>&1 | tail -1
cd /tmp/neptune-build && /opt/sms-venv/bin/python scripts/ggm_coeffs.py $name ${name}_b $1 && /opt/sms-venv/bin/python - $name <<'PY'
import json, sys
p=f'/tmp/neptune-build/cases/{sys.argv[1]}.json'; c=json.load(open(p))
c['paths']={"PATH_DATA":"/tmp/neptune-build/data-sms","FILE_SOLMAG":"SW-All.txt"}
json.dump(c,open(p,'w'))
PY
cp out/${name}_b_bsk.npz out/${name}_bsk.npz; rm -rf work-$name
/opt/sms-venv/bin/python proto/nep_driver.py cases/$name.json out/${name}_nep.npz > out/$name.log 2>&1 || { echo "NEPTUNE failed"; grep -i error out/$name.log | head -3; }
/opt/sms-venv/bin/python scripts/compare.py $name
