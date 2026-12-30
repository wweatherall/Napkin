# Probes

Measurements and trial scripts from earlier jobs, kept so the next job starts from them instead of rebuilding
them (William, 2026-11-30). One folder per job: `probes/<job ID>-<what it measures>/`.

Making a probe in your job? Put it here, not in scratch/ or your personal space, and commit it on your job branch:
- a `README.md` first line saying what it measures and where its findings are (a proposal or the brief's Result),
  then how to rerun it;
- the scripts, and a script that builds any test model rather than the model itself (add a saved model only when no
  builder can make it, and keep it small);
- its results, if a later before/after timing would compare against them (not raw logs);
- name the folder in your Result line, so the next brief can point at it.
- timings on a shared Mac move with the other sessions' load: record the process's CPU time (`time`'s user+sys, or
  `resource.getrusage`) beside the wall time, and compare CPU times;
- keep the fixture a probe measures (a small saved model, e.g. H261's `source200.FCStd`), or say in its README how to
  rebuild it (the script and its arguments), so a later before/after runs on the same input (H464, H465).
No Python here has matplotlib or PIL: for a picture, write an SVG and make a PNG with `qlmanage -t -s 1200 -o . file.svg` (H624).
No file here is named `test_*`: nothing here is a test, and the test runners don't look here.

Using one? Copy it into your worktree's scratch/ and run it there (pass `python3 "$COMITATUS"/09_Tools/engine/job.py run --limit <seconds> -- ...` for multi-run probes that exceed the 10-minute default); if you improve it, commit the improvement here. When running Godot with `--path viewport`, `--out`, `--shots` and `--worker-log` may be relative to where you run it; `--log-file` must be absolute (Godot's own logger segfaults on a relative one). Opening an existing `.FCStd` in headless/scripted Godot needs `--heavytest` (or no `--test`) because `--test` sets `start_fresh=true`. A window size: Godot's own `--resolution 800x500`. A freecadcmd crash loses buffered output: `print(..., flush=True)` in a probe that may crash it. For a one-shot FreeCAD probe or screenshot, use `python3 tools/freecad_probe.py [--gui <image.png>] <script.py>` (H730). Read version numbers such as `PROTOCOL_VERSION` from the source, never a copy and wrap the command in `python3 "$COMITATUS"/09_Tools/engine/job.py run -- ...`.

| Folder | What it measures | Findings |
|---|---|---|
| H254-snapshot-probe | what a model snapshot costs at 1, 10 and 40 fixture units; builds N-board models | docs/proposals/snapshot-probe.md |
| H261-frame-probe | the viewport's longest frame per stage (first Push/Pull, reload); timing patch for viewport/ | docs/proposals/big-answer-frame-time.md |
| H262-sync-probe | where sync time goes, through the real serve loop (instrumented worker and client) | docs/proposals/sync-time-breakdown.md |
| H265-export-probe | export time on a 200-board model (build200.py makes it) | T216's job result |
| H270-placement-inventory | every placement FreeCAD keeps on a board, per way of making one; old-file reopen and rebuild | docs/proposals/T183-placements.md |
| H266-mesh-names-warmup | whether mesh bytes survive a reopen; the worker's reload time; which shader stalls the first Push/Pull | its README |
| H356-chamfer | which face PartDesign::Chamfer measures Size from per edge, what FlipDirection and Angle do; Part's makeChamfer agrees; the worker's per-edge decision | docs/protocol.md `chamfer` row, worker/fillet.py header |
| H358-four-features | which native feature gives a point apex, a curve between drawings, a slanted drawing plane, a rotation | docs/proposals/T294-T297-four-features.md |
| H360-bottom-bearing | profile_cut on an inside corner as a bottom-bearing router bit, and profile_add, through the real ops | its results.md, worker/profiles.py header |
| H362-drawn-ogee | whether an ogee drawn from three-point arcs cuts as the preset does (rounding the arcs breaks it) | its README |
| H370-rotate-fit | what a live fit does when Rotate turns its board or target alone (follows; a quarter turn pauses it) | its README, worker/rotate.py `fit_partner` |
| H370-rotate-shots | the Rotate protractor mid-turn, light and dark | its README |
| H409-thread-preview | tapped-hole threads: shader vs helical mesh in Godot; FreeCAD ModelThread, export-time threads and polygon STL threads (`H409-thread-preview.py` beside it) | docs/proposals/T325-thread-preview.md |
| H414-hole-cuts | what PartDesign::Hole's custom countersink and counterbore remove (the cone from the cut diameter down to the hole at the angle; HoleCutDepth is FreeCAD's), Flat blind and ThroughAll | worker/hole.py header, viewport/tools/hole_tool.gd `hole_profile` |
| H415-history-edges | a later fillet's edge names after a cut inserted at an earlier step; which solid shows after undoing a step forward | H415's Result |
| H416-undo-tree | a board's step 2 taken another way: old steps kept in the Body vs replayed from ops; merging one way's ops onto another (verdicts, take-back, scratch copy); a failed-op transaction left open (`../H416-undo-tree.py` beside it) | docs/proposals/T323-undo-tree.md |
| H419-failed-op | FreeCAD's undo/redo lists and its application-wide active transaction around a failed op, undo by undo | docs/handoff/H419-failed-op-transaction.md Result, session.py `_close_transaction` |
| H431-journal-size | the journal's size and open time for 500 actions with 3 paths left behind, with the history tree and without | its README, H431's Result |
| H624-curved-grid | an arc-length grid on the bundle's curved face: points lie on the real face, spacing vs plan snap | docs/proposals/T392-curved-face-grid.md |
| H637-freecad-edits-back | FreeCAD edits to an Assembly cabinet's part files, translated back into Napkin ops; what shape (b) needs from FreeCAD | docs/probes/2026-12-17-assembly-mode-probe.md (H637 section) |
| H444-hole-after-pull | William's bundle replayed: a pull put in before a through hole; where each Hole's sketch sits and what's left on its axis | H444's Result, worker/hole.py `reseat_through_holes` |
| H477-measure-after-phase-3 | H452's frame, sync and job-friction measures after Phases 2a, 3a, 3b (timing patch for the new answer path, results) | docs/proposals/phase-3-measure.md |
| H482-codex-onboarding | where a Codex worker's tokens go: steps, context per step, first-edit share, cost by kind of output, what a context cap keeps | docs/proposals/codex-onboarding.md |
| H495-compare-commits | whether two commits leave the same FreeCAD document: every object property after every call of the methods you name; delete cases for every kind of row, feature cases for every kind of board (H496), and how each kind is named, listed and shown (H497) | its README, H495's Result |
| H503-polar-rows | where every board stands after Delete and Make Unique, for every kind of row, after undo and reopening; what moves a PolarPattern's copies in FreeCAD | its README |
| H510-fit-vanish | a bundle's ops replayed op by op with every board's volume and box (a fit that dropped a board's slab) | H510's Result, worker/plane_fit.py `fit_stock` |
| H509-render | how long Export > Render takes in Blender by samples, how the bookcase looks beside the window's own view, the window's frames meanwhile | its README |
| H611-request-traces | every request document.gd sends and the state it accepts through stale, duplicate and reordered replies, reconnects, switches, outside saves and closing; main against a branch (`compare.sh`) | its README, H611's Result |
| H644-quota-comebacks | when Codex, Claude and Gemini quota really came back against the listed reset (Codex weekly: 6 and 3 days early, with a new window) | its README, page.html |
| H661-guide-looks | today's guide look and five proposals (`pencil`, `blueprint`, `chalk`, `scribe`, `ink`) on William's 2026-12-19 202607 bundle model and view | H661's Result |
| H784-trim-steps | what a Trim does to the boards it cuts on the built door and table and on William's own door: sizes, ties, links, loops, time; before (`OLD=1`) and now | its README |
| H785-lengths-under-later-steps | a size changed under later fillets, holes and pulls: the hook and tabletop of H780 and H781, the refusals, the Dimensions at each step; and what the check adds to every action | its README |
| H796-touching-pieces | what a Trim reads as one copy of a row with cuts across it, when a neighbour touches it or it leaves the row; native booleans on touching and overlapping solids | its README |
| H798-part-views | whether a part sheet's front, top, end and iso views, its joinery words and its dimensions agree, on a lopsided board; the door's sheets after | its README, worker/export.py `add_part_views` |
| H794-corner | the grooves at the five-panel door's top-left corner in William's bundle 2026-12-22 221323, after chosen ops; whether the first panel row trims the stiles | its README |
| H793-highlight-and-ties | William's door replayed live, a step at a time: tie chains left behind and where the blue tint stands (pictures before and after); what the drawing's bar shows; where a drawing's time goes | its README |
| H835-trimmed-row | what `row_trims_kept` costs around an action on a trimmed row of 40, and whether two trees leave the same document | its README |
| H871-ball-poles | where FreeCAD's cut, join and common go wrong with a ball (a pole beside a curved face), which lean of the ball mends it, and what a coarser mesh saves on a big ball | its README, worker/boolean_check.py |
| H804-triangle-and-turn | Shift+A/D turn direction, slow-frame delta cap, and William's 2026-12-24 005056 triangle left behind after pull and move (before and after pictures, viewport and FreeCAD) | its README, H804's Response |
| H804-old-model | A model built and saved with main's code before H804 (William's 005056 ops), opened with H804's: what FreeCAD and the window each show, and whether undo and redo of the pull tidy it | its README, H804's Response |
| H808-looks | before and after pictures and frame time of carved shading, quiet axes and the small Properties panel, from fixed cameras, light and dark; counts changed pixels between two checkouts | its README |
| builds/drive | drives one test window by simulated mouse and keyboard, a step at a time (H780) | its README |
| builds/print-part | a wall hook built that way: the log, and what would have shortened it | its README |
| builds/raised-panel-door | a four-panel door with all its joinery built that way: the log, what would have shortened it, joint and panel-room checkers | its README |
| H818-follower | how fits, ties, stops, tapes and trims find a face again, loop and lag, against one proposed finder; whether one followed-first pass is possible on two doors | docs/proposals/follower.md |
| H812-merge-replay | what the test selection would have chosen for past batch merges, and whether it would have missed a failure | H812's Result |
| H809-motion | the hover, selection and pull light every 20 ms (strips, GIFs); frame time of a pointer swept over the door and William's curved boards, before and after | its README |
| H898-joined-pieces | what Properties lists after each way of joining boards, what typing a joined piece's size does (refusals, roundings, copies), and the panel's picture | its README |
| H819-commands | every menu item, key, tooltip, greyed reason, hint and keycap, with the left-hand keys off and on QWERTY, Dvorak and AZERTY, and what differs between two checkouts | its README |
| H810-near-the-pointer | snaps gathered from the near boards against every board, faces made on demand against the whole-board build (both exact), builds counted, and a Push/Pull and a Move drag timed on the door | its README |
| H814-crossing-fillets-rotate | side-by-side main vs branch in the real window for 10 & 20 circles (`regions.gd`), 165-edge door board + curved board (`fillet_tool.gd`), and door/curved Rotate previews and commits (`rotate_tool.gd` + `drafts.gd`) | its README, H814's Result |
| H858-scale-step | how FreeCAD's Part::Scale sits in a board (layout, undo, reopen), and what an even and an uneven one do to faces and edges | FREECAD_FEATURE_MAP.md S10, H858's Response |
| H829-thickness-once | what a thickness change costs (CPU, steps built) and whether two workers leave the same model, on 20 pockets with dress-ups, a board cut on both faces and William's door; H823's reading of every board on 160 boards | its README, H829's Response |
| H824-wave-pictures | both board waves stopped at four moments, compared pixel for pixel between two checkouts | its README |
| H847-turned-seams | cuts and joins between two solids turned about one axis, against exact sizes, by where the turn starts; pictures of Revolve | its README |
| H854-bugs-back | puts each bug in docs/bugs-we-met.md back in a scratch copy, one at a time, and shows its small check catch it; add a line per new check | its docstring |
| H863-hole-floor | a separate piece pulled off a hole's floor with no drawing (`new_board` on a plain `{face}`): moved, reopened, in and out of a row, mirrored, off a drilled hole, up to another board | its docstring; every case is one exact solid |
| H864-outline-pictures | pictures of a turned leg's outline edited in place: the dotted centre line, a drag, a pipe, an open outline, linked legs, a hole's size | its README |
| H865-small-facets | which boards a physics ray goes through (small facets), against the nearest triangle by hand, and picks, sights and times on the door with the shape at both sizes | its README |
| H872-copies | copied rows and jointed pieces: solids in the window against the saved file, and dados against the shelves they were cut for, about 40 cases | its README |
| H874-leg-outline | how the edges of a filled outline join when lines, arcs and curves meet a hair apart, and what `Part.sortEdges` does to one drawn backwards | its README, worker/revolve.py `_rings` |
| H901-merge-test-set | fresh timings, unique mutation kills and real-bug coverage across all 55 suites, 127 scenario models and 92 window sections for the <=25% time / >=80% catch merge sets | its README, H901's Response |
| H894-linux | which installed programs Napkin finds on this computer, every hint that names a key, and the lines that name a Mac's | its README |
| H895-speckle | how much each see-through or lit surface speckles on this graphics chip, with Godot's own shading and with Lambert, and pictures of each | its README |
| H910-compiled-python | FreeCAD web worker Python compile & contract-scan breakdown after H909, 5-run before/after start times, zero-compile & lean Wood.FCMat checks | its README, docs/web-preview.md |
| H928-groove-floor-hint | screenshots of Push/Pull's toolbar hint hovering and pulling an open groove's floor | its README, H928's Response |
