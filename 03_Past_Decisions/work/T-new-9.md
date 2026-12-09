# T-new-9 — Leftover region line after pull and faint fillet edge highlight: drawn line r16 from th...

Status: Open | Covers: viewport/document.gd (consumed_rects), viewport/tools/fillet_tool.gd

Leftover region line after pull and faint fillet edge highlight: drawn line r16 from through-cut pp13 stays visible on b5 and interferes with Fillet; picked edges in fillet_tool.gd (dashed 3px BLUE) are hard to see (2026-12-08 210807, 211323)

Result / next step: consumed_rects() intentionally leaves region drawings unconsumed (test_document.gd:277) so adjacent regions can be pushed; needs a rule to retire region lines once their host face is cut away, and a clearer/thicker picked-edge highlight in fillet_tool.gd.
