A 32 × 80 raised panel door built in Napkin by mouse and keyboard only (H782, 2026-12-22): the log and what would have made it shorter.

Built with `../drive/`. Every step sent is in `steps.log` (441 requests). `MODEL=<file.FCStd> freecadcmd check.py`
measures every board and lists every overlap; `room.py` measures each panel's room in its grooves. Both only read.

## Result

The door is built, every joint checked. `raised-panel-door.FCStd`; `pictures/finished-front.jpg`,
`pictures/finished-back.jpg`, and `pictures/joinery-with-the-stile-hidden.jpg` for the joints. The clock ran from 22:29
to 23:01 for the door, and to 23:10 with the moulding try and the drawing.

| Checked in the reopened file | Should be | Is |
|---|---|---|
| Outside size, in | 32 × 80 × 1-3/4 | 32.000 × 80.000 × 1.750 |
| Overlaps between any two of the 11 boards | none | none |
| Solids | one valid solid a board | 11 of 11 |
| Each stile, in³ | 700 − 20 (groove) − 27 (four mortises past the groove) = 653 | 653.0 and 653.0 |
| Panel room, left / right / bottom / top | 1/8 | 0.124 to 0.125, all four panels |
| Panel play, front to back | not given | none: a 1/2 tongue in a 1/2 groove |
| Opens in FreeCAD, recomputes | clean | no errors, no cycle warning |

**The moulding isn't on the finished door.** The Profile cut makes the ogee well, but the shoulders then have to be
coped, and only the rails' could be (rows 40-45). That try is `moulded-front-try.FCStd`: a 3/8 ogee on the stiles and
rails of the front only, six coped shoulders, no overlaps, and an open channel at each muntin shoulder.

**What I chose:** tenons, haunches and grooves all 1/2 thick, centred. Rail tenons 5 long (through), haunches 1/2.
Bottom rail tenons 2-1/2 wide each, 1-1/2 apart; lock rail 4; top rail 3 (haunched too). Muntin stubs 3 × 1/2 × 1.
Panels 1-3/8 thick, raised on both faces: 1/2 flat tongue, 1-1/2 bevel, about 1/16 step at the field.

## Log

