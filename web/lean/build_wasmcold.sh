#!/bin/bash
# build_wasmcold.sh <work folder>: Binaryen (WebAssembly's own optimiser, version 124) as a library, then wasmcold beside it. Needs g++, cmake, ninja; ~8 min.
set -euo pipefail
W="$1"; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$W"
[ -d "$W/binaryen" ] || git clone -q --depth 1 -b version_124 https://github.com/WebAssembly/binaryen.git "$W/binaryen"
cmake -S "$W/binaryen" -B "$W/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=OFF -DBUILD_TOOLS=OFF -DBUILD_STATIC_LIB=ON -DENABLE_WERROR=OFF > /dev/null
ninja -C "$W/build" binaryen | tail -1
g++ -std=c++20 -O2 -fno-rtti -I"$W/binaryen/src" -I"$W/build" "$HERE/wasmcold.cpp" -o "$W/wasmcold" "$W/build/lib/libbinaryen.a" -lpthread
echo "$W/wasmcold"
