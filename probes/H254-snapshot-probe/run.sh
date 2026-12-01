#!/bin/sh
# run.sh <units> <tag>: one probe run with its own clean FreeCAD config
cd "$(dirname "$0")"; R=$(cd .. && pwd); mkdir -p "cfg_$2" logs
PROBE_REPO=$R PROBE_SCRATCH=$PWD PROBE_UNITS=$1 PROBE_OUT=$PWD/res_$2.json /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u "cfg_$2/user.cfg" -s "cfg_$2/system.cfg" probe.py > logs/$2.log 2>&1
tail -c 300 logs/$2.log | tr '\t\r' '  ' | tail -2