| # | Step | What happened | Mark |
|---|---|---|---|
| 1 | Pull a stile, typed `1-3/4"` | **Became 1/4", no warning.** `1 3/4"` and `1.75"` work. `stuck-1` | bug |
| 2 | Mirror copy the stile (M, ⌥) | First try, a very good tip. | |
| 3 | Draw the rails between the stiles, from guide points | They tied themselves to both stiles. | |
| 4 | Move with a board selected: M, then click | The click ended the move, and it went green when I wanted red. `stuck-2`, `stuck-2b` | confusing |
| 5 | Pull a muntin from a near top view | It went below the ground. Properties read "1 3/4 at 0" either way. `stuck-3` | confusing |
| 6 | X of one mirrored stile to 33, before any joinery | Both moved 1", the rails stretched: 34 wide, still centred. | |
| 7 | First haunched tenon: guide point, typed rectangle, ⌥ joined pull | First try. | |
| 8 | Trim: rail against the mirrored stiles | Says Cutter and Loses material; exact mortise. | |
| 9 | Open that file in FreeCAD | **"cyclic reference", "The graph must be a DAG".** Trim on one of a mirrored pair. Ungrouped stiles are clean. | bug |
| 10 | The trimmed stile's Properties | Position greyed as a raw formula, dimensions gone, history says "BaseFeature". `stuck-4` | bug |
| 11 | Move that stile 2" | **The mortise lost 31 in³ instead of 10.5, no warning.** `stuck-5` | bug |
| 12 | The same after Make unique, still grouped | Still wrong. | bug |
| 13 | The same after Make unique and Ungroup | Mortise right, but a tenon drawn on the haunch stayed behind. `stuck-7`. Went round it: every tenon drawn on the rail's own end. | bug |
| 14 | Trim with three boards | All but the last pick cut, though the tip says "the first picked". `stuck-6` | bug |
| 15 | Groove on one of a mirrored pair | Cut that one board only, and didn't say so. `stuck-8` | confusing |
| 16 | A group after unlinking | Keeps the name "Mirrored b1_ba6a…". | confusing |
| 17 | All six rail ends: tenons and haunches | Exact. | |
| 18 | Pull the bare shoulder of a tied rail by mistake | **The rail stayed and both tenons grew 1/2".** `stuck-9` | bug |
| 19 | Rectangle from a corner two faces share | Took the other face. The tip said so, but Enter then made nothing. `stuck-10` | confusing |
| 20 | The same with an arrow plane lock | **"Join into one solid" made a separate board** overlapping the tenons 1.25 in³. `stuck-11` | bug |
| 21 | The same with ↓ (face lock) | Right every time after. | |
| 22 | Eight grooves in rails and muntins | Exact; the web between two grooves gave the stub's corners with no guides. | |
| 23 | Trim: three rails, then a stile | Three mortised rails in one step, 2-3 s, exact. `trim-three-rails-one-stile.jpg` | |
| 24 | The next Trim | **The Trim panel outlives Escape and clicks on empty ground, covers the toolbar and eats the next click**: about every second Trim did nothing. `stuck-12` | bug |
| 25 | Chamfer or Profile cut: click a face | Lists nothing, though the hint says "edges or faces". `stuck-14` | bug |
| 26 | Bevel with Chamfer, two distances | **Refused both ways round.** "Largest that fits" is just under what I typed, and that fails too. In mm in an inch model, cut off at the window's edge. `stuck-15` | bug |
| 27 | Bevel with a drawn profile | **Excellent**: step, bevel, tongue and mitres in one cut a face. `profile-editor.jpg`, `raised-panel-one-cut.jpg` | |
| 28 | Pick an outer edge a pixel outside the board | Ignored. | confusing |
| 29 | "Use now" in the profile editor | Also leaves it in the toolbar with Delete, as if saved. | confusing |
| 30 | Inset outline for the profile | No offset tool that I could find; two guide points instead. | missing |
| 31 | Place the panel by X, Y, Z in Properties | Exact. | |
| 32 | Copy it up, then pick one copy to make it taller | **One click takes both copies and Make unique is greyed.** Shift-click drops both. `stuck-16` | confusing |
| 33 | Double-click one copy, then Make unique | Worked. The status line does say it. `stuck-17` | |
| 34 | Stretch that panel to 32-3/4 in Properties, under two profile cuts | Both cuts followed, exact. | |
| 35 | Both panels copied 13" right in one move | First try. | |
| 36 | Change of mind (below) | | |
| 37 | Trim the rails with the muntins | Exact, on the first or second try (row 24). | |
| 38 | Stile moved 2" after that | **The rails didn't stretch; the stile slid off its tenons, no warning.** `stuck-13` | bug |
| 39 | Ogee, 3/8, on a stile and a rail in one go | First try. | |
| 40 | Look at the corner | **The stile's moulding runs on past the rail's square shoulder and leaves an open channel.** `stuck-18` | missing |
| 41 | Cope by hand: hide the stile, a 3/8 strip on the shoulder, unhide, Trim the rail with the stile | Worked first time; the mitre is right. `moulding-mitre-at-the-corner.jpg`. Did all six rail ends. | |
| 42 | Ogee on both edges of the lock rail in one go | Refused: "the result isn't one sound solid". One at a time, both worked. | bug |
| 43 | The strip on a muntin, after the rails' ogees | **Refused: "couldn't recompute: Cut ogee".** The rail's cutter is the live muntin. `stuck-19` | bug |
| 44 | Undo the ogees, then the strip | Taken, but it cut a notch in the lock rail. A rail's strip had not notched the stile: whether a later change to a cutter counts depends on whether the cutter was itself trimmed in between. Nothing shows this. | confusing |
| 45 | Trim the muntin with its rails first, to get the rails' behaviour | Refused, fairly: they only touch. `stuck-20`. Third try, so I stopped. | |
| 46 | Scroll at the window's left edge | Scrolls the history rail, not the view. | confusing |
| 47 | File > Export > Drawing and cut list | The driver doesn't give the window `--drawing=`, so no PDF. I ran the app's own command on the files the export wrote. | driver |
| 48 | `click X Y shift` | Doesn't add to the selection; `keydown shift` … `keyup shift` does. | driver |

