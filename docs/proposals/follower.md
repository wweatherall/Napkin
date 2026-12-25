# The follower: one idea for "this follows that"

H818 (T588), 2026-12-24, Claude (Opus). A design: no app code is changed. Step 0 is built (H825); "today" below is
the app before it, and what H825 found is marked.
The first part is for William. The rest is for the builders.

---

# For William

## What following is

A rail ends at the stile. Move the stile and the rail still ends there. **Part of a board follows a thing, by a rule, until it can't.**

Napkin already does this seven ways: ends fitted or tied to a face, pulls and cuts that end on a face, moulding that stops at a board, a size taken from the tape, a mortise cut by a rail's tenon, and a piece drawn on another board. Each was built separately, so each looks different, lets go differently and has its own gaps. This makes them one thing.

## What you see

![Rail 2 selected in the door, with a list of what it follows and what follows it](follower-properties.png)

*Mock-up. The door is a real screenshot; the panel is drawn. The labels on the door only explain the picture.*

- **On the board:** the teal chains, as now, only on the board you pick or hover. Moulding stops get one too; today they have none.
- **In Properties:** a new list, **Follows**. One line for each thing: which part, what it follows, and Untie. Under it, **Followed by**: what will move if you change this board. Today the panel shows some links as a blue chip, some in teal, and this rail's not at all.
- **Untie** stops the following. Nothing moves; the board keeps the size and place it has. It works the same on every line. (Since H825 it does, from the right-click menu. Before, the menu offered it for fits, pulls and tapes, and then refused: "isn't tied to anything".)

## What happens when the stile changes

| You | The rail |
|---|---|
| move the stile, or push its edge in or out | follows |
| cut a mortise or a groove in it, or a rebate along it | stays where it is: the edge is still there |
| push its edge in, or type a smaller width | follows: it is still the same edge |
| cut a strip off that edge, or trim that side away | keeps its length and lets go (I155) |
| cut away the part it stood on, so no whole edge is left | keeps its length and lets go; the chain crumbles in red |
| turn the stile so the edge no longer faces the rail | lets go, the same way |
| delete the stile | lets go, the same way |
| move the stile so far that the rail would have no length | lets go, the same way, and your move goes ahead |

It never jumps to some other face.

## What changes from today

- **A rail no longer jumps into a housing.** Cut one in the stile where the rail ends, a bit taller than the rail, and today a tied rail grows to the bottom of it. It will stay at the stile's edge.
- **A chain of followers finishes at once.** Today, if a tape sets the stile's width, a rail tied to it stays behind until your next action, then jumps.
- **A frame where each board butts the next, all the way round, works.** If you fit the boards one by one, the fourth fit is refused today as a loop. It isn't one.
- **A real loop is refused when you make it, with its names:** "Stile can't follow Rail: Rail already follows Stile". Today one kind doesn't see the other's loops.
- **Copying a tied rail keeps its ties.** Today the copy makes the first rail let go of both stiles.
- **A tied board with no room lets go** rather than refusing your move, as a fitted one already does.

Your files open as they are, and FreeCAD still shows ordinary features and formulas.

## What William chose (24 December 2026)

**1. A strip cut off the stile's edge: the rails let go** and keep their length, however even the cut is, because "that
face no longer exists" (I155). The same goes for a trim that takes that side off. Pushing the edge in, typing a width
or moving the stile still carries them. This turned down the recommendation, and needs one rule fewer.

![The right-hand picture is the one he chose](follower-ripped-stile.png)

**2. One colour for every link,** teal to begin with, and he can set it in Preferences (W17).

**3. "Followed by" is shown** under "Follows", folded when there are more than three lines (W17).

---

# For the builders

## The short answer

One idea is better than seven for **the record, finding a face, the loop check, letting go, the list, and the order**. It is not better for **how each is stored in FreeCAD**, and that part should stay as it is.

The idea that was missing: **ask where a face *went*, not which face is nearest *now*.** Every action already produces motions: this board went by this, this face of it by that, this face is gone. A follower takes motions in and gives motions out. That one sentence supplies the finder, the order and the drafts together:

- the worker already works out how each step's faces moved, for `later_steps.py` (`_moved_faces`);
- the window's `followers.gd evaluate` already passes motions along a chain (`moved_vecs`, `end_shifts`).

After motions say where to look, the end is set exactly on the face found there, never by adding the motion to the old length, so nothing drifts.

## The one record

