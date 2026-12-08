#!/bin/zsh
# Full macOS GUI + all default modules + C++ developer tests build via FreeCAD's documented pixi path (H353).
# Keeps pixi, conda-forge packages, ccache, pre-commit cache, and build dirs inside /Users/Will/fc-scratch.
# Never installs FreeCAD and leaves /Applications/FreeCAD.app untouched.
set -euo pipefail

S=/Users/Will/fc-scratch
HERE="${0:A:h}"
PATCH="${1:-$HERE/undo-stack-size.patch}"
BUILD_DIR="${2:-$S/build-patched}"

export PIXI_HOME="$S/pixi"
export PIXI_CACHE_DIR="$S/pixi-cache"
export CCACHE_DIR="$S/ccache"
export CCACHE_MAXSIZE=10G
export CCACHE_BASEDIR="$S"
export CCACHE_NOHASHDIR=1
export PRE_COMMIT_HOME="$S/pre-commit-cache"

mkdir -p "$PIXI_HOME" "$PIXI_CACHE_DIR" "$CCACHE_DIR" "$S/logs"
[ -x "$PIXI_HOME/bin/pixi" ] || curl -fsSL https://pixi.sh/install.sh | PIXI_NO_PATH_UPDATE=1 sh
[ -d "$S/src" ] || git clone --depth 1 https://github.com/FreeCAD/FreeCAD.git "$S/src"

cd "$S/src"
git submodule update --init --recursive --depth 1
if [ "$PATCH" != "none" ]; then
    git apply --check "$PATCH" 2>/dev/null && git apply "$PATCH"
fi

"$PIXI_HOME/bin/pixi" install --locked
"$PIXI_HOME/bin/pixi" run env CFLAGS="" CXXFLAGS="" DEBUG_CFLAGS="" DEBUG_CXXFLAGS="" \
    cmake --preset conda-macos-release -B "$BUILD_DIR" \
    -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
"$PIXI_HOME/bin/pixi" run cmake --build "$BUILD_DIR"

# Isolated test run (both HOME and FREECAD_USER_HOME must be set so ~/Library/Application Support/FreeCAD/Mod is excluded):
ISO="$S/iso-test"
rm -rf "$ISO" && mkdir -p "$ISO"
"$PIXI_HOME/bin/pixi" run env HOME="$ISO" FREECAD_USER_HOME="$ISO" "$BUILD_DIR/bin/FreeCADCmd" -t 0
"$PIXI_HOME/bin/pixi" run env HOME="$ISO" FREECAD_USER_HOME="$ISO" ctest --test-dir "$BUILD_DIR" --output-on-failure
if [ "$PATCH" = "$HERE/undo-stack-size.patch" ]; then
    "$PIXI_HOME/bin/pixi" run env HOME="$ISO" FREECAD_USER_HOME="$ISO" "$BUILD_DIR/bin/FreeCADCmd" "$HERE/fifty.py"
fi
python3 "$HERE/test_gui_modules.py" patched "$BUILD_DIR/bin/FreeCAD"
