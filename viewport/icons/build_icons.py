#!/usr/bin/env python3
"""Writes the toolbar icons: <id>.svg for the light toolbar and <id>_dark.svg for the dark one (H323).

William's picks (I96): Opus's shapes for Select, Line, Push/Pull, Move, Undo, Redo, Drawing, New board and Properties,
Neon's for Paint, Rectangle, Circle, Polygon, Guide and Grid snap, Sol's for Arc, and a Fillet drawn in the same style (H327). All on one 24 px grid, one
outline weight (1.5), round joins, and Neon's colours (wood, graphite, sage, steel). Outlines are the ink, the only
thing that changes between light and dark (and the paper fill), so the outline keeps 3:1 against the toolbar.
Run: python3 viewport/icons/build_icons.py   (tools/check_icon_contrast.py checks the result)."""
import pathlib

HERE = pathlib.Path(__file__).parent
WOOD1, WOOD2, WOOD3 = "#ecc88e", "#cc9355", "#945e2f"
SAGE, STEEL = "#64a660", "#b4bcc8"
LIGHT = {"ink": "#2d3037", "ink2": "#5c616b", "paper": "#f7f3ea"}
DARK = {"ink": "#f0ebdf", "ink2": "#d2d6de", "paper": "#46474d"}
W = 1.5


