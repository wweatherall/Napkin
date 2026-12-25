#!/bin/bash
# probes/H819-commands/run.sh <out.json>: the lists as this checkout makes them now (one quick section, one window).
cd "$(dirname "$0")/../.." || exit 1
cp probes/H819-commands/command_lists.gd viewport/tests/quick/h819_command_lists.gd
trap 'rm -f viewport/tests/quick/h819_command_lists.gd*' EXIT
case "$1" in /*) export H819_OUT="$1" ;; *) export H819_OUT="$PWD/$1" ;; esac
tools/quicktest.sh --section h819_command_lists
