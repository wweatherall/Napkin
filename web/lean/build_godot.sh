#!/bin/bash
# build_godot.sh <work folder>: the lean Godot web template (napkin.gdbuild: only the engine parts and classes Napkin uses;
# godot-4.6.1.patch: scripts read with less memory, sound sent without 16 KB copies). Needs git and scons; ~10 min on 4 cores.
set -euo pipefail
W="$1"; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$W"; cd "$W"
[ -d emsdk ] || { git clone -q --depth 1 https://github.com/emscripten-core/emsdk.git; ./emsdk/emsdk install 4.0.20; ./emsdk/emsdk activate 4.0.20; }
[ -d godot ] || { git clone -q --depth 1 -b 4.6.1-stable https://github.com/godotengine/godot.git; git -C godot apply "$HERE/godot-4.6.1.patch"; }
source emsdk/emsdk_env.sh > /dev/null 2>&1; cd godot
# without the limit, every function called from one place moves into its caller, and one start-up function grew so big that compiling it took 400 MB
scons platform=web target=template_release threads=no scu_build=yes lto=none optimize=size debug_symbols=no progress=no -j"$(getconf _NPROCESSORS_ONLN)" \
  "linkflags=-sBINARYEN_EXTRA_PASSES=--one-caller-inline-max-function-size=200" build_profile="$HERE/napkin.gdbuild"
ls -l "$W/godot/bin/"*.zip
