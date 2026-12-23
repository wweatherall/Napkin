#!/bin/zsh
"${0:h}/run.sh" "$1" 2>&1 | grep -A3 "^## \|Error\|Traceback" | cut -c1-420
