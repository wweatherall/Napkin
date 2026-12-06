#!/usr/bin/env python3
"""Build index.html from the SVGs beside it (H312): the set at 1x and 2x with each tool's name and key, and Napkin's
toolbar strip with today's words next to the icons, light and dark. The SVGs go in inline, so the page needs no
network and the icons take the page's ink colour. Rerun after editing an SVG: python3 build.py"""
import html, pathlib, re

HERE = pathlib.Path(__file__).parent
# toolbar order (viewport/tool_registry.gd orders, then ui.gd's commands, toggles and Properties): id, name, key, kind
ITEMS = [("select", "Select", "Space", "tool"), ("paint", "Paint", "", "tool"), ("rect", "Rectangle", "R", "tool"),
         ("circle", "Circle", "C", "tool"), ("polygon", "Polygon", "", "tool"), ("line", "Line", "L", "tool"),
         ("arc", "Arc", "A", "tool"), ("push", "Push/Pull", "P", "tool"), ("guide", "Guide", "T", "tool"),
         ("move", "Move", "M", "tool"), ("undo", "Undo", "⌘Z", "cmd"), ("redo", "Redo", "⇧⌘Z", "cmd"),
         ("drawing", "Drawing", "D", "cmd"), ("grid", "Grid snap", "G", "toggle"),
         ("newboard", "New board", "B", "toggle"), ("properties", "Properties", "", "cmd")]


def check():
    """Every tool in viewport/tools/ has an entry and an SVG; every SVG parses and is under 4 KB."""
    import xml.etree.ElementTree as ET
    tools = HERE.parents[3] / "viewport" / "tools"
    ids = {m.group(1) for f in tools.glob("*.gd") for m in re.finditer(r'const TOOL := \{"id": "(\w+)"', f.read_text())}
    missing = sorted(ids - {i for i, *_ in ITEMS})
    assert not missing, f"no icon entry for tool(s) {missing}"
    for i, *_ in ITEMS:
        f = HERE / f"{i}.svg"
        ET.parse(f)
        assert f.stat().st_size < 4096, f"{f.name} is {f.stat().st_size} bytes"
    return len(ids)


def svg(i, size):
    s = (HERE / f"{i}.svg").read_text().strip()
    s = re.sub(r'<title>.*?</title>', '', s)
    return s.replace('width="24" height="24"', f'width="{size}" height="{size}"').replace(' color="#2c2c30"', '')


def label(name, key):
    return f"{name} ({key})" if key else name


def grid(size):
    cells = "".join(f'<figure>{svg(i, size)}<figcaption>{html.escape(n)}<kbd>{html.escape(k) or "—"}</kbd>'
                    f'</figcaption></figure>' for i, n, k, _ in ITEMS)
    return f'<div class="grid s{size}">{cells}</div>'


def strip(icons):
    def seg(items, sel):
        out = []
        for i, n, k, _ in items:
            inner = svg(i, 20) if icons else html.escape(label(n, k))
            out.append(f'<span class="seg{" on" if i in sel else ""}{" ic" if icons else ""}" '
                       f'title="{html.escape(label(n, k))}">{inner}</span>')
        return f'<span class="track">{"".join(out)}</span>'
    def btn(i, n, k):
        inner = svg(i, 20) if icons else html.escape(label(n, k) if i != "properties" else n)
        return f'<span class="btn{" ic" if icons else ""}" title="{html.escape(label(n, k))}">{inner}</span>'
    tools = [t for t in ITEMS if t[3] == "tool"]
    toggles = [t for t in ITEMS if t[3] == "toggle"]
    cmds = "".join(btn(i, n, k) for i, n, k, kind in ITEMS if kind == "cmd" and i != "properties")
    return (f'<div class="bar">{seg(tools, {"push"})}{cmds}<span class="gap"></span>{seg(toggles, {"grid"})}'
            f'{btn("properties", "Properties", "")}</div>')


def theme(name):
    return (f'<section class="{name}"><h2>{name.title()}</h2>'
            f'<h3>Toolbar today (words)</h3>{strip(False)}<h3>Toolbar with icons</h3>{strip(True)}'
            f'<h3>1× (24 px)</h3>{grid(24)}<h3>2× (48 px)</h3>{grid(48)}</section>')


CSS = """
body{margin:0;font:13px -apple-system,".AppleSystemUIFont","Helvetica Neue",Arial,sans-serif}
header{padding:20px 24px 4px}h1{font-size:20px;margin:0 0 6px}header p{margin:4px 0;max-width:72em;color:#555}
section{padding:12px 24px 28px}h2{font-size:15px;margin:8px 0}h3{font-size:12px;font-weight:600;margin:18px 0 6px;opacity:.7}
.light{background:#fff;color:#1c1c1f}.dark{background:#1e1e20;color:#ebebed}
.bar{display:flex;align-items:center;gap:8px;padding:7px 10px;font-size:12px;white-space:nowrap;overflow-x:auto}
.light .bar{background:#eeeef0;border-bottom:1px solid #d1d1d1}.dark .bar{background:#2b2b2e;border-bottom:1px solid #121214}
.track{display:inline-flex;gap:2px;padding:2px;border-radius:7px}
.light .track{background:#dbdbe0}.dark .track{background:#3d3d42}
.seg{padding:3px 8px;border-radius:5px;line-height:16px;display:inline-flex;align-items:center}
.seg.ic{padding:3px 5px}.light .seg.on{background:#fff;box-shadow:0 .5px 1px #0002}.dark .seg.on{background:#6e6e75}
.btn{padding:3px 12px;border-radius:6px;line-height:16px;display:inline-flex;align-items:center}
.btn.ic{padding:3px 6px}
.light .btn{background:#fff;border:1px solid #c4c4c9}.dark .btn{background:#5c5c61;border:1px solid #5c5c61}
.gap{flex:1}svg{display:block}
.grid{display:flex;flex-wrap:wrap;gap:10px}
figure{margin:0;width:96px;display:flex;flex-direction:column;align-items:center;gap:6px;padding:10px 4px;border-radius:8px}
.light figure{background:#f4f4f6}.dark figure{background:#2b2b2e}
.s48 figure{width:110px}
figcaption{text-align:center;font-size:11px;line-height:1.4}
kbd{display:block;font:11px ui-monospace,Menlo,monospace;opacity:.65}
"""

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Napkin toolbar icons: Opus set (H312)</title>
<style>{CSS}</style></head><body>
<header><h1>Napkin toolbar icons: Claude (Opus, medium)</h1>
<p>One 24 × 24 icon per toolbar item: the ten tools, Undo, Redo, Drawing, the two toggles and Properties. Hover any
icon in the strips for its tooltip (name and key). Line work takes the toolbar's ink colour, so it follows light and
dark; the only colours are two wood tones (boards and faces) and paper (pointer, sheet, knobs). None of them is blue,
teal, violet, amber or red, which mean selected, linked, cuts, new and rejected (G20).</p>
<p>The strips below copy today's toolbar (viewport/ui.gd) with Push/Pull and Grid snap pressed.</p></header>
{theme("light")}{theme("dark")}
</body></html>
"""
n = check()
(HERE / "index.html").write_text(page)
print(f"index.html: {len(ITEMS)} icons, all {n} registry tools covered")