def icons(p):
    i, i2, pa = p["ink"], p["ink2"], p["paper"]
    st = f'stroke="{i}" stroke-width="{W}" stroke-linecap="round" stroke-linejoin="round"'
    dot = lambda x, y, r, f: f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{i}" stroke-width="1.3"/>'
    out = {}
    out["select"] = f'<path d="M6 3.5V18.5L9.8 15L12.6 20.8L14.9 19.7L12.2 14H17.3Z" fill="{pa}" {st}/>'
    out["line"] = f'<path d="M5 19L19 5" fill="none" {st}/>' + dot(5, 19, 2.3, WOOD1) + dot(19, 5, 2.3, WOOD1)
    out["push"] = (f'<path d="M3 15.5L12 11.5L21 15.5L12 19.5Z" fill="{WOOD1}" {st}/>'
                   f'<path d="M3 15.5V18L12 22L21 18V15.5L12 19.5Z" fill="{WOOD3}" {st}/>'
                   f'<path d="M12 15.5V3.5M8.8 6.7L12 3.5L15.2 6.7" fill="none" {st}/>')
    out["move"] = (f'<path d="M12 2.8V7.5M12 16.5V21.2M2.8 12H7.5M16.5 12H21.2" fill="none" {st}/>'
                   f'<path d="M9.8 5L12 2.8L14.2 5M9.8 19L12 21.2L14.2 19M5 9.8L2.8 12L5 14.2M19 9.8L21.2 12L19 14.2" fill="none" {st}/>'
                   + dot(12, 12, 2.6, WOOD2))
    out["undo"] = f'<path d="M8.5 5L4.5 9L8.5 13M4.5 9H14.5A5 5 0 0 1 14.5 19H9" fill="none" {st}/>'
    out["redo"] = f'<path d="M15.5 5L19.5 9L15.5 13M19.5 9H9.5A5 5 0 0 0 9.5 19H15" fill="none" {st}/>'
    out["plans"] = (f'<rect x="2" y="4" width="20" height="16" rx="1" fill="{pa}" {st}/>'
                    f'<path d="M5 7h5v3H5z M5 13h5v4H5z M14 13h3v4h-3z M14 8l3-2 3 2-3 2z" {st} fill="none"/>')
    out["drawing"] = (f'<path d="M5 2.5H15L19 6.5V21.5H5Z" fill="{pa}" {st}/>'
                      f'<path d="M15 2.5V6.5H19" fill="none" {st}/>'
                      f'<path d="M8 9.5H16V13.5H8Z" fill="{WOOD1}" stroke="{i}" stroke-width="1.2" stroke-linejoin="round"/>'
                      f'<path d="M8 17.5H16M8 16.3V18.7M16 16.3V18.7" fill="none" stroke="{i}" stroke-width="1.2" stroke-linecap="round"/>')
    out["newboard"] = (f'<path d="M2.5 16L9 13L15.5 16L9 19Z" fill="{WOOD1}" {st}/>'
                       f'<path d="M2.5 16V18L9 21L15.5 18V16L9 19Z" fill="{WOOD3}" {st}/>'
                       f'<path d="M5.5 9.5L9 8L12.5 9.5L9 11Z" fill="{WOOD1}" {st}/>'
                       f'<path d="M5.5 9.5V10.8L9 12.3L12.5 10.8V9.5L9 11Z" fill="{WOOD3}" {st}/>'
                       f'<path d="M18.5 2.5V8.5M15.5 5.5H21.5" fill="none" {st}/>')
    out["properties"] = (f'<path d="M4 6.5H20M4 12H20M4 17.5H20" fill="none" {st}/>'
                         + dot(8, 6.5, 2.4, WOOD1) + dot(15.5, 12, 2.4, SAGE) + dot(10.5, 17.5, 2.4, WOOD2))
    out["paint"] = (f'<path d="M2.8 19.8C5.5 17.6 9.5 17.2 13 18.8C15.2 19.8 18 19.6 20.5 18.2L21 20.8C18 22.4 15 22.2 12.4 21C9.6 19.7 6 20.2 3.4 22Z" fill="{WOOD2}" stroke="{i}" stroke-width="1.2" stroke-linejoin="round"/>'
                    f'<g {st}>'
                    f'<path d="M18.2 2.8C19.5 2 21.1 3.3 20.5 4.7L16 10.8L12.8 7.6Z" fill="{WOOD1}"/>'
                    f'<path d="M12.8 7.6L16 10.8L14 12.8L10.8 9.6Z" fill="{STEEL}"/>'
                    f'<path d="M10.8 9.6L14 12.8L10.6 16.8C9.4 18 7.4 18.1 5.6 17.6C6.2 15.8 6.8 13.8 8 12.6Z" fill="{WOOD3}"/></g>')
    out["rect"] = (f'<rect x="4" y="5.5" width="16" height="13" rx="1" fill="{pa}" {st}/>'
                   f'<path d="M6.5 8L17.5 16" fill="none" stroke="{i2}" stroke-width="1.3" stroke-dasharray="2.2 2" stroke-linecap="round"/>'
                   + dot(4.5, 6, 2.3, WOOD1) + dot(19.5, 18, 2.3, WOOD1))
    out["circle"] = (f'<circle cx="12" cy="12" r="8.2" fill="{pa}" {st}/>'
                     f'<path d="M12 12L18.2 7" fill="none" stroke="{i2}" stroke-width="1.4" stroke-linecap="round"/>'
                     f'<circle cx="12" cy="12" r="1.8" fill="{i}"/>' + dot(18.4, 6.8, 2.3, WOOD1))
    out["sphere"] = (f'<circle cx="12" cy="12" r="8.2" fill="{WOOD1}" {st}/>'
                     f'<ellipse cx="12" cy="12" rx="8.1" ry="3" fill="none" stroke="{i2}" stroke-width="1.2" stroke-dasharray="2.4 2"/>'
                     f'<path d="M7.8 8.4A5.8 5.8 0 0 1 13.6 6.2" fill="none" stroke="{pa}" stroke-width="1.6" stroke-linecap="round" opacity="0.85"/>'
                     f'<ellipse cx="12" cy="12" rx="3.4" ry="8.1" fill="none" stroke="{i2}" stroke-width="1.0" opacity="0.45"/>')
    # Revolve (H847, T607): a half outline beside its dotted centre line, and the turn it makes round it.
    out["revolve"] = (f'<path d="M12 5.2H16.2C18.6 8.4 14.4 11 15.4 13.4C16.2 15.2 18.6 15.6 18.6 18H12Z" fill="{WOOD1}" {st}/>'
                      f'<path d="M12 2V22" fill="none" stroke="{i}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"/>'
                      f'<path d="M8.5 8.2C4 9.4 4 14.6 8.5 15.8M6.2 16.9L8.7 15.8L7.5 13.3" fill="none" {st}/>')
    out["polygon"] = (f'<polygon points="12,3.5 19.4,7.75 19.4,16.25 12,20.5 4.6,16.25 4.6,7.75" fill="{pa}" {st}/>'
                      f'<circle cx="12" cy="12" r="1.6" fill="{i}"/>' + dot(12, 3.8, 2.2, WOOD1) + dot(19.2, 16.2, 2.2, WOOD1))
    # Hole (H414, William 2026-12-10 224528 'icon should be a screw'): a countersunk wood screw, head up.
    out["hole"] = (f'<path d="M5.5 3H18.5L14 7.5H10Z" fill="{STEEL}" {st}/>'
                   f'<path d="M10 7.5V16.5L12 21.5L14 16.5V7.5" fill="{STEEL}" {st}/>'
                   f'<path d="M8.6 10.2L15.4 8.8M8.6 13.2L15.4 11.8M8.6 16.2L15.4 14.8" fill="none" {st}/>'
                   f'<path d="M12 3V5" fill="none" stroke="{i}" stroke-width="1.2" stroke-linecap="round"/>')
    out["grid"] = (f'<rect x="3.2" y="3.2" width="17.6" height="17.6" rx="2.5" fill="{pa}" {st}/>'
                   f'<path d="M8.8 4.2V19.8M15.2 4.2V19.8M4.2 8.8H19.8M4.2 15.2H19.8" fill="none" stroke="{i2}" stroke-width="1.2"/>'
                   + dot(15.2, 8.8, 2.6, SAGE))
    out["arc"] = (f'<path d="M4 17H20" fill="none" stroke="{i2}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"/>'
                  f'<path d="M4 17A8 8 0 0 1 20 17" fill="none" {st}/>' + dot(4, 17, 2.1, WOOD1) + dot(20, 17, 2.1, WOOD1))
    out["curve"] = (f'<path d="M5 18L8 6L16 6L19 18" fill="none" stroke="{i2}" stroke-width="1.3" stroke-dasharray="2.2 2" stroke-linecap="round" stroke-linejoin="round"/>'
                    f'<path d="M5 18C7 4 17 4 19 18" fill="none" {st}/>' + dot(5, 18, 2.3, WOOD1) + dot(19, 18, 2.3, WOOD1))
    # Rotate (H370; William 2026-12-10 224244): an implied circle, two arrows chasing each other round it
    # (counter-clockwise, as a positive angle), about the centre dot.
    out["rotate"] = (f'<path d="M18.5 8.25A7.5 7.5 0 0 0 4.95 9.43M7.2 8.13L4.95 9.43L4.06 6.99" fill="none" {st}/>'
                     f'<path d="M5.5 15.75A7.5 7.5 0 0 0 19.05 14.57M16.8 15.87L19.05 14.57L19.94 17.01" fill="none" {st}/>'
                     f'<circle cx="12" cy="12" r="1.8" fill="{WOOD2}" stroke="{i}" stroke-width="1.2"/>')
    # Scale (H846, T606): a small board in the corner of the bigger one it becomes, the arrow from corner to corner.
    out["scale"] = (f'<rect x="3.5" y="3.5" width="17" height="17" rx="1" fill="none" stroke="{i2}" stroke-width="1.3" stroke-dasharray="2.4 2"/>'
                    f'<rect x="3.5" y="11.5" width="9" height="9" rx="1" fill="{WOOD1}" {st}/>'
                    f'<path d="M10 14L18.5 5.5M13.5 5.5H18.5V10.5" fill="none" {st}/>'
                    + dot(20.5, 3.5, 2.2, WOOD1))
    out["arrow_down"] = f'<path d="M6 9.5L12 15.5L18 9.5" fill="none" {st}/>'
    # T290: variant icons. Each shows how it is made: Rotated Rectangle's tilted edge, Centre Arc's radius, Copy's
    # dashed second piece, Mirror's plane, Separate piece's lifted-off block.
    out["rect_rotated"] = (f'<path d="M4 14L14 4L20 10L10 20Z" fill="{pa}" {st}/>'
                           f'<path d="M4 14L14 4" fill="none" stroke="{i2}" stroke-width="1.3" stroke-dasharray="2.2 2" stroke-linecap="round"/>'
                           + dot(4, 14, 2.3, WOOD1) + dot(14, 4, 2.3, WOOD1) + dot(10, 20, 2.3, WOOD1))
    out["arc_centre"] = (f'<path d="M18 13A7 7 0 0 0 6 7.8" fill="none" {st}/>'
                         f'<path d="M11 13L18 13" fill="none" stroke="{i2}" stroke-width="1.4" stroke-linecap="round" stroke-dasharray="1 3"/>'
                         f'<circle cx="11" cy="13" r="1.8" fill="{i}"/>' + dot(18, 13, 2.1, WOOD1) + dot(6, 7.8, 2.1, WOOD1))
    dash = f'stroke="{i2}" stroke-width="1.3" stroke-dasharray="2.2 2" stroke-linecap="round" stroke-linejoin="round"'
    out["move_copy"] = (f'<rect x="3.5" y="9" width="8" height="9" rx="1" fill="{WOOD1}" {st}/>'
                        f'<rect x="13.5" y="9" width="7" height="9" rx="1" fill="none" {dash}/>'
                        f'<path d="M12 5.5H18M15.5 3L18 5.5L15.5 8" fill="none" {st}/>')
    out["move_mirror"] = (f'<path d="M12 3V21" fill="none" {dash}/>'
                          f'<path d="M3.5 8L9.5 12L3.5 16Z" fill="{WOOD1}" {st}/>'
                          f'<path d="M20.5 8L14.5 12L20.5 16Z" fill="{pa}" {st}/>')
    out["move_mirror_copy"] = (f'<path d="M12 3V21" fill="none" {dash}/>'
                               f'<path d="M3.5 8L9.5 12L3.5 16Z" fill="{WOOD1}" {st}/>'
                               f'<path d="M20.5 8L14.5 12L20.5 16Z" fill="none" {dash}/>'
                               f'<path d="M12 5.5H17M15 3.5L17 5.5L15 7.5" fill="none" {st}/>')
    out["push_separate"] = (f'<path d="M3 17L12 13L21 17L12 21Z" fill="{WOOD1}" {st}/>'
                            f'<path d="M3 17V19.5L12 23.5L21 19.5V17L12 21Z" fill="{WOOD3}" {st}/>'
                            f'<path d="M8 8.5L12 6.7L16 8.5L12 10.3Z" fill="{WOOD1}" {st}/>'
                            f'<path d="M12 3.5V6M10.5 5L12 3.5L13.5 5" fill="none" {st}/>')
    # H680 (I119): Push/Pull joined (the pulled piece fuses to the block below) and Rotate's copy (a dashed second ring).
    out["push_join"] = (f'<path d="M3 15.5L12 11.5L21 15.5L12 19.5Z" fill="{WOOD1}" {st}/>'
                        f'<path d="M3 15.5V18L12 22L21 18V15.5L12 19.5Z" fill="{WOOD3}" {st}/>'
                        f'<path d="M7.5 13.3V8.7L12 6.7L16.5 8.7V13.3" fill="{WOOD1}" {st}/>'
                        f'<path d="M12 3.5V6M10.5 5L12 3.5L13.5 5" fill="none" {st}/>')
    out["rotate_copy"] = (f'<path d="M17.5 8.25A6 6 0 0 0 6.6 9.2M8.4 8.2L6.6 9.2L5.9 7.3" fill="none" {st}/>'
                          f'<path d="M6.5 15.75A6 6 0 0 0 17.4 14.8M15.6 15.8L17.4 14.8L18.1 16.7" fill="none" {st}/>'
                          f'<circle cx="12" cy="12" r="1.8" fill="{WOOD2}" stroke="{i}" stroke-width="1.2"/>'
                          f'<circle cx="12" cy="12" r="10" fill="none" {dash}/>')
    # Connect / Loft (H373): a wider base shape smoothly flaring into a smaller oval above it.
    out["connect"] = (f'<path d="M3.5 16.5C5.5 13 6.5 9.5 6.5 6.5H17.5C17.5 9.5 18.5 13 20.5 16.5L12 20.2Z" fill="{WOOD1}" {st}/>'
                      f'<path d="M3.5 16.5L12 20.2L20.5 16.5" fill="none" {st}/>'
                      f'<ellipse cx="12" cy="6.5" rx="5.5" ry="2.4" fill="{pa}" {st}/>'
                      f'<path d="M12 20.2V8.9" fill="none" stroke="{WOOD3}" stroke-width="1.2" stroke-linecap="round"/>')
    # Sweep along a path (H374): a bent rectangular section swept along a curved path.
    out["sweep"] = (f'<path d="M4.5 19.5C4.5 11.5 9.5 6.5 17.5 6.5L19.5 10.5C13 10.5 9.5 13.5 9.5 19.5Z" fill="{WOOD1}" {st}/>'
                    f'<rect x="3.5" y="16.5" width="7" height="4" rx="0.5" fill="{pa}" {st}/>'
                    f'<path d="M7 16.5C7 11.5 11 8.5 18.5 8.5" fill="none" stroke="{WOOD3}" stroke-width="1.2" stroke-linecap="round"/>')
    # To a point (H375): a base shape tapering to a single sharp apex.
    out["to_point"] = (f'<path d="M4 17.5L12 4.5L20 17.5L12 21Z" fill="{WOOD1}" {st}/>'
                       f'<path d="M12 4.5V21" fill="none" {st}/>'
                       f'<path d="M4 17.5L12 21L20 17.5" fill="none" {st}/>'
                       + dot(12, 4.5, 2.0, pa))
    # Fillet (H327): a board seen from the end with its top corner rounded over, as a router bit leaves it; the
    # dashes are the sharp corner that was there.
    out["fillet"] = (f'<path d="M8 4H20V16" fill="none" stroke="{i2}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"/>'
                     f'<path d="M4 20H20V16A12 12 0 0 0 8 4H4Z" fill="{WOOD1}" {st}/>'
                     f'<path d="M4 15.5H15.5" fill="none" stroke="{WOOD3}" stroke-width="1.3" stroke-linecap="round"/>' + dot(20, 16, 2.2, WOOD2) + dot(8, 4, 2.2, WOOD2))
    # Chamfer (H356): the same board end as Fillet's, its corner cut flat instead of rounded.
    out["chamfer"] = (f'<path d="M13 4H20V11" fill="none" stroke="{i2}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"/>'
                      f'<path d="M4 20H20V11L13 4H4Z" fill="{WOOD1}" {st}/>'
                      f'<path d="M4 15.5H15.5" fill="none" stroke="{WOOD3}" stroke-width="1.3" stroke-linecap="round"/>' + dot(20, 11, 2.2, WOOD2) + dot(13, 4, 2.2, WOOD2))
    # Profile cut and Profile add (H361): the board end with a cove routed out of its corner; an inside corner
    # with a cove moulding filling it (the new part in the added-material colour).
    out["profile_cut"] = (f'<path d="M13 4H20V11" fill="none" stroke="{i2}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"/>'
                          f'<path d="M4 20H20V11A7 7 0 0 1 13 4H4Z" fill="{WOOD1}" {st}/>'
                          f'<path d="M4 15.5H15.5" fill="none" stroke="{WOOD3}" stroke-width="1.3" stroke-linecap="round"/>' + dot(20, 11, 2.2, WOOD2) + dot(13, 4, 2.2, WOOD2))
    out["profile_add"] = (f'<path d="M4 4H9V14H20V20H4Z" fill="{WOOD1}" {st}/>'
                          f'<path d="M9 8A6 6 0 0 0 15 14H9Z" fill="{pa}" {st}/>')
    # Render (H509): a framed picture of a wooden box under a small sun.
    out["render"] = (f'<rect x="2.5" y="4" width="19" height="16" rx="1.5" fill="{pa}" {st}/>'
                     f'<path d="M11.5 9L17 11.5L11.5 14L6 11.5Z" fill="{WOOD1}" stroke="{i}" stroke-width="1.2" stroke-linejoin="round"/>'
                     f'<path d="M6 11.5V14.5L11.5 17L17 14.5V11.5L11.5 14Z" fill="{WOOD3}" stroke="{i}" stroke-width="1.2" stroke-linejoin="round"/>'
                     f'<circle cx="18" cy="7.5" r="1.5" fill="{i2}"/>')
    # Solid tools (H355): two overlapping boxes, the first (cutter) up and left, the second down and right.
    dashed = f'fill="none" stroke="{i2}" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 3"'
    out["solid_union"] = f'<path d="M3 3H15V9H21V21H9V15H3Z" fill="{WOOD1}" {st}/>'
    out["solid_subtract"] = (f'<path d="M3 3H15V9" {dashed}/><path d="M3 3V15H9" {dashed}/>'
                             f'<path d="M15 9H21V21H9V15H15Z" fill="{WOOD1}" {st}/>')
    out["solid_intersect"] = (f'<path d="M3 3H15V9H21V21H9V15H3Z" {dashed}/>'
                              f'<path d="M9 9H15V15H9Z" fill="{WOOD1}" {st}/>')
    out["solid_trim"] = (f'<path d="M15 9H21V21H9V15H15Z" fill="{WOOD1}" {st}/>'
                         f'<path d="M3 3H15V15H3Z" fill="{SAGE}" fill-opacity="0.55" {st}/>')
    # Group (H378): two boards inside a dashed group outline.
    out["group"] = (f'<rect x="3" y="3" width="18" height="18" rx="1.5" {dashed}/>'
                    f'<rect x="5.5" y="6" width="8" height="6.5" rx="0.8" fill="{WOOD1}" {st}/>'
                    f'<rect x="10.5" y="11.5" width="8" height="6.5" rx="0.8" fill="{WOOD2}" {st}/>')
    # Guide (H327): William's own tape measure (docs/design/toolbar-icons/william/guide.svg), his shapes and yellow.
    # Only the outline colour follows the bar; the dark parts stay dark and the blade takes the paper colour.
    Y, D = "#F4DC28", "#2A2928"
    out["guide"] = (f'<g stroke="{i}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round">'
        f'<path fill="{Y}" d="M2.8 15.7V10.4C2.8 5.9 6 3.1 10.4 3.1C14.8 3.1 17.2 6 17.2 10.4V16.3C17.2 18.7 15.2 20.3 12.5 20.3H7.1C4.4 20.3 2.8 18.5 2.8 15.7Z"/>'
        f'<path fill="{D}" d="M4.3 9.2C5.2 5.9 8 4.4 10.8 4.4C13 4.4 14.8 5.2 16.1 6.7C14.5 7 13.5 7.8 12.5 8.9C11.4 10.1 10.2 10.6 8.4 10.6C6.8 10.6 5.4 10.1 4.3 9.2Z"/>'
        f'<circle cx="8.2" cy="13.2" r="4.2" fill="none"/><circle cx="8.2" cy="13.2" r="2.6" fill="{D}" stroke-width="1.2"/>'
        f'<rect x="12.7" y="7.5" width="3.1" height="3.4" rx="0.7" fill="{D}" transform="rotate(-18 14.25 9.2)"/>'
        f'<path d="M13.2 8.6L15.2 7.9M13.5 9.7L15.5 9" fill="none" stroke="#d2d6de" stroke-width="0.9"/>'
        f'<path fill="{pa}" d="M14.2 16.1L21.1 17.1C21.7 17.2 22 17.5 22 18C22 18.5 21.7 18.9 21.1 18.9H15.1C14.5 18.9 14 18.4 14 17.8C14 17.6 14.1 17.2 14.2 16.1Z" stroke-width="1.3"/>'
        f'<path d="M16 16.7V18M17.9 17V18.3M19.8 17.2V18.5" fill="none" stroke-width="0.9"/>'
        f'<path fill="{STEEL}" d="M21.2 17.2C22 16.6 22.6 16.7 22.6 17.5V19.1C22.6 19.7 22.2 20.1 21.5 20.3L20.8 20.5V18.7C20.8 18.1 21 17.6 21.2 17.2Z" stroke-width="1.3"/></g>')
    return out


def main():
    for name, pal in (("", LIGHT), ("_dark", DARK)):
        for tid, body in icons(pal).items():
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
                   f'{body}</svg>\n')
            (HERE / f"{tid}{name}.svg").write_text(svg)
    print(f"wrote {len(icons(LIGHT)) * 2} icons in {HERE}")


if __name__ == "__main__":
    main()