```
id        the id today's lists use ("fit:P:0:1", "tie:R:0:-1", "pocket:...", "tape:...", "trim:...", "attach:...")
who       board, step (0 = its placement), and which side of that step
does      carry (the whole thing moves) | end (one end or size moves) | cut (cut again) | paused (nothing, for now)
follows   one target, or two for a tape: board + face {normal, point}, or board + point, or the whole board
rule      mode (butt, slice, full reach), share (÷2), offset
made      the switches it was made under (I125), and how
held_by   "freecad" (a native expression or attachment) or "napkin" (a value written after each action)
```

It is **read** from what each kind stores; it isn't a new thing in the file. A stored copy would be an eighth way, and could disagree with the other seven.

| Today | who | does | follows | rule | held by |
|---|---|---|---|---|---|
| **Fit** (`SSTarget*`, `SSFit*` on the fitted Pad) | Pad's end | end | face | mode; paused near square | FreeCAD: Length expression, or a datum and Up to Face; Napkin on cut stock |
| **Board tie, stretching** (`SSTies` on the Body) | a side of the stock | end | face | switches | Napkin |
| **Board tie, corner or move** (`SSTies`) | placement | carry | face | switches | Napkin |
| **Face tie** (`SSTied*`, `SSTieFactor` on a Pad or Pocket) | that step's end | end | face | share | FreeCAD on plain stock, else Napkin |
| **Pocket floor** (T59) | Pocket's end | end | an earlier step's floor, same or other board | offset | FreeCAD |
| **Stop** (`SSStop*` on the rounding, chamfer or profile) | one end of the run | end | face; a mitre follows another run | stop or mitre | Napkin |
| **Tape** (`App::VarSet`, tape-link) | any size cell | end | two points | share | FreeCAD for the cell; Napkin for the reading |
| **Trim cutter** (`SSTrimBy`/`SSTrimOf`, older `SSTrimCutter`) | a Boolean step | cut | a whole board | none | Napkin (an expression would loop) |
| **Riding piece** (`AttachmentSupport`) | placement | carry | face | none | FreeCAD, and Napkin when the face's name is lost |

**What fits badly, and stays partly special:**
- A **tape** follows a distance between two points. Points are shares of a board's box, so they have nothing to "find". It uses the record, order, loop check, letting go and list, but not the finder. (A tape end picked on a face, H628, could use it. Leave that until somebody needs it.)
- A **trim** follows a whole shape. It never loses a face; it only lets go when the cutter is deleted or untied. Same parts as the tape.
- A **mitre** follows another run's end on the same board. It belongs to its step's rebuild. Keep it in fillet.py and only list it.

