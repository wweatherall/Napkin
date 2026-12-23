#!/bin/zsh
# run.sh <script.py>: run it in freecadcmd with clean settings; FreeCAD's progress lines left out.
T=$(mktemp -d)
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u $T/u.cfg -s $T/s.cfg "$1" 2>&1 | tr '\r' '\n' | grep -v -e '%)' -e '^[[:space:]]*$' -e Navlib
