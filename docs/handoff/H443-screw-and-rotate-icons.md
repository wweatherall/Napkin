### H443 — Icons: the Hole tool shows a screw; Rotate shows two arrows chasing round a circle

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=true

References: William's feedback bundles `2026-12-10 224528` (*"icon should be a screw"*, on the Hole tool) and
`2026-12-10 224244` (*"make rotate an implied circle with two arrows chasing each other"*); H323 (toolbar icons,
`viewport/icons/build_icons.py`); G20 (colours keep their meanings).

Today: `viewport/icons/build_icons.py` draws `hole` as a drilled board (line 58) and `rotate` as a dashed line with an
arc (line 72); `hole.svg`, `rotate.svg` and their `_dark` copies are generated from it.

Reading path: `viewport/icons/build_icons.py` (the style constants, `hole`, `rotate`) → the markup images in the two
bundles (`python3 tools/READ_WILLIAMS_FEEDBACK.py "2026-12-10 224528"`).

Touches: viewport/icons/build_icons.py, viewport/icons/hole.svg, viewport/icons/hole_dark.svg,
viewport/icons/rotate.svg, viewport/icons/rotate_dark.svg

Request:
1. Hole: a wood screw (head, shank, a few threads), in the set's style.
2. Rotate: a circle implied by two curved arrows, each chasing the other's tail.
3. Regenerate the SVGs; pass `tools/check_icon_contrast.py`.

Checks:
- `python3 tools/check_icon_contrast.py`; a screenshot of the toolbar in light and dark, looked at.