**Not followers:** guides (fixed), "through" (a rule about a board's own depth), row spacing and row values (arithmetic), frames and row slots (`follow_frame`, `follow_row_slot`: how a copy is held), mirrors (a copy), a formula typed by a person, a drawing on a face of its own board (`later_steps.py`, which follows inside a board and runs under all of this).

**How I searched:** every `setExpression`; every property matching `SS(Tie|Tied|Target|Fit|Stop|Tape|Trim|Attach)`; `AttachmentSupport` and `MapMode`; every function named `refresh_`, `refit_`, `reseat_`, `refind_`, `settle`, `_reaches`, `_reads`, `_loops`; everything `Session._collect_ties` gathers; then checked against the table in `live-links.md`.

## Finding a face again

`went.py` in `probes/H818-follower/`, about 60 lines without comments:

1. The step that made the face moved it by this much: look there. (`later_steps.hold` has read that before every action already.)
2. A face is there: that's it.
3. Otherwise it is gone.

A face that turned is reported as turned; the follower's rule decides (a slice pauses or follows, a square end lets go).

Seventeen edits to a stile, each asked of today's four finders and this one (`finders.py`). "Right" was written for the other answer to choice 1. With I155, "ripped 30 narrower" and "a trim takes 20 off" are right when they say **gone**: read those two rows the other way round. "Notched board, face pushed in" still follows, because the face itself was pushed.

| Edit | Right | Fit | Board tie | Face tie | Stop | Proposed |
|---|---|---|---|---|---|---|
| ripped 30 narrower with a cut | follows | **gone** | ✓ | ✓ | ✓ | ✓ |
| housing where the follower ends | stays | ✓ | **jumps in** | ✓ | **gone** | ✓ |
| groove there; the followed strip cut away | gone | ✓ | **jumps** | **jumps** | **jumps** | ✓ |
| notched board, face pushed in | follows | **gone** | ✓ | ✓ | ✓ | ✓ |
| a trim takes 20 off that side | follows | **gone** | ✓ | ✓ | ✓ | ✓ |
| ripped, and half of it cut off, at once | gone | ✓ | **jumps** | **jumps** | **jumps** | ✓ |
| eleven others: moved, pushed either side, mortised, rebated, grooved, turned, deleted... | | ✓ | ✓ | ✓ | ✓ | ✓ |
| **wrong, of 17** | | 3 | 3 | 2 | 3 | 0 |

I wrote the edits and the finder, so 0 of 17 says the rule is sound, not that it is finished. If choice 1 is no, the first and fifth rows flip: fits are then right and the other three wrong. `where_went` took 1 to 6 ms a face, on top of the read `hold` already does. Not measured: a whole door.

**After an edit made in FreeCAD** there is no "before". Use the plane last stored on the follower; if no face is there, let go (I133 already breaks a tie whose value was changed). Don't search.

## One loop check

Today there are four and none sees every kind. Fits don't see `SSTies`: a rail tied to a stile, then the stile fitted to the rail, is accepted.

**Check by face, not by board.** Three measurements:
- H699's door, 34 ties and 12 trims: by board, all 13 boards are in or behind a loop. By step, none.
- William's own door (his 2026-12-22 model, 5 ties and 43 trims): by board, 4 boards. By step, none.
- A pinwheel frame, four boards each butting the next: by step it still looks like a loop, because one Pad makes all six sides. By side it isn't. Today the fourth fit is refused. (Drawn with ties it works: each board ties to the one drawn before it, so the ring never closes.)

So a node is *(board, step, side)*. A side of the stock needs the placement and its own size; a later step needs everything before it. If two sides can't be told apart (a slice, a curved outline), take the whole step. One walk over the records answers both "would this loop?" and "what order?".

**FreeCAD counts by object.** I expect it to call a pinwheel of Length expressions a loop (not tried). So one link in such a ring has to be held by Napkin, as trims are. Test this before step 3.

## Letting go

One function: `let_go(record, why)`. It keeps the last good value, clears that kind's stored target, and adds to `broken_ties` with the reason. Each kind supplies only "clear yours": 3 to 10 lines. Called when the face is gone, the end has no length, the target is deleted, or the person unties, pushes that end or types its size. It never refuses (H714); only a step that can't be built refuses, at the end.

## The list for the window

FreeCAD already sends `ties` and `broken_ties` for each board. The review thought the window works relations out from boxes. It does that only for ties the action in hand is about to *make* (`predict_board_ties`); that guess must stay (G01). The real gap is that `ties.gd _parse_fit_tie` accepts only `fit`, `pad` and `follow`, and drops pulls, cuts, floors, tapes and trims. Stops are never sent.

Send the record: today's fields, plus `does`, `part` ("Left end"), `share`, `held_by`, and always a `label` (fits, pulls and tapes have none, so the Untie menu shows a raw board ID). Then:
- the window drafts every `carry` and `end` itself; for a `cut` it keeps the old cut until FreeCAD answers;
- Properties, the chains and the Untie menu all read this one list.

**What H817 found** (why moved drafts disagreed with FreeCAD; its full table is in its Response). Of the log's 31 moves,
29 are right on main now and 2 are still wrong. Neither is a link the window can't see. In both the window sees it and
applies a rule of its own that isn't FreeCAD's.

| Mismatch | Cause (H817) | Does the one list fix it? |
|---|---|---|
| Row 14: b14, fitted to b4, out 344.75 when b4 moves | the fit is square to its face, so FreeCAD pauses it; the window stretches it | yes, if the list says the fit is paused |
| Row 23: b16 out 540.6 when b1 moves | b16 is a copy of a piece pulled on every copy of a row; FreeCAD carries it whole, the window stretches it | yes, if the list says `carry` for it |
| Rows 9-12, 15-21, 26-37 (23 moves) | a fit, a ride with a fit, board ties and copies the window has since learned; a curved top read from triangles | already fixed (H369, H638, H790, H793) |
| Rows 2-8 | FreeCAD's loose box round a fillet | already fixed (H331); not about following |
| Rows 13, 39 (not moves) | the draft's box is read from triangles, not the exact curve | no: arithmetic |
| Rows 24, 25 (a resize), 38 (a push) | not replayed; 24 and 25 are likely board ties | perhaps |

**Does it change the plan?** Not the steps or their order. It adds one thing to step 2: `does` has to be what FreeCAD will
do *now*, not what the kind usually does. So the record gets a fourth value, `paused`, and a copy that rides whole says
`carry` even when the piece it copies is fitted. The window then drafts from `does` and keeps no rule of its own; step 2
ships with rows 14 and 23 as checks. It also makes the case for the list stronger than the review's reason did.

## The followed one first

Today `model.py _apply` runs each kind in turn, with up to four rounds for two of them, and says nothing if they run out. Board ties run before tapes and aren't in the rounds, which is why a tied rail lags (cases 4 and 5 below). The review suspected this of fits. Fits are fine: FreeCAD's own expression carries them.

Instead:

1. Read the records and the motions the action made.
2. Order the followers by what they follow.
3. For each one whose target moved: find the face, write the end, or let go. Recompute once per level, not once per kind.
4. Settle each board's later steps before anything that follows them reads it.
5. Trims last at their own step, then the check that refuses.

Followers FreeCAD holds take their place in the order, but are only checked. Levels are few: in the door, stile, rail, panel.

## Files already saved

Nothing is converted. Each kind keeps its properties and expressions (G02), so a file from today opens in the new app, and a file from the new app opens in today's. The older `SSTrimCutter` and FeaturePython fits stay readable through the same reader. `flip.py`, `move.py` and `come_back.py` rewrite references by kind today; they'd ask the reader for "every record on this board" instead.

## What goes away

Counted today: 2,174 lines of the worker are about following, plus 893 in the window (`followers.gd`, `ties.gd`). "After" is my estimate, from the size of the probes and of what each kind must still supply.

| Step | Goes | Worker lines: before → after |
|---|---|---|
| 0 | nothing; it fixes faults and pins today's behaviour | 2,174 → 2,200 |
| 1 One finder | `_resolve_face` + `_resolve_face_spec` + `_target_backing_planes`, `tie_plane`, `_resolve_tie`'s and `_live_stop`'s searches, `reseat_riders`' own search, `settle_outside_ties`' fallback | → 2,070 |
| 2 One list, one loop check, one letting go | five list makers, five loop functions, about nine ways to let go; in the window, `_parse_fit_tie` and two chip looks | → 1,840 |
| 3 One pass | the four rounds, `refresh_board_ties`' own ordering, `_tie_key`, `refit_inputs`/`_inputs`, lift and settle for tapes, four of the settles in `_apply` | → 1,550 |
| 4 Maybe: a square fit and a one-sided stretch tie become one kind | one of two ways to say the same thing | → 1,400 |

The count matters less than this: **a new kind today needs its own finder, loop check, list, untie, order and flip. After step 3 it says what it does and where it's stored.**

## The steps

Each ships alone.

**0. Fix and pin.** Small. Done (H825): `worker/test_followers.py` has every case below, the wrong ones as `known_wrong`,
which fails when the answer changes.
- Untie works on every kind the menu offers; every entry has a label; stops are in the list.
- The four rounds say so when they run out (H817 did it).
- Turn `awkward.py` and `finders.py` into worker tests of today's answers, with the wrong ones marked as known wrong.

**1. One finder.** Done (H823; choice 1 is I155). Every kind (board ties, face ties, stops, riders, fits) asks
`later_steps.find_face` where its face went since before the action; "went back evenly" is dropped, and a push on the
face itself still carries followers even when it adds a step. All 17 edits × 4 kinds and case 19 pass in
`worker/test_followers.py`.

**2. One list, one loop check, one letting go.** Done (H827; choices 2 and 3 are W17). Every kind is read into one
`Follower` record in `worker/links.py`, checked by one `(board, step, side)` loop check (the 4-fit pinwheel works with
native FreeCAD `href(...)` expressions and zero DAG loops), and released by one `let_go` / `untie`; the window reads
the one list for chains, Untie, drafts (fixing H817 rows 14 and 23), and Properties' **Follows** / **Followed by**,
with one `linked` colour in Preferences.

**3. One pass.** The risky one. Run it beside today's order first, in tests only, and compare every board after every scenario step.
- *First:* that comparison is clean except for the known-wrong cases; a pinwheel with FreeCAD expressions; the count of recomputes on William's door is no higher than today's.
- *Stop if* it still needs "go round again". Steps 0 to 2 stand without it.

**4. Fits and stretch ties as one.** Don't plan it yet. They differ in one real way: a fit keeps the original stock and can go back to it, a tie changes the stock itself. If step 3 leaves them nearly alike, brief it then.

I recommend 0, 1 and 2 now, and deciding on 3 when 2 has shipped.

## Trying to break it

"Today" was run (`awkward.py`), except where it says "not run". "Design" is what the rules above give; only the finder has been built.

| # | Case | Today | Design |
|---|---|---|---|
| 1 | A loop of two kinds: rail tied to stile, stile fitted to that rail | accepted | refused, naming both, unless the sides differ |
| 2 | Pinwheel, four fits | fourth refused | allowed, by side |
| 3 | Pinwheel, drawn with ties; one board moved | right: all four contacts are tied, and the moved board lets go of the one it left (its switch) | the same |
| 4 | A tape sets the stile's width; a rail is tied to the stile | rail late by one action | same action |
| 5 | A rail tied to the end of a pull, which is tied to a notched stile | rail late by one action | same action: three levels |
| 6 | Housing cut where the rail ends | tied rail jumps in; fitted one stays | stays |
| 7 | Tape between two tied rails sets a third board | right | the same: a tape waits for both its ends |
| 8 | Right stile moved past the left | tied: the move is refused. Fitted: lets go | lets go, both |
| 9 | Rail between a stile and its mirrored copy; inner face pushed 20 | right, both ends | the same. A mirror gives out its original's motion, reflected |
| 10 | Tied rail copied twice up the stile | copying makes the *original* let go of both stiles (they crumble), against I26b: `tie_frame` can't read a board that has become a link | copies share one definition, so one record serves all while every copy's end is on the same plane; when they stop agreeing, let go |
| 11 | Undo after a rip | right | the same. Records live on FreeCAD's objects, so its undo brings them back; "before" is read afresh each action |
| 12 | A refused action | right: nothing changes | the same. Letting go happens inside the transaction, so a refusal takes that back too |
| 13 | Stile turned a quarter on its own | tied rail lets go. A fitted one: the turn is refused (H370, on purpose). A pull tied to it keeps its tie to a face that no longer meets it (H825) | the same; the finder says "turned", the square end lets go |
| 14 | Stile and rail turned together | right | the same: both carried by one motion |
| 15 | Stile and its neighbour moved in one pick | right | the same: the rail gets one motion from each end |
| 16 | A trim takes the edge the rail stands on | rail follows | lets go (I155) |
| 17 | A groove right across the stile, through the face the rail ends on | right: stays | the same: rule 2 asks for *a* face on that plane, and I40 ties to the whole plane |
| 18 | The stile is made unique, or rebuilt as another object | made unique: right, the rail still follows (H825). Rebuilt: not run, only Trims from before H784 do it | no step to compare, so the old plane in the world is what's expected; the prototype does this |
| 19 | The followed edge is rounded over completely | a round that takes the whole face is refused; a chamfer that does (kind `point`) leaves the rail tied to a face that is gone (H825, below). A small round: right, stays | the flat is gone, so let go. A small round leaves the flat, so stay |

**Case 19's fault (H825).** `refresh_board_ties` skips a board when nothing its ties read has changed, and `_tie_key`
judges the target by its place, its box and its *number* of faces. That chamfer takes one face and adds one inside the
same box, so the tie isn't looked at until something else changes, or until the file is reopened and edited. Step 1
should key on the faces themselves, or drop the skip if the one finder is quick enough.

**Where I'm least sure:** case 10 (rows need their own look before step 2), step 3's recompute count, and FreeCAD's answer to a pinwheel of expressions.

## Rulings

| Ruling | |
|---|---|
| I26, I26b, I40 | Kept: the tie is to the whole plane; it lasts until that end is pushed or typed; it never re-attaches elsewhere. "Rejected when it would pass the start" is already "lets go" for fits and face ties (H714); this extends it to board ties |
| I77 | Kept, and now obeyed by every kind; I155 extends it to every kind |
| I86, I149 | Kept: chains click shut, crumble in red, show only for the board picked or hovered |
| I117 | Kept: which face and depth the mouse picks is about making a tie, and isn't touched |
| I125 | Kept: each tie keeps the switches it was made under |
| I133 | Kept: a value changed in FreeCAD breaks its tie |
| G02 | Kept: FreeCAD's expressions stay wherever they work today |
| G20 | Kept: one colour for every link (W17) |

## The reviewers' claims, checked

| Claim | Found |
|---|---|
| A face tie can jump to another face | True, and board ties and stops do it too |
| Three loop checks | Four, counting trims' own; none sees every kind |
| A fit may lag behind a tape | Not in the case I ran. A *board tie* does |
| The window works out relations from boxes | Only for ties about to be made. It drops most kinds FreeCAD sends |
| Unknown kinds explain the drafts that disagree | No (H817): the two still wrong are links the window sees and applies its own rule to |
| A fit can't take ÷2 | True (`can_share=False`). The record has room for it; add it when William asks |
