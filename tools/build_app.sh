#!/bin/bash
# Builds "dist/Napkin.app" and "dist/Napkin Assembly.app" for this Mac: the viewport packed into Resources, run by a copy of the Godot
# program (no export templates needed), plus the FreeCAD worker scripts. Ad-hoc signed: for this machine.
# Needs /Applications/Godot.app (4.6+) to build, and FreeCAD in /Applications to run.
set -euo pipefail
cd "$(dirname "$0")/.."
GD=/Applications/Godot.app/Contents/MacOS/Godot
APP="dist/Napkin.app"
C="$APP/Contents"
rm -rf "$APP"
mkdir -p "$C/MacOS" "$C/Resources/worker"
BUILD_TMP=$(mktemp -d "$PWD/dist/.napkin-build.XXXXXX")
trap 'rm -rf "$BUILD_TMP"' EXIT

echo "Packing the viewport..."
"$GD" --headless --path viewport --log-file "$BUILD_TMP/pack.engine.log" \
  --export-pack "macOS" "$PWD/$C/Resources/Napkin.pck" > dist/pack.log 2>&1 \
  || { tail -20 dist/pack.log; exit 1; }
cp "$GD" "$C/MacOS/Napkin"              # Godot runs "<its name>.pck" from Resources
cp viewport/preferences.gd "$C/Resources/preferences.gd"  # the Preferences window reads group/description comments
for f in worker/*.py; do                       # every worker script but the tests (T42: replay.py is split in modules)
  case "$(basename "$f")" in test_*) ;; *) cp "$f" "$C/Resources/worker/" ;; esac
done
cp -R worker/web_viewer "$C/Resources/worker/"     # the browser model's viewer (H508)
mkdir -p "$C/Resources/tools" && cp tools/render.py tools/WRITE_DOWN_SPEECH.py "$C/Resources/tools/"     # Blender runs render.py (H509); feedback/tutorial run WRITE_DOWN_SPEECH.py (H923)
# FreeCAD imports .py entry points before their code can disable bytecode. A macro runs directly.
cp worker/replay.py "$C/Resources/worker/replay.FCMacro"
mkdir -p "$C/Resources/materials" && cp -R materials/textures "$C/Resources/materials/"     # wood (T15)

echo "Icon..."
qlmanage -t -s 1024 -o "$BUILD_TMP" tools/napkin_icon.svg > /dev/null 2>&1
mkdir -p "$BUILD_TMP/Napkin.iconset"
for s in 16 32 128 256 512; do
  sips -z $s $s "$BUILD_TMP/napkin_icon.svg.png" --out "$BUILD_TMP/Napkin.iconset/icon_${s}x${s}.png" > /dev/null
  sips -z $((s * 2)) $((s * 2)) "$BUILD_TMP/napkin_icon.svg.png" --out "$BUILD_TMP/Napkin.iconset/icon_${s}x${s}@2x.png" > /dev/null
done
iconutil -c icns "$BUILD_TMP/Napkin.iconset" -o "$C/Resources/Napkin.icns"

VERSION=$(git describe --always --dirty 2>/dev/null || echo dev)
cat > "$C/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Napkin</string>
  <key>CFBundleDisplayName</key><string>Napkin</string>
  <key>CFBundleExecutable</key><string>Napkin</string>
  <key>CFBundleIdentifier</key><string>local.napkin</string>
  <key>CFBundleIconFile</key><string>Napkin</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.2</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSMicrophoneUsageDescription</key><string>Napkin records your voice when you speak a feedback note. Audio stays on this computer.</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.graphics-design</string>
</dict>
</plist>
PLIST

codesign --force --deep -s - "$APP" > /dev/null 2>&1
# The pack's tools/ holds .gd.remap / .gdc files: check the tool registry finds every tool there as it does from
# source (viewport/test_tools.gd). After signing: macOS stops the half-built bundle's program.
"$C/MacOS/Napkin" --headless --log-file "$BUILD_TMP/tools-check.engine.log" \
  --script res://test_tools.gd > dist/tools-check.log 2>&1 \
  || { grep -E "^FAIL|TOOL TESTS" dist/tools-check.log; echo "The built app doesn't find its tools."; exit 1; }
"$C/MacOS/Napkin" --headless --log-file "$BUILD_TMP/preferences-check.engine.log" \
  --script res://test_preferences.gd -- --layout-only > dist/preferences-check.log 2>&1 \
  || { cat dist/preferences-check.log; echo "The built app doesn't find its Preferences labels."; exit 1; }
echo "Built $APP ($(du -sh "$APP" | cut -f1)). Open it, or drag it to /Applications."

# Napkin Assembly (A62): the same build, its own icon and name. Godot runs "<its name>.pck", and the viewport
# knows it's Napkin Assembly by that name (model_files.gd APP_NAMES): every new part its own FreeCAD file.
ASM="dist/Napkin Assembly.app"
A="$ASM/Contents"
rm -rf "$ASM"
cp -R "$APP" "$ASM"
mv "$A/MacOS/Napkin" "$A/MacOS/Napkin Assembly"
mv "$A/Resources/Napkin.pck" "$A/Resources/Napkin Assembly.pck"
rm "$A/Resources/Napkin.icns"
qlmanage -t -s 1024 -o "$BUILD_TMP" tools/napkin_assembly_icon.svg > /dev/null 2>&1
mkdir -p "$BUILD_TMP/Assembly.iconset"
for s in 16 32 128 256 512; do
  sips -z $s $s "$BUILD_TMP/napkin_assembly_icon.svg.png" --out "$BUILD_TMP/Assembly.iconset/icon_${s}x${s}.png" > /dev/null
  sips -z $((s * 2)) $((s * 2)) "$BUILD_TMP/napkin_assembly_icon.svg.png" --out "$BUILD_TMP/Assembly.iconset/icon_${s}x${s}@2x.png" > /dev/null
done
iconutil -c icns "$BUILD_TMP/Assembly.iconset" -o "$A/Resources/Napkin Assembly.icns"
sed -i '' -e 's|<string>Napkin</string>|<string>Napkin Assembly</string>|g' \
  -e 's|<string>local.napkin</string>|<string>local.napkin.assembly</string>|' "$A/Info.plist"
codesign --force --deep -s - "$ASM" > /dev/null 2>&1
"$A/MacOS/Napkin Assembly" --headless --log-file "$BUILD_TMP/asm-check.engine.log" \
  --script res://test_tools.gd > dist/assembly-check.log 2>&1 \
  || { grep -E "^FAIL|TOOL TESTS" dist/assembly-check.log; echo "Napkin Assembly doesn't find its tools."; exit 1; }
echo "Built $ASM. Each project is a folder: the Assembly file, parts/, and Napkin's own model in .napkin/."
