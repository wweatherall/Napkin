# T-new-3 — Grid snap in an imperial model snaps to imperial steps, not 10 mm (William 2026-12-10 2...

Status: Open | Covers: viewport/inference.gd, viewport/units.gd

Grid snap in an imperial model snaps to imperial steps, not 10 mm (William 2026-12-10 223452)

Result / next step: Confirmed by H432: Inference.grid is 10 mm whatever the units; the bundle's rects sit at 160/880, 20/910 mm (30 x 130 mm in a fractional-inch model) while the drawn grid is inches. Asked William which step (fixed 1/8 in? the visible minor grid?).
