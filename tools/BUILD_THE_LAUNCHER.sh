#!/bin/bash
# Makes Napkin.app and Napkin Assembly.app in the code base's folder: click one (or keep it in the Dock) and it builds
# the apps from this checkout if main has moved since the last build (tools/build_app.sh, one build for both), then opens
# it. Run it once; run it again only if the folder moves. The launchers are local to this Mac (they hold this folder's path).
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="$PWD"

# An .icns for a launcher, made from an app's SVG the way tools/build_app.sh makes the apps' icons.
make_icon() {
  local tmp s
  tmp=$(mktemp -d)
  qlmanage -t -s 1024 -o "$tmp" "$1" > /dev/null 2>&1
  mkdir -p "$tmp/icon.iconset"
  for s in 16 32 128 256 512; do
    sips -z $s $s "$tmp/$(basename "$1").png" --out "$tmp/icon.iconset/icon_${s}x${s}.png" > /dev/null
    sips -z $((s * 2)) $((s * 2)) "$tmp/$(basename "$1").png" --out "$tmp/icon.iconset/icon_${s}x${s}@2x.png" > /dev/null
  done
  iconutil -c icns "$tmp/icon.iconset" -o "$2"
  rm -rf "$tmp"
}

# A launcher: $1 is the app's name (Napkin, or Napkin Assembly), $2 its icon, $3 its bundle id. Its program is the same
# script for both launchers; only the app's name in it differs. Both share dist/launcher.lock, so one build runs at a time.
make_launcher() {
  local name="$1" icon="$2" id="$3"
  local app="$name.app" L="$name.app/Contents" APP="dist/$name.app"
  rm -rf "$app"
  mkdir -p "$L/MacOS" "$L/Resources"

  cat > "$L/MacOS/$name" <<SCRIPT
#!/bin/bash
# $name: build the latest $name from this checkout if main has moved since the last build, then open it.
cd "$REPO" || exit 1
APP="$APP"
if pgrep -f "\$APP/Contents/MacOS" > /dev/null; then open "\$APP"; exit 0; fi   # already open: bring it forward
LOCK="dist/launcher.lock"
mkdir -p dist
while ! mkdir "\$LOCK" 2> /dev/null; do                   # the other launcher is building: wait for it
  holder=\$(cat "\$LOCK/pid" 2> /dev/null || true)
  if [ -n "\$holder" ] && ! kill -0 "\$holder" 2> /dev/null; then rm -rf "\$LOCK"; fi   # it quit mid-build
  sleep 2
done
echo \$\$ > "\$LOCK/pid"
trap 'rm -rf "\$LOCK"' EXIT
WANT=\$(git describe --always --dirty 2>/dev/null || echo dev)
HAVE=\$(/usr/libexec/PlistBuddy -c "Print :CFBundleVersion" "\$APP/Contents/Info.plist" 2>/dev/null || echo none)
if [ "\$WANT" != "\$HAVE" ]; then
  osascript -e 'display notification "Building the latest ${name}…" with title "$name"'
  if ! tools/build_app.sh > dist/launcher-build.log 2>&1; then
    osascript -e 'display alert "$name couldn'"'"'t be built" message "The build log is dist/launcher-build.log in the Napkin folder."'
    exit 1
  fi
fi
open "\$APP"
SCRIPT
  chmod +x "$L/MacOS/$name"

  make_icon "$icon" "$L/Resources/$name.icns"
  cat > "$L/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$name</string>
  <key>CFBundleDisplayName</key><string>$name</string>
  <key>CFBundleExecutable</key><string>$name</string>
  <key>CFBundleIdentifier</key><string>$id</string>
  <key>CFBundleIconFile</key><string>$name</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST
  codesign --force -s - "$app" > /dev/null 2>&1
}

make_launcher "Napkin" tools/napkin_icon.svg local.napkin.launcher
make_launcher "Napkin Assembly" tools/napkin_assembly_icon.svg local.napkin.assembly.launcher
echo "Made Napkin.app and Napkin Assembly.app in $REPO: click one to build (when needed) and open it; drag it to the Dock to keep it there."
