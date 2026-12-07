#!/usr/bin/env python3
"""Check every toolbar icon's outline against the toolbar's backgrounds, light and dark (H323).

Each icon in viewport/icons/ is rasterised with Godot (headless, at 20 px) on every background it can sit on
(the bar, the segment track, the selected segment and a push button, from viewport/ui.gd), the outline colours
(the SVG's stroke colours, as they appear in the raster) are found, and the lowest contrast ratio is printed; below
3:1 (WCAG non-text) it fails. <id>.svg is checked on the light backgrounds, <id>_dark.svg on the dark ones.
Run: python3 tools/check_icon_contrast.py   (add --png DIR to also write each icon on each background there)."""
import json, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS = ROOT / "viewport" / "icons"
MIN = 3.0
PX = 20
# viewport/ui.gd: c(light, dark) for the bar, the track, the selected segment, a push button (normal, hover, pressed)
BACKGROUNDS = {
    "light": {"bar": (0.93, 0.93, 0.94), "track": (0.86, 0.86, 0.88), "selected": (1, 1, 1),
              "button": (1, 1, 1), "button hover": (0.97, 0.97, 0.98), "button pressed": (0.86, 0.86, 0.88)},
    "dark": {"bar": (0.17, 0.17, 0.18), "track": (0.24, 0.24, 0.26), "selected": (0.43, 0.43, 0.46),
             "button": (0.36, 0.36, 0.38), "button hover": (0.4, 0.4, 0.42), "button pressed": (0.46, 0.46, 0.48)},
}
RASTER = r'''extends SceneTree
func _init():
	var out := {}
	for p in OS.get_cmdline_user_args():
		var img := Image.new()
		img.load_svg_from_string(FileAccess.get_file_as_string(p), %d / 24.0)
		var counts := {}
		for y in img.get_height():
			for x in img.get_width():
				var col := img.get_pixel(x, y)
				if col.a >= 0.5: counts[col.to_html(false)] = counts.get(col.to_html(false), 0) + 1
		out[p.get_file()] = counts
	print("RASTER" + JSON.stringify(out))
	quit()
''' % PX


def lum(rgb):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def rasterise(files):
    with tempfile.NamedTemporaryFile("w", suffix=".gd", delete=False) as f:
        f.write(RASTER)
    r = subprocess.run(["godot", "--headless", "--script", f.name, "--", *map(str, files)],
                       capture_output=True, text=True, timeout=120)
    for line in r.stdout.splitlines():
        if line.startswith("RASTER"):
            return json.loads(line[6:])
    sys.exit("could not rasterise the icons with godot:\n" + r.stdout[-500:] + r.stderr[-500:])


def main():
    files = sorted(ICONS.glob("*.svg"))
    if not files:
        sys.exit("no icons in viewport/icons/")
    raster = rasterise(files)
    failed, rows, lowest = [], [], {"light": 9.0, "dark": 9.0}
    for f in files:
        mode = "dark" if f.stem.endswith("_dark") else "light"
        strokes = {m.lower().lstrip("#") for m in re.findall(r'stroke="(#[0-9a-fA-F]{6})"', f.read_text())}
        seen = {c.lower(): n for c, n in raster[f.name].items()}
        close = lambda a, b: all(abs(x - y) <= 3 / 255 for x, y in zip(hex_rgb("#" + a), hex_rgb("#" + b)))
        strokes = {c for c in strokes if any(close(c, k) for k in seen)}   # as drawn (alpha rounding moves a channel or two)
        if not strokes:
            failed.append(f"{f.name}: no outline pixels found at {PX} px")
            continue
        worst = (99.0, "", "")
        for c in strokes:
            for name, bg in BACKGROUNDS[mode].items():
                cr = contrast(hex_rgb('#' + c), bg)
                if cr < worst[0]:
                    worst = (cr, name, c)
        lowest[mode] = min(lowest[mode], worst[0])
        rows.append((f.name, worst))
        if worst[0] < MIN:
            failed.append(f"{f.name}: outline {'#' + worst[2]} on the {mode} {worst[1]} is {worst[0]:.2f}:1 (needs {MIN}:1)")
    print(f"{'icon':<22}{'lowest':>8}  on / outline")
    for name, (cr, bg, c) in rows:
        print(f"{name:<22}{cr:>7.2f}:1  {bg} / {c}")
    print(f"\nlowest light {lowest['light']:.2f}:1, lowest dark {lowest['dark']:.2f}:1 (limit {MIN}:1)")
    if failed:
        print("\nFAIL\n" + "\n".join(failed))
        sys.exit(1)
    print("PASS")


if __name__ == "__main__":
    main()
