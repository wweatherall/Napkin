# T294-T297: four new features, FreeCAD native first (H358)

William, 2026-12-07: "Push or pull into a point. Connect two 2D drawings with a curve. Make 2D objects on slants. A rotate tool."
Probes: `probes/H358-four-features/` (FreeCAD 1.1.4, rerun with `tools/freecad_probe.py`). Mock-up: [T294-T297-four-features.svg](T294-T297-four-features.svg). Nothing built.

## What FreeCAD does natively

| Idea | Works | Doesn't | Kept by geometry (A03)? |
|---|---|---|---|
| T294 point | `PartDesign::AdditiveLoft` from the drawing to a point-only sketch (a placed `Sketcher` with one `Part.Point`) or a `PartDesign::Point`: a true apex (9 faces, 9 vertices, volume = base + h·A/3 exactly). `SubtractiveLoft` the same way makes a pyramid dimple (volume exact). Moving the apex sketch's Placement recomputes it. `Revolution` of a triangle gives a true cone (2 faces). | Pad/Pocket `TaperAngle` can't end in a point: at exactly atan(half/height) the shape is null (`Invalid`); just short of it (50 over 41) a frustum with a small flat top. Taper sign: negative narrows. A tiny square loft section is not a point (12 vertices). | Yes: the profile sketch and apex sketch are placed (MapMode Deactivated) like every Napkin sketch. |
| T295 connect | `AdditiveLoft` between two drawings on any planes (parallel, tilted, rect to circle): valid solid. With a third section the smooth loft bows (a gentle S; it overshoots the sections' box: x to 120 where the sections reach 80), ruled kinks at each section. `AdditivePipe`: a rect swept along a line+arc spine (a bent part), valid; `Sections` shrink the profile along the spine. A drawing on a face to one floating in air also works (loft from the top face makes one solid). | With only two sections ruled and smooth are identical (straight). Pipe needs a spine drawn as its own sketch. | Yes, sections and spine are placed sketches. |
| T296 slant | A placed sketch needs only a Placement: a rotation about an edge (axis = edge direction, point on it) or a frame from three points. Stored as `MapMode Deactivated`, a plain Placement, survives save and reopen exactly (30° about X at (0,0,40) came back as 30°). Pocket and Pad from it cut or grow perpendicular to the slant. `PartDesign::Plane` placed the same way is also valid. | Nothing found. Pocket/Pad Length is measured along the sketch normal, not vertical. | Yes: the plane is the Placement; the picked edge or points are not stored (like a face drawn on today). |
| T297 rotate | Rotating a Body's `Placement` about an axis through a point: valid, volume unchanged, the feature stack and sketches (body-local) untouched, Pad Length still editable. A `Link` rotated alone leaves the original alone and follows later edits of the original (volume checked after a Length change). Rotating the host Body of a `LinearPattern` row keeps the row (3 solids, same volume). `PartDesign::PolarPattern` (one Body, 6 over 90° is an edit away) and Draft `PolarArray` (separate Link copies, `NumberPolar`/`Angle` editable) both work. A 90° turn lands on exact coordinates. | A single station of a LinearPattern has no Placement of its own: rotating one station means detaching it first (what Move already does). PolarPattern copies that overlap fuse into one solid. | Yes. |

## Proposed tools (G03: SketchUp's feel)

**T297 Rotate (new tool, key Q).** SketchUp's protractor. Click the centre (snaps to vertices, edge midpoints, face centres; the protractor lies on the face under the cursor, or on the ground); click on the start of the angle (a red/green/blue axis guide when on one); move to turn: the draft (amber) rotates at once (G01) and the angle reads in the measure box. Click or type (`40`, `40deg`, `-15`; a bare number is degrees). Angles snap to 15° unless Shift. Option copies (like Move), `5x` or `/5` over the typed angle makes polar copies. Op: `rotate` with `targets`, `centre`, `axis`, `angle`, `copy`, `count`. FreeCAD side: change the Body's or Link's `Placement` (a move, only turned), so links and rows follow; rotating a station of a row detaches it first, like Move does; polar copies become a `PartDesign::PolarPattern` in a single-Body row (as Napkin's linear rows are) or Link copies (Draft PolarArray) for components. Rotation about a point does not need the face, only an axis: the face normal under the centre click, else Z; Tab cycles red/green/blue.

**T296 Slanted drawing plane.** A variant of the plane the drawing tools draw on, not a new tool: Rectangle/Circle/Line today draw on the face under the cursor or the ground. Add a tool-less step: press `Tab` before the first click (hint: "Tilt plane") to pick an edge or a line on the face, then drag up or type an angle (`30` / `30deg`); the amber plane rotates about that edge. Alternative: click three points. The next click starts the drawing on that plane. Same sketch as today with a tilted Placement (no new feature). Draft on a face that is already sloped has worked since H350.

**T295 Connect (Loft).** A variant of Push/Pull ("Connect", from its arrow, I97): click one drawing (or a face), then another; amber loft draft; `Tab` Smooth/Ruled; a third click adds a section. FreeCAD side: `AdditiveLoft` (from a face drawing) or a separate Body when neither drawing is on a board. A bent part along a path (Pipe) is a second variant "Sweep along a path" (pick the profile, then the path drawn as a line/arc/curve): ask William which he means first. A woodworker joining two shapes with a curve most likely means a transition (a loft: a chair leg flaring into a seat, a leg tapering) or a bent lamination (a sweep). Both work.

**T294 To a point.** A third Push/Pull variant ("To a point", key P): pick the drawing, move to the apex (snapping to vertices, edge midpoints, the profile centre; or height by typing). Adds `AdditiveLoft` to a placed point sketch (pull) or `SubtractiveLoft` (push into a board: a pyramid dimple, violet cut). Round profiles to a point (cones) use the same Loft. A round turned spire would be Revolution, which is a different feature (lathe) and is left out.

## Rank

By value for woodworking, then effort (S small, M medium, L large):
1. **Rotate** (T297): high value (every angled joint, a leg splay, a roof rafter), effort M (new tool and protractor; the FreeCAD side is a Placement change on what Move already moves, plus detach/rows). Do first.
2. **Slanted plane** (T296): high (rafters, stair stringers, tapered legs), effort M (a Tab step in the drawing tools; Placement only). Do second; pairs with Rotate.
3. **Connect** (T295): medium (tapering shapes, curved legs), effort L (two picks, section handling, ruled/smooth, two variants, the rows interplay).
4. **To a point** (T294): lower (spires, pyramid bits: rarely needed in shop work), effort M (Loft to a point; no face-count surprises). Last; cheap if Connect lands first (same Loft).

## Questions for William
1. **Rotate**: should the angle snap to 15° by default (SketchUp does, Shift frees), and is key Q right?
2. **Slant**: Tab inside Rectangle/Circle (my pick), or its own "Plane" tool first (like SketchUp's none) so you can place a plane and draw on it later?
3. **Connect**: which did you mean first, a loft between shapes (transition) or a sweep along a path (a bent part)? I'd build the loft first.
4. **To a point**: apex by dragging from the drawing's centre only, or any point in space (free apex)?
5. Order: Rotate, Slant, Connect, Point? Or a different one?

## William's answers (2026-12-07, through job.py wait)
1. Rotate: 15° snap and key Q, yes.
2. Slant: a Tab step inside Rectangle, Circle, Polygon and Line.
3. Connect: look into both, so the loft and the sweep are both kept (two variants); no order was given between them.
4. To a point: both ways. A free apex, and a "locked on" version that snaps to a vertex, edge or the profile centre.
5. Order Rotate, Slant, Connect, Point: yes.
