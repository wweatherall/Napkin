# Snapshot probe: what would a copy per op cost? (T204, H254)

William asked (2026-11-30) what "a snapshot per op" would mean, and whether it could replace the undo machinery.
`Session.sync` keeps the common prefix, takes the rest back with FreeCAD's undo and applies the new ops. Behind
that sit the journal rebuild past FreeCAD's 20 undo steps, the floor copy (`NapkinFloor.FCStd`) and
`show_as_hidden()` after every sync (findings 19 and 20 of the code probe review). The alternative is to keep a
copy of the document after each op, or a **keyframe** every K ops and replay up to K-1, and to take an action back
by loading the copy, with FreeCAD's undo turned off.

**Answer: keep today's design.** FreeCAD's undo is 10 to 30 times faster than loading any copy. For the common
case (taking back one action) a copy per op would make undo slower, add a 160 ms capture after every action on a
200-board model, and hold 124 MB for 100 copies. Copies also can't replace the journal and the floor copy, because
they don't outlive the session. One part of the idea is worth having: **past 20 steps, start the rebuild from the
newest autosave instead of from empty.** Autosave already writes a full copy at every idle moment, so keeping its
bytes costs a file read and no extra FreeCAD time. On the 200-board model that brings the 5.4 s rebuild down to
about 0.3 s plus the replay.

## How it was measured

FreeCAD 1.1.4 `freecadcmd`, with a clean `-u`/`-s` config for each run, on an Apple M1 with 16 GB. Each model was
run three times, one after another, with the 1-minute load average at 2.8 to 4.2 (the hopper was idle). Every
number is the median of the three runs (nine samples where a step repeats three times within a run); the spread
is under 10% except where noted. The probe script and its raw results are in
`comitatus/04_Personal_Space/opus-coder/Code_Experiments/h254-snapshot-probe/` (`probe.py`, `run.sh`,
`table.py`, `res_*.json`), so it can be rerun.

The three models are built from scenario ops through `Session.sync`, one op at a time, as the app sends them:

