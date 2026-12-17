#!/bin/bash
# Build a standalone local demo. Supply an unused destination ending in .app.
set -euo pipefail
cd "$(dirname "$0")"
dest=${1:-"$HOME/Applications/Assembly.app"}
[[ "$dest" == /*.app && ! -e "$dest" && ! -L "$dest" ]] || { echo "Choose a new absolute .app path"; exit 1; }
R=/Applications/FreeCAD.app/Contents/Resources
test -x "$R/bin/python" || { echo "Install FreeCAD 1.1 in /Applications first"; exit 1; }
tmp=$(mktemp -d)
bundle="$tmp/Assembly.app/Contents"
mkdir -p "$bundle/MacOS" "$bundle/Resources" "$tmp/Assembly.iconset"
cp assembly_mode.py assembly_app.py bench.py "$bundle/Resources/"
cat > "$bundle/MacOS/Assembly" <<'EOF'
#!/bin/bash
set -eu
R=/Applications/FreeCAD.app/Contents/Resources
cd "$(dirname "$0")/../Resources"
if [[ ! -x "$R/bin/python" ]]; then
  osascript -e 'display alert "Assembly requires FreeCAD 1.1 in Applications"'
  exit 1
fi
export PYTHONPATH="$R/lib:$R/Mod/Assembly"
export PYTHONNOUSERSITE=1
exec "$R/bin/python" -B "$PWD/assembly_app.py" "$@"
EOF
chmod +x "$bundle/MacOS/Assembly"
cat > "$bundle/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.napkin.assembly.demo</string>
<key>CFBundleName</key><string>Assembly</string>
<key>CFBundleExecutable</key><string>Assembly</string>
<key>CFBundleIconFile</key><string>Assembly.icns</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
EOF
"$R/bin/python" - "$tmp/Assembly.iconset" <<'PY'
import sys
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QPainter, QPolygonF, QColor
for size in (16, 32, 128, 256, 512):
    for factor in (1, 2):
        px = size * factor
        image = QImage(px, px, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        p = QPainter(image)
        p.scale(px / 100, px / 100)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#153d43"))
        p.drawRoundedRect(5, 5, 90, 90, 21, 21)
        def plane(color, *points):
            p.setBrush(QColor(color))
            p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
        for x,y in ((21,41),(59,54)):
            plane("#78d1bd",(x,y),(x+5,y+2),(x+5,y+29),(x,y+27))
            plane("#42a69e",(x+5,y+2),(x+20,y-6),(x+20,y+21),(x+5,y+29))
        plane("#ffd499",(17,31),(36,21),(83,37),(64,47))
        plane("#e8a35c",(17,31),(64,47),(64,53),(17,37))
        plane("#c58146",(64,47),(83,37),(83,43),(64,53))
        p.end()
        suffix = '@2x' if factor == 2 else ''
        assert image.save(f"{sys.argv[1]}/icon_{size}x{size}{suffix}.png")
PY
iconutil -c icns "$tmp/Assembly.iconset" -o "$bundle/Resources/Assembly.icns"
plutil -lint "$bundle/Info.plist"
mkdir -p "$(dirname "$dest")"
ditto "$tmp/Assembly.app" "$dest"
echo "Installed $dest"
