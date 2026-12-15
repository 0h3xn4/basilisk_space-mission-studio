#!/bin/bash
cd /home/user/basilisk_space-mission-studio/SpaceMissionStudio
run() { theme=$1; scale=$2; screen=$3
  out=/tmp/vc/m/${theme}_${scale}_${screen}; rm -rf $out
  w=${screen%x*}; h=${screen#*x}
  cfg=/tmp/vc/scr_${screen}.json
  echo "{\"screens\": [{\"name\": \"s1\", \"x\": 0, \"y\": 0, \"width\": $w, \"height\": $h, \"logicalDpi\": 96, \"logicalBaseDpi\": 96, \"dpr\": 1}]}" > $cfg
  home=/tmp/vc/home_${theme}_${scale}_${screen}; rm -rf $home; mkdir -p $home; ln -s /root/.cache $home/.cache
  HOME=$home QT_QPA_PLATFORM="offscreen:configfile=$cfg" QT_SCALE_FACTOR=$(python3 -c "print($scale/100)") timeout 1500 /opt/sms-venv/bin/python /tmp/vc/probe_layout.py $out --theme $theme --screen $screen --run --dialogs > $out.log 2>&1
  echo "done $theme $scale $screen $?"; }
for screen in 1280x720 1920x1080; do for theme in light dark; do
  run $theme 100 $screen & run $theme 150 $screen & run $theme 200 $screen; wait
done; done
echo ALLDONE