| Model | Boards | Ops | What's in it |
|---|---|---|---|
| fixture | 5 | 15 | `tests/scenario_fixture.json` (pin-hole array, mirror, linked copy, through hole, material) plus one `hide` |
| ~50 | 50 | 150 | the fixture unit ten times, 700 mm apart, each with its own ids |
| ~200 | 200 | 600 | the same, forty times (there is no saved `--heavytest` model: `heavy.gd` opens whatever `--model` it's given) |

The extra `hide` op per unit makes Visibility matter. The last op of each model is a `hide`, so "undo 1" takes
back a cheap op. "Undo 5" and "undo 20" take back pushes, mirrors and copies.

## 1. Making a copy

These are timed on the finished model. Bytes are the size of the copy.

| Way to capture | fixture | ~50 boards | ~200 boards | Usable? |
|---|---|---|---|---|
| `saveCopy` to a temporary file, compression 3 (today's floor copy and autosave) | 4.5 ms, 35 KB | 41 ms, 339 KB | 163 ms, 1.35 MB | yes |
| `saveCopy`, compression 0 | 4.0 ms, 321 KB | 36 ms, 3.2 MB | 142 ms, 12.7 MB | yes; 9x the bytes for 13% less time |
| `saveCopy`, compression 1 | 4.5 ms, 39 KB | 40 ms, 373 KB | 161 ms, 1.49 MB | yes; no gain |
| `doc.dumpContent(0)` (in memory) | 2.0 ms, 258 KB | 21 ms, 2.5 MB | 84 ms, 10.1 MB | **no**: its restore loses expressions (section 2) |
| `doc.dumpContent(3)` | 3.2 ms, 34 KB | 32 ms, 327 KB | 129 ms, 1.30 MB | **no**: same restore |
| `copyObject(doc.Objects, True)` into another open document, then recompute | 51 ms | 507 ms | 2,067 ms | **no**: 12x slower, and boards come back different (below) |

A capture costs about 0.8 ms per board, whichever way it's made. Nothing else in the App API or under `Mod/`
captures a whole document (its Python uses only `copyObject` and `saveCopy`: Draft's copy, BIM's project manager, CAM, the Document tests). `Document.restore()` re-reads the document's own file, so it's the same as opening a
copy. The documents `copyObject` makes fail the export comparison on all three models: every board's `stock_frame`
differs, and the board with the pin-hole array loses entries from `cuts`.

## 2. Taking it back

"Back" here means making a copy the live document. Every result was compared with the original, object by object:
type, label, `BodyId`, every `SS*` property, `RectId`, `AssemblyId`, the expressions (`array_follow`,
`through_all`), `Tip`, `LinkedObject`, the mirror's `Source`, `Base`/`Tool`, Placement, Visibility and
`ShapeMaterial`. It was also compared at the model level: `Model.bodies()`, `board_marks()` and the whole of
`export()`'s `bodies.json` except the mesh file names.

| Way back | fixture | ~50 boards | ~200 boards | Same as the original? |
|---|---|---|---|---|
| `App.openDocument` on a `saveCopy` (no recompute) | 9.2 ms | 76 ms | 300 ms | **yes**, everything, on all three |
| the same from compression 0 | 8.7 ms | 75 ms | 292 ms | yes |
| today's `_open_document` (open + `recompute` + `add_hidden_props`) | 8.8 ms | 77 ms | 305 ms | yes |
| `newDocument` + `restoreContent(dumpContent())` | 6.0 ms | 52 ms | 205 ms | **no**: every `through_all` expression (`Extrude.LengthFwd`) is gone, and Origin labels change |
| then `show_as_hidden()` | 0.05 ms | 0.3 ms | 1.3 ms | (Visibility already came back right from the file) |

Swapping the session's `doc` costs nothing next to the load. Opening a copy is about 1.5 ms per board.

Today's numbers for the same steps (`Session.sync`, undo on):

| Today | fixture | ~50 boards | ~200 boards |
|---|---|---|---|
| FreeCAD undo of 1 op (a `hide`) | 0.2 ms | 2.2 ms | 10 ms |
| undo of 5 ops | 8.5 ms | 12 ms | 23 ms |
| undo of 20 ops | 1.0 ms (all 15) | 16 ms | 36 ms |
| past 20: rebuild from empty (`_rebuild`) | (no such case) | 741 ms | **5,450 ms** |
| re-applying 20 ops after the undo | 68 ms (15) | 128 ms | 291 ms |

## 3. Cost per action

| | fixture | ~50 boards | ~200 boards |
|---|---|---|---|
| one op's sync, mean of the last 20, undo on | 4.7 ms | 8.1 ms | 22 ms |
| the same, `UndoMode` 0 | 4.7 ms | 8.5 ms | 23 ms |
| whole build (sum of syncs), undo on / off | 70 / 70 ms | 1.01 / 1.06 s | 8.12 / 8.58 s |
| a `saveCopy` capture after each op | 2.8 ms | 38 ms | 160 ms |

**Turning FreeCAD's undo off saves nothing.** It was 0 to 6% *slower*, which is noise, the same way in all nine
runs. A capture after every op costs 0.6x the op itself at 5 boards and about 7x at 200 boards. It could run after
the reply, in the idle time before autosave, but autosave already runs `saveCopy` in that same idle time. A second
capture would pay the same 160 ms twice. When ops come faster than 160 ms apart (typed values, repeated
push/pulls), captures would queue behind the next sync, against G01 (input never waits on FreeCAD).

## 4. Memory

| | fixture | ~50 boards | ~200 boards |
|---|---|---|---|
| 100 copies held (compression 3 bytes) | 0.3 MB (15) | 23 MB | 124 MB |
| process growth for the build with them held (max RSS) | 3 MB | 103 MB | 379 MB |
| 100 copies at compression 0 or `dumpContent(0)` (estimated: 9x) | | ~210 MB | ~1.1 GB |

FreeCAD's own undo memory couldn't be read: `doc.UndoRedoMemSize` says 0 in `freecadcmd` on every run. For
comparison, whole-process growth by the end of a run was 24, 183 and 700 MB. That includes every probe step.

## 5. Keyframes: worst-case undo of one action

This is the worst case for undo with a keyframe every K ops: load the keyframe and replay K-1 ops. K = 1 is a
copy per op. Medians of nine:

| K | fixture | ~50 boards | ~200 boards |
|---|---|---|---|
| 1 (copy per op) | 8.9 ms | 78 ms | 304 ms |
| 5 | 19 ms | 103 ms | 382 ms |
| 10 | 71 ms | 175 ms | 519 ms |
| 20 | (15 ops only) | 223 ms | 700 ms |
| today, undo 1 | 0.2 ms | 2.2 ms | 10 ms |
| today, worst within 20 | 8.5 ms | 16 ms | 36 ms |
| today, past 20 | | 741 ms | 5,450 ms |

Taking back one action, even a copy per op loses to FreeCAD's undo: 44x slower on 5 boards and 30x on 200
boards. Keyframes win only past 20 steps, where today rebuilds from empty.

## What code would go, and what would stay

`worker/session.py`, function by function, if a copy per op replaced FreeCAD's undo:

| Function (lines) | Today | With a copy per op |
|---|---|---|
| `sync` (737-776, 40) | undo loop + `UndoCount` switch (~8 lines) | becomes "load copy k" (~8 lines): a swap, not a saving |
| `sync`: `show_as_hidden()` (774, 1) | after every sync | still needed: `op_hide` sets `SSHidden`, not Visibility. It could set Visibility itself, but that is 1 line either way |
| `_rebuild` (710-735, 26) | from empty, or from the floor copy | **stays**: copies live in memory, so undo past the session start (G09: undo crosses sessions) still rebuilds from the journal |
| `_capture_floor_bytes` (445-454, 10) | the floor copy | **stays**: it is already a snapshot, the only one that's saved |
| floor copy in `_open_existing` (512-525, 14), `finalize_fcstd`'s `floor_bytes` (3), `write_meta_journal` (5), `_journal` (2), `_write` (1), `reload_outside` (2) | the floor crosses sessions | **stay** (finding 20). Putting a copy per op in the file would be 1.35 MB each at 200 boards |
| new | | a store of copies with a memory cap (~30), capture scheduling around autosave in `serve.py` (~20) |

So about 10 lines would go and about 50 would come. Nothing that findings 19 and 20 kept would go: the journal
rebuild, the floor copy and the zip work all stay, because they are what makes undo cross sessions.

## What could break

- **Outside FreeCAD saves (A36, T64).** A reload makes FreeCAD's file the live document, and every copy taken
  before it describes a document that no longer exists. They'd all be dropped at the reload. Today the undo floor
  says the same thing in one number.
- **The undo floor.** Copies below the floor would have to be refused, as `sync` refuses today (`k <
  undo_floor`). A copy store adds a second place to get that wrong.
- **Two windows.** One window per model (W13), so one session's copies are never shared. No new risk, but a
  worker serving several models holds copies for each one, and the 124 MB is per 200-board model.
- **Autosave.** A separate capture competes with autosave for the same idle 0.25 s, and both call `saveCopy`.
- **Fidelity.** Only open-from-`saveCopy` comes back exact. The two faster or in-memory ways (`restoreContent`,
  `copyObject`) both break Napkin quietly: lost `through_all` expressions, and different stock frames. Anyone who
  later "optimizes" to them needs this probe as a test.

## Recommendation

**Keep today's design.** Don't make a copy per op, and don't turn FreeCAD's undo off. These three numbers decide
it:

1. Undo of one action on 200 boards: **10 ms today against 304 ms** from a copy. Even K = 1 loses 30x in the case
   that happens most.
2. A copy costs **160 ms per action** at 200 boards, about 7x the action itself, while `UndoMode` 0 saves **0
   ms**. The copies would make every action more expensive in exchange for no gain.
3. **124 MB per 100 copies** at 200 boards, and none of it outlives the session, so the journal rebuild and the
   floor copy stay anyway.

**One follow-up is worth a job: rebuild past 20 from the newest autosave.** Past 20 steps, today's from-empty
rebuild takes 5.4 s on 200 boards. Autosave already runs `saveCopy` at every idle moment (`_write`). If `save()`
kept the bytes it just wrote (one file read, ~1.35 MB) for the last few revisions, each tagged with its applied
ops, `_rebuild` could start from the newest one whose ops are a prefix of the target and replay the rest. It would
treat that copy as it treats the floor copy today: the floor is "keyframe 0". With a pause before each action,
that is a 0.3 s load plus a short replay, measured above (K = 1: 304 ms; worst replay of 19 ops: 407 ms), instead of
5.4 s. When actions come too fast for autosave, it falls back to today's rebuild. It adds no FreeCAD calls, and
nothing changes within 20 steps. A sketch: `rebuild_from` in `Session` (~25 lines) that replaces the floor-only
branch of `_rebuild`. The check is a scenario step that undoes 25 steps on a model with autosaves between them and
compares it with a fresh build.
