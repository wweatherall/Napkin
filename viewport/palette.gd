extends RefCounted
# One meaning per colour (G07, I85): blue is selected, teal is linked, graphite is a 2D drawing,
# violet cuts, red rejects, amber is new, green is the step a board's Board history shows. Axis guides and snap markers keep their own colours (presenter.gd).

# H626: the colours of a formula's reference tokens, in the order a cell's references are named. Told apart by
# lightness as well as hue (about 0.19, 0.43, 0.60, 0.75 relative luminance), so they still read in greyscale (G20).
const TOKEN_COLOURS: Array[Color] = [Color(0.15, 0.30, 0.75), Color(0.15, 0.60, 0.25), Color(0.95, 0.55, 0.75),
	Color(0.45, 0.85, 0.90)]

const SELECTED := Color(0.1, 0.45, 1.0, 0.35)       # what the Select tool picked, and box selection
const HOVER := Color(0.2, 0.45, 1.0, 0.45)          # about to be picked
const SELECTION_BOX := Color(0.2, 0.45, 0.95)       # box dragged left to right (right to left stays green)
const LINKED := Color(0.1, 0.65, 0.6, 0.28)         # teal: copies while you edit one, an array's original
const LINKED_LINE := Color(0.1, 0.65, 0.6, 0.7)
const DRAWING_FILL := Color(0.3, 0.32, 0.36, 0.4)   # graphite: drawn rectangles, circles, polygons
const DRAWING_LINE := Color(0.22, 0.24, 0.28)       # graphite: drawn lines and arcs, and outlines
const MODE_BADGE := Color(1.0, 0.78, 0.25)           # amber: a ⌥ / ⇧ mode is on (the cursor badge, H680; the draft's colour)
const MODE_BADGE_TEXT := Color(0.16, 0.11, 0.0)       # dark brown on amber: 10:1 on any ground
const CUT := Color(0.5, 0.3, 0.85, 0.45)            # violet
const SHOWN_STEP := Color(0.13, 0.55, 0.27)          # green: the step a board is shown at in Board history (H424; white text 4.3:1)
const STEP_LINE := Color(0.5, 0.5, 0.55, 0.6)        # muted grey: a later step's outline, and the line joining the steps in order (H451)
const STEP_LINE_SHOWN := Color(0.48, 0.53, 0.49, 0.6) # grey-green: the line up to the shown step (H505)
const SURFACE_GRID := Color(0.25, 0.32, 0.45, 0.5)     # slate: the faint grid on the face under the cursor (H526), the ground grid's meaning

const STATUS_WAITING := Color(0.75, 0.45, 0.0)
const STATUS_CONFIRMED := Color(0.1, 0.5, 0.15)
const STATUS_ERROR := Color(0.75, 0.1, 0.1)