## Making it 34 wide

One stile moved 2" (M, → lock, `2"`), with the stiles trimmed and the rails not yet (`width-34-everything-followed.jpg`,
`width-34-panels-stayed.jpg`).

- **Followed:** all three rails, their tenons and haunches, the stile's mortises, and the grooves drawn from the left end.
- **Didn't:** the muntins stayed at 14..18, so off centre. The panels kept their size and place: a 2" gap by the
  moved stile. Two grooves drawn from the right end stopped 2" short.
- **After the rails are trimmed by the muntins, nothing follows** (row 38). The change of mind has to come first.

I undid it: the finished door is 32 wide.

## The drawing and cut list

Ten sheets on tabloid: the assembly, a cut list, and one sheet for each of the eight different parts, in inches.
**A joiner could buy and rough out the wood from them, but not cut the joints**, and would ruin the stiles by following the note.

- The cut list is right: 8 parts, 11 pieces, tenons included in the lengths. `cutlist.csv` is in mm, though the model is in inches.
- **The stile's only joinery note is "Mortise: 0" from left end, 80" × 1/2", through (5")".** The groove and four mortises
  were read as one slot, which would saw the stile in two. No mortise has a size or place. `drawing-stile-sheet.jpg`
- **The bottom rail's two tenons are given as one, 6-1/2 wide**; the space between is drawn, not dimensioned.
  Haunches, grooves and the muntin's mortise are not mentioned, and tenons are measured from the haunch (4-1/2), not the shoulder (5).
  `drawing-bottom-rail-sheet.jpg`
- Grooves are called mortises; a panel's bevels are called two tenons and two through mortises, with no bevel size.
- The assembly gives the outside size only: no rail or muntin positions. Parts are "Part 1" to "Part 8", not stile and rail.

## Beyond H687's door

H687 had stiles, rails, five plain panels that overlapped the frame, and one tenon at one end. This one has all six
rail ends tenoned and haunched, every mortise, four muntin stubs, all the grooves, four raised panels and no overlaps.

| H687 was stuck on | Now |
|---|---|
| Trim didn't say which board loses material | Works: it shows Cutter and Loses material, and takes several cutters |
| Moving a stile 2" left the rails behind | Works, until the rails are trimmed |
| No axis lock for Move and Copy | Works: arrow keys |
| Property edits refused as stale | Not seen once |
| Panel chamfers not reached | Works, by Profile cut |
| One sheet, in mm, every part Qty 1 | Works: a sheet a part, inches, quantities. The joinery notes are wrong |
| A tenon on one linked rail didn't reach the others | Not tried: these rails are all different |

## What would most shorten the build, worst first

1. The drawing gives each mortise, tenon, haunch and groove its own size and place; a groove that meets a mortise isn't one long "through mortise". — bug
2. A rail keeps its tie to the stiles after it is trimmed, so moving a stile still stretches it; if it can't, say so. — bug
3. Trim on one of a mirrored pair makes no dependency cycle, and its mortise is still right after the stile moves. — bug
4. The Trim panel closes on Escape, an empty click or another tool, and never covers the toolbar. — bug
5. `1-3/4"` means one and three quarters everywhere a size is typed. — bug
6. A panel tied to its four grooves, with the room typed once (1/8), and a muntin tied to the middle, so both follow a width change. — missing
7. A moulding on a frame copes the boards that butt against it, or stops at them. — missing
8. A joined pull always joins the board it touches, and pulling a tenoned rail's shoulder moves the shoulder, not the tenons. — bug
9. Chamfer takes any two distances that fit, on faces too, and gives its limit in the model's units. — bug
10. A click on a linked copy offers Make unique for that copy. — confusing
