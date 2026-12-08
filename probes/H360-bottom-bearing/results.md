# H360: the bottom-bearing inside cut (FreeCAD 1.1.4)

The bearing rides the wall (the face that is not the reference face); the profile cuts into the floor (the reference face) from the corner out to its width, never into the wall. The cutter is the profile's polygon with no outward reach past the wall plane and one millimetre of air above the floor (SubtractivePipe, Mode Binormal along the floor's normal, Right corner).

| Case (8 mm unless noted) | Valid, one solid | Volume change | Expected |
|---|---|---|---|
| cove, straight wall, 200 long | yes | -10,053.1 | pi r^2/4 x 200 = 10,053.1 |
| roundover | yes | -2,746.9 | (1 - pi/4) r^2 x 200 |
| ogee / bead / roman ogee | yes | -6,400.0 / -6,366.0 / -8,704.0 | section areas from H357 |
| cove 8 x 4 (width, depth: an ellipse) | yes | -5,026.5 | pi w d/4 x 200 |
| cove, L-shaped wall (two inside edges) | yes | -13,330.9 | mitred at the corner |
| profile_add cove (moulding) | yes | +2,746.9 | (r^2 - pi r^2/4) x 200 |
| cove 30 mm into a 24 mm board | refused | | "would cut right through" |

The wall's face (plane y = 96, outward -y) has area 13,600 = 200 x (60 wall + 8 groove side): the groove runs up to the wall and the wall is untouched; a point in the wall stays solid, a point inside the cove is empty, one just past it is solid. It is what a bottom-bearing bit leaves: a groove at the wall's foot whose side is the wall's face carried down. Moved boards and linked copies work the same (the copy and the original follow).

## Cubic B-spline segment (integrator's addition, 2026-12-07)

A profile segment `{"spline": {"poles": [...]}}` is a Part.BSplineCurve (degree 3, clamped, uniform knots) in the sketch, closed with lines like arcs. Poles (1,0) (.7,.05) (.45,.2) (.2,.55) (.05,.8) (0,1) at 8 mm: along one 200 mm edge dVol -3,745.2 (valid, 1 solid; 18.7 mm^2 section); around the 200 x 120 outline -11,694.6 (valid, 1 solid).
