"""Draws results.json (probe.py) as shots.svg (qlmanage -t -s 1000 -o . shots.svg makes the PNG): side view with the plan-snap vs arc-length ticks, oblique view of the grid. python3 render.py"""
import json, math
d = json.load(open("results.json")); P = d["points"]; R = d["res"]
def svg_side(x0, y0, sc):
    o = [f'<g transform="translate({x0},{y0})"><text x="0" y="-150" font-size="15" font-weight="bold">Side view (along the board): 50 mm ticks on the wood</text>']
    zs = d["plan_z"]; ys = d["plan_y"]
    pts = " ".join(f"{y*sc:.1f},{-z*sc:.1f}" for y, z in zip(ys, zs))
    arc = [(q[1], q[2]) for s, t, q in P if t == 0]
    o.append(f'<polyline points="{pts}" fill="none" stroke="#999" stroke-width="2"/>')
    for y, z in zip(ys, zs): o.append(f'<line x1="{y*sc:.1f}" y1="{-z*sc:.1f}" x2="{y*sc:.1f}" y2="{-z*sc+16:.1f}" stroke="#c33" stroke-width="1.5"/>')
    for y, z in arc: o.append(f'<circle cx="{y*sc:.1f}" cy="{-z*sc-14:.1f}" r="2.6" fill="#17a"/>')
    o.append(f'<text x="0" y="40" font-size="12" fill="#c33">red: plan snap (today on a flat grid): {R["plan_snap_spacing_on_wood_mm"]["min"]:.0f} to {R["plan_snap_spacing_on_wood_mm"]["max"]:.0f} mm apart on the wood</text>')
    o.append(f'<text x="0" y="58" font-size="12" fill="#17a">blue: arc-length grid: {R["arc_snap_spacing_on_wood_mm"]:.0f} mm apart on the wood, everywhere</text></g>')
    return "".join(o)
def svg_obl(x0, y0, sc):
    ca, sa = math.cos(0.5), math.sin(0.5)
    def pr(q):
        x, y, z = q
        return (x0 + (y + x * 0.5) * sc, y0 - (z + x * 0.35) * sc)
    o = ['<text x="%d" y="%d" font-size="15" font-weight="bold">Oblique: grid on the board\'s curved face (s along the arc, t along the board)</text>' % (x0, y0 - 260)]
    rows = {}
    for s, t, q in P: rows.setdefault(s, []).append((t, q)); 
    cols = {}
    for s, t, q in P: cols.setdefault(t, []).append((s, q))
    for s, r in rows.items(): o.append('<polyline fill="none" stroke="#17a" stroke-width="0.8" points="%s"/>' % " ".join("%.1f,%.1f" % pr(q) for t, q in r))
    for t, c in cols.items(): o.append('<polyline fill="none" stroke="#17a" stroke-width="0.8" points="%s"/>' % " ".join("%.1f,%.1f" % pr(q) for s, q in c))
    for s, t, q in P:
        if s % 250 == 0 and t % 250 == 0: o.append('<circle cx="%.1f" cy="%.1f" r="4" fill="#e80"/>' % pr(q))
    return "".join(o)
body = svg_side(40, 230, 0.55) + svg_obl(30, 800, 0.4)
open("shots.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="900" viewBox="0 0 1000 900"><rect width="1000" height="900" fill="white"/>{body}</svg>')
