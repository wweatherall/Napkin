# H789 compares three ways to sort a Trim on William’s five-panel door. Findings below.

These sketches use the 72 operations before the two cuts in the 2026-12-22 221019 feedback bundle. The group captions illustrate the designs. The working panel uses the model’s actual groups.

1. [On the canvas](option1.png). Click the wood. A strip gives counts and a single swap. It leaves the most room, but a back board can be hard to reach, and it’s hard to check every member of a row.
2. [One inspector](option2.png). Names stay put while the role changes beside them. Good for frequent corrections. Many unrelated boards mean a long scroll, and comparing the sides takes a search.
3. [Paired lists](option3.png). Open a group to see its boards. Compare the sides directly, use the gap between them to swap, or click the wood as in option 1. Wider, and moving an entry changes its place.

I chose 3 with direct picking. It keeps the familiar drag and gives hidden or tiny parts the same controls as a whole stile. A brief receipt after a clicked Trim makes the result and the time to change it visible together.

| Appearance | Before | After |
| --- | --- | --- |
| Dark | [Original](before-dark.png) | [New](after-dark.png) |
| Light | [Original](before-light.png) | [New](after-light.png) |

Run `python3 "$COMITATUS"/09_Tools/engine/job.py run -- bash probes/H789-trim-panel/capture.sh` at the worktree root. Run on the original viewport (9c650963) for the sketches and before views. Run on this branch for the after views.

## What the replay showed

The door actually has five panels in one row, an eight-board row (four rails plus four pieces pulled off them), two individual rails and a pair of linked stiles. The pictures keep the actual names. The small diagrams put each set in the same elevation, using the two widest model axes. The two sides can show different parts of the same row.

* [Five panels against the frame](frame-dark.png) and [light version](frame-light.png). Click the four pieces in the nine/eight split to get here.
* [All groups opened](expanded-dark.png) and [light version](expanded-light.png). Board 6 gets a forty-letter display name for this test. Scroll either side independently.
* [Just clicked Trim](applied-dark.png) and [light version](applied-light.png). The draft volume of Board 5, cut with all five panels, is checked against the FreeCAD reply. The row includes its original even though that board's array field is empty.

There is a separate worker issue in the same model (H784). To reproduce on the original worker, change the clicked target in door.gd from ids[15] (Board 5) to ids[10] (Board 17). Board 17 starts at 3,523,218.5 mm³. The immediate cut gives 3,187,405.2 mm³. On confirmation the status says Board 17’s end let go of Board 22 and the rail moves, reaching 3,666,727.3 mm³. This variant should fail the volume comparison until the worker keeps that tie.

## Immediate geometry

Run `python3 "$COMITATUS"/09_Tools/engine/job.py run -- /Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport --script ../probes/H789-trim-panel/boolean.gd` to compare the synchronous CSG results. The static mesh was unavailable in the click event. Baking the collision shape returned the intersection triangles immediately. The viewport uses this for mesh intersections and cuts, keeping the simpler box path for plain stock.
