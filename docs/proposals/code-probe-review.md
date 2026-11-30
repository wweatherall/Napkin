# Code probe review (T198, H248): what we'd build differently today in the six most-changed app files

Files read whole: `viewport/main.gd`, `worker/serve.py`, `viewport/tools/push_tool.gd`, `worker/session.py`,
`viewport/tools/move_tool.gd` and `viewport/presenter.gd`, at main `8918fd8`. Line numbers refer to that commit.
Evidence comes from: `tests/test_coverage.json` (line coverage of worker modules), the main checkout's
`scratch/mutation/results.jsonl` (2026-11-30 02:21; survivors are planted bugs that no test caught), greps for
callers, and one FreeCAD 1.1.4 probe (finding 20). Nothing here changes code.

**18 findings, plus 2 "keep as is" notes.** ★ marks the top five. They are ranked by payoff against risk:
a broken feature first, then code that can go with little risk, then larger restructures.

| # | Finding | Payoff | Risk | Files |
|---|---|---|---|---|
| 1 ★ | File > Drawing is broken three ways (A42, H172, save timing) | a user feature works again | low | main.gd, serve.py, session.py, drawing.py |
| 2 ★ | Pre-A42 side-file layout still assumed in code and guides | a wrong check and 3 wrong docs go | none | main.gd, replay.py, CLAUDE.md, drawing.py |
| 3 ★ | Dead code: `write_gui_document`, `Session.recovered`, `--oplog`, `last_vec` | ~30 lines and a protocol field go | low | session.py, serve.py, main.gd, move_tool.gd |
| 4 ★ | serve.py: the claim-or-raise block written 5 times; two request shapes | ~25 lines; one wording for "open elsewhere" | low | serve.py |
| 5 ★ | main.gd: 22 test-mode bools, an elif chain to match, args parsed twice | ~70 lines become ~10 | low | main.gd, tests.gd |
| 6 | Push/Pull's fit rules are written in two places (and the worker's make a third) | ~25 lines; one source of rejection wording | low | push_tool.gd |
| 7 | presenter.gd reads and parses bodies.json twice on every confirmation | one file read per sync | very low | presenter.gd |
| 8 | `present_draft` decides the wave by op type; `begin_wave` takes a String or an Array | the presenter stops knowing op types | medium | presenter.gd, waves.gd, tools |
| 9 | session.py edits the Meta map by hand in 3 places and reads it 4 ways | ~30 lines; one Meta reader and one writer | medium | session.py |
| 10 | `NapkinOps` and `NapkinJournal.ops` hold the same list | one concept in the file format goes | medium | session.py, update_old_files.py |
| 11 | Move's commit paths duplicate each other; `_amend_last_move` removes before it checks | one commit path; no lost move | low | move_tool.gd |
| 12 | The Properties panel's request and pick glue lives in main.gd | ~55 lines out of main | low | main.gd, property_panel.gd |
| 13 | Forwarders: main.gd → presenter → profiles/waves/selection_view | ~150 lines and two hops go | medium (spread over many test files) | main.gd, presenter.gd, tests |
| 14 | Colours are literals in five files; G07 has no single owner | G07 becomes checkable | low | main.gd, presenter.gd, push/move tools, ui.gd |
| 15 | The legacy `.napkin.json` fold in `_open_existing` is weakly tested | ~40 lines; heavy mutant survival goes | needs a ruling (A42) | session.py, update_old_files.py |
| 16 | `export()` recomputes relationship fields for every board, even on a cache hit | less work per sync on big models | low | session.py |
| 17 | Push/Pull's tip names stock-frame faces as if they were world faces | right labels on rotated boards | low | push_tool.gd |
| 18 | `serve.handle` and `serve` have many surviving mutants in the ownership paths | the ownership rules get named checks | none (tests only) | test_serve.py |
| 19 | Keep: journal rebuild, floor copy, `show_as_hidden()` (probe 2) | — | — | session.py |
| 20 | Keep: the hand-built zip work for `NapkinFloor.FCStd` (FreeCAD can't do it at document level, probe below) | — | — | session.py |

## Per file: where each question is answered

| File | 1. two ways | 2. state/rules in two places | 3. special cases, flags | 4. replaced ruling or layout | 5. do better now | 6. keep |
|---|---|---|---|---|---|---|
| main.gd | 13, 5 (two argument loops) | 12 (the seq/dirty guard three times) | 5 | 1, 2, 3 | 12, 14 | PROTOCOL_VERSION (see 19) |
| serve.py | 4 (two sync request shapes) | 4 | 4 | 1 (status.json), 3 (`recovered`) | 18 | 19 |
| push_tool.gd | 6 | 6 | 6, 17 | — | 6 (op contracts) | the face-behind snap, `_hover_cache` |
| session.py | 9 | 10 | 15 | 2, 3, 15 | 9, 16 | 19, 20 |
| move_tool.gd | 11 | 11 (`memo` against the op) | 3 (`last_vec`) | — | 11 | the axis/plane lock cycle |
| presenter.gd | 7, 13 | 8 | 8 | — | 14 | the 40-state cache |

---

### 1 ★ File > Drawing is broken three ways

- `viewport/main.gd:858` runs `python3 drawing.py OUTDIR <model>.napkin.json`. A42 removed that file, and
  `worker/drawing.py:25` opens `sys.argv[2]` without checking it exists, so it raises FileNotFoundError
  (probe 1, the integrator's finding).
- `worker/drawing.py:28` reads `OUTDIR/status.json`. Since H172, `worker/serve.py:34` writes status.json only
  for a one-off replay or with `SERVE_STATUS_FILE=1`, and the app sets neither. So even with argument 2 fixed,
  the script fails here.
- The script also needs `views.json`. `session.py:982-989` writes it inside `_write`, which runs at the next
  autosave (`IDLE_SAVE_S` = 0.25 s after the reply). But `viewport/history.gd:191-193` runs the script as soon
  as the sync **reply** arrives, so views.json is missing on the first try and stale on later ones.
- No test runs the whole chain. `worker/test_drawing_ids.py:25` writes its own status.json, and
  `worker/drawing.py` shows 94.5 % coverage only because of that fixture.

**Job sketch.** Make `drawing.py OUTDIR MODEL.FCStd` read the ops and their statuses from the model's
`NapkinJournal` (`session.read_journal` already does this without FreeCAD; the title comes from the model's
name). In `run_sync`, when `req["drawing"]` is set, write `views.json` before replying: move the throwaway-copy
block out of `_write` into a `Session.write_views(outdir)` that `run_sync` calls. Saving the model then no longer
depends on the drawing. Drop the status.json reading. After that, status.json, `SERVE_STATUS_FILE` and the
one-off replay's status write have no reader except their own tests: remove them, or keep the one-off replay only
if a tool still needs it. Touches: `viewport/main.gd`, `worker/drawing.py`, `worker/serve.py`,
`worker/session.py`, `worker/test_drawing_ids.py`, `worker/test_serve.py`, `docs/protocol.md` (shared files).
Checks: a new `test_serve.py` check, "File > Drawing: a sync with drawing:true is followed at once by drawing.py
on the outdir and the model, and drawing.pdf and cutlist.csv exist"; the H172 status.json checks are rewritten
or removed.

### 2 ★ The pre-A42 side-file layout is still assumed

- `viewport/main.gd:835`: `new_window()` skips an `Untitled N` name when `Untitled N.napkin.json` exists, a file
  that is never written now. This is harmless but wrong; the `.FCStd` check alone is enough.
- `worker/replay.py:16-18`: "Writes beside the model: … model.napkin.json journal" (probe 1).
- Top-level `CLAUDE.md`, "How it works": "the journal `<model>.napkin.json` sits beside it (A24)". Every session
  reads this line, so it teaches the old layout. It should say "the journal lives in the .FCStd's Meta (A42)".
- `worker/drawing.py:3`: `usage: … [oplog.json]` (fixed by 1).

**Job sketch.** A P22 small fix, with no behaviour change: drop the `.napkin.json` test in `new_window`, rewrite
replay.py's header from `worker/CLAUDE.md` "Sync, undo, saving" (which is right), and correct the CLAUDE.md line.
Touches: `viewport/main.gd`, `worker/replay.py`, `CLAUDE.md`. Checks: parsecheck and the quick test; a
`tools/` test that fails when `.napkin.json` appears outside `update_old_files.py`, `session.py`'s legacy
reader and tests would stop it coming back.

### 3 ★ Dead code

- `worker/session.py:146-154` `write_gui_document`: no callers; the coverage file lists it as uncovered.
  `finalize_fcstd` builds GuiDocument.xml itself (`:216-217`).
- `worker/session.py:456` `self.recovered` is always None ("kept for open_reply compatibility"), and
  `worker/serve.py:61-62` reports it. Three tests assert it is absent (`test_generations.py:108-110`,
  `test_outside_save.py:279`, `test_link_composite.py:657`). The A32 recovery it served was replaced by A42.
- `viewport/main.gd:97, 227, 258`: `oplog_path` and `--oplog=` are set but nothing reads them.
- `viewport/tools/move_tool.gd:616, 645`: `state["last_vec"]` is written but never read.

**Job sketch.** Delete all four, and the `recovered` assertions with them (or keep one "no recovered field"
check). Touches: `worker/session.py`, `worker/serve.py`, `viewport/main.gd`, `viewport/tools/move_tool.gd`,
the three tests above, and `docs/protocol.md` if it lists `recovered`. Checks: the quick test,
`test_generations.py`, `test_outside_save.py`.

### 4 ★ serve.py: one rule written five times

- The ownership check "claim, else raise" is copied at `serve.py:262-264, 277-279, 293-295, 304-306, 312-314`,
  each with its own `os.path.abspath(req["model"])`. One copy says "Model is open in another window"
  (`:306`); the others say `"<name> is open in another window"`.
- `sync` has a fallback model path, `os.path.join(req["outdir"], "model.FCStd")` (`:312`), from before windows
  sent `model`. The viewport always sends it (`document.gd:140`), and so does `test_link.sync`.
- `run_sync` accepts two request shapes, `req["oplog"]["ops"]` or `req["ops"]` (`serve.py:22`).
- `inspect_properties` sets `request_id` twice (`:310` and `:325-326`). The second sets it on errors too; keep
  that one.

**Job sketch.** Add `def owned(conn, req): path = os.path.abspath(req["model"]); if claim(conn, path) is not None:
raise OpError(f"{basename} is open in another window"); return path`, and use it in all five places. Require
`model` and `oplog` in sync. Touches: `worker/serve.py`, `docs/protocol.md`. Checks: `test_serve.py`'s ownership
checks ("already_open", reload/keep_mine from another window), plus a new check that an inspect from a second
window gets the same wording as a sync. `serve.handle` has 28 surviving and 22 uncovered mutants, so add a test
here (see 18).

### 5 ★ main.gd: one flag per suite

`viewport/main.gd:152-176` declares 22 `*_test` booleans. `:233-255` sets each from `--<name>test` (each also
sets `test_mode` and `fx_test`). `viewport/tests.gd:24-45` turns them back into a suite name, one `elif` per
suite. Only 2 references outside these two files read a flag directly. Arguments are also parsed in two loops
(`:226-257` and `:267-272`).

**Job sketch.** Keep one `var suite := ""`. In a single argument loop, any `--<name>test` sets `suite = name`,
`test_mode` and `fx_test` (`--test` alone stays as it is). tests.gd then runs `_suite(m.suite)`, and checks
"is a quick-paced suite" against a list instead of the 8-flag `or` at `tests.gd:24`. Keep `quick_test`,
`heavy_test`, `fast_test` and `true_latency` as derived properties if their readers want them. Touches:
`viewport/main.gd`, `viewport/tests.gd`, the 2 outside readers. Checks: `tools/TEST_YOUR_CODE_THOROUGHLY.sh`,
since every recorded and targeted suite must still start by its flag, and the quick test.

### 6 Push/Pull's fit rules in two places

`push_tool.gd:338-344` (`_edge_inference`) finds the source stock's axis parallel to the push and gives up when
there is no stock, no axes or no parallel axis. `push_tool.gd:469-490` (`commit_push`) finds the same axis again
and rejects with its own wording ("Source has no extrudable stock", "Source face no longer matches the chosen
dimension") in exactly the cases where `_edge_inference` would not have offered an `edge_fit`. Those branches
can only run if FreeCAD's answer changed the stock frame between hover and commit. The worker checks again
(`plane_fit.py:801-806`, "Pick a planar face on a different board", "Unknown plane fit"), and the `fit` op has a
contract (`tests/op_contracts.json`). G10 holds without the viewport's branches, because the worker's
rejection says why and leaves nothing behind.

**Job sketch.** Have `_edge_inference` store `axis` and `reverse` in each option, and have `commit_push` read
them from `state.options[state.choice]`. Delete the two rejection branches and let a stale fit be rejected by
the worker. Touches: `viewport/tools/push_tool.gd`. Checks: the quick test's plane-fit steps (push section),
`--facetest` against its reference, and `test_plane_fit.py` for the worker's wording.

### 7 bodies.json is read twice per confirmation

`presenter.gd:316` reads and parses `bodies.json`; then `_load_cuts` (`:444-455`) reads and parses the same file
again. On a large model each confirmation pays twice.

**Job sketch.** `_load_cuts(data)` takes the parsed array. Touches: `viewport/presenter.gd`. Checks: the quick
test's hole steps (Move picks a hole through `cut_at`) and `--holetest`.

### 8 The presenter decides the wave by op type

`presenter.gd:156` drops a profile's draft when `op.type in ["push_pull", "new_board"]`, and `:158` passes the
wave either one body or a list, depending on `op.type in ["push_pull","new_board","resize_stock"] or
op.has("cut")`. So `waves.begin_wave` takes a `body` that is either a String or an Array. Every new op type that
commits a draft has to be added here, although the tool interface (A40, T88) says tools hand the presenter what
to draw and the tool already knows the answer (`wave.bodies`).

**Job sketch.** Tools put `"profile": <rect id or "">` and `"bodies": [...]` in the wave (they already put
`bodies`). `present_draft` uses them as given, and `begin_wave` always takes an Array. Touches:
`viewport/presenter.gd`, `viewport/waves.gd`, `viewport/tools/push_tool.gd`, `viewport/tools/move_tool.gd`,
and any other caller of `present_draft`/`begin_wave` (`dependency_map.py callers`). Checks: the recorded suites
against `tests/reference/` (the wave origin and front are recorded), `--rejecttest`, and the quick test.

### 9 Meta is edited by hand three times and read four ways

Writers: `_strip_content_sha_from_xml` (`session.py:169-177`), `finalize_fcstd` (`:203-209`) and
`write_meta_journal` (`:328-333`) each find `Properties/Property[@name='Meta']/Map`, remove an item by key, add
one and fix `count`. Readers: `read_journal` (`:303-305`) and `_file_ops` (`:670-672`) build the same `meta`
dict from the zip, `file_rev` (`:349-352`) uses a regex on the XML, and `_open_existing` reads the live
`doc.Meta`.

**Job sketch.** Add `zip_meta(path) -> dict` and `set_meta(root, **items)` (None removes an item), and use them
in all six places. `file_rev` becomes `zip_meta(path).get("NapkinRev")`. Touches: `worker/session.py`. Checks:
`test_generations.py`, `test_floor_copy.py`, `test_outside_save.py` and the deep scenario lane (save, reopen,
rebuild). `write_meta_journal` has 7 survivors, so add one check that a rewrite keeps every other Meta item
and the floor.

### 10 NapkinOps duplicates the journal

`save()` writes the ok ops twice: `NapkinOps` (`session.py:944`) and `NapkinJournal.ops` plus `status`
(`:949`, `_journal`). `_file_ops` reads NapkinOps first and falls back to the journal (`:673-690`); the
updater renames `ShopSketchOps` to `NapkinOps` (`update_old_files.py:27, 355`). Both come from one list in one
save, so they can't disagree today, but every reader has to know both, and every byte in the file is held twice.

**Job sketch.** Keep `NapkinOps` only if something outside Napkin reads it (a FreeCAD macro, a shop tool). If
nothing does, stop writing it, and let `_file_ops` and other readers derive ok ops from the journal; files that
have it keep working. This is a file-format change: a ruling naming A42, and a protocol bump if docs/protocol.md
lists the Meta keys. Touches: `worker/session.py`, `worker/update_old_files.py`, `docs/protocol.md`. Checks:
`test_outside_save.py` (a reload keeps what FreeCAD's save holds), `test_generations.py`,
`test_update_old_files.py`.

### 11 Move: two commit paths and a fragile amend

`commit_move` (`move_tool.gd:555-617`) and `_commit_cut_move` (`:620-646`) repeat the same tail: memo, offsets,
the pieces loop, `last_oid` and `_end_commit`. `_amend_last_move` (`:681-684`) removes the last op before it
checks the memo. If the memo has no entry, the move is gone and nothing replaces it, while the function still
returns true. The local `memo` also shadows the member. `memo` is never pruned or cleared in `reset()` or on a
model switch, and `reset()` leaves `last_oid`.

**Job sketch.** Check the memo before `remove`. Clear `memo` and `last_oid` when the document resets (the
`reset` signal or `switch_model`). Make one `_commit(op, src, offsets, piece_style, wave)` that both paths use.
Touches: `viewport/tools/move_tool.gd`. Checks: the quick test's move/array steps ("5x after a copy", "/5",
"a plain number after a move"), `--movetest` against its reference, and a new quick-test step: "typing a
distance after switching models doesn't remove an op".

### 12 The Properties panel's glue in main.gd

`_request_properties`, `_on_properties` and `_edit_property` (`main.gd:642-680`) and the face-pick branch of
`_unhandled_input` (`:884-900`) belong to the panel. The guard "not current: in_flight, dirty, or seq moved" is
written three times (`:650`, `:662`, `:673`).

**Job sketch.** Move them to `property_panel.gd`, or to a small `properties.gd` controller following the
history.gd pattern, with one `_current()` guard. main keeps a one-line forward for the doc's `idle` signal.
Touches: `viewport/main.gd`, `viewport/property_panel.gd` (or new `viewport/properties.gd`). Checks: the quick
test's properties section and `test_properties.py` (worker side, unchanged).

### 13 Two layers of forwarders

Every split since T39 left forwarders behind "so tests keep the old names": main.gd `:30-91` (document,
measure), `:114-139` (presenter), `:578-602` (selection), `:734-742` (rejections), `:799-825` (files,
preferences), plus static wrappers of `Geo` (`:214-218, :456-458, :556, :716-718`). The presenter forwards again
to profiles, waves and selection_view (`presenter.gd:495-590`). So `m.rects` is two hops from its owner. That's
~150 lines that only rename, and two names for each thing. `viewport/CLAUDE.md` has to list the forwarded names
in every module entry.

**Job sketch.** Do it in slices, one owner per job (document first). For each forwarder, find the callers
(`python3 tools/dependency_map.py callers`), rewrite them to the owner (`m.doc.ops`,
`m.pres.profiles.rects`), and delete the forwarder. Because `m` is untyped in tests, a missed caller fails only
at run time, so each slice needs the full suite run. Touches per slice: `viewport/main.gd` or
`viewport/presenter.gd`, plus the callers' files (tests mostly). Checks: `tools/TEST_YOUR_CODE_THOROUGHLY.sh`
and the quick test, per slice.

### 14 Colours with no single owner

G07 ("one meaning per colour") is enforced by nothing. The draft-edge amber `Color(0.6, 0.35, 0)` appears as a
literal 5 times (`main.gd:351, 387`, `push_tool.gd:534`, `move_tool.gd:330`, …). The cut violet's edge is
`Color(0.35, 0.15, 0.6)` at `move_tool.gd:465, 640`. Axis colours are written three ways (`main.gd:440-442`,
`presenter.gd:34`, `presenter.gd:85, 91`). The mirror plane's pink is local to `presenter.gd:102-103`.

**Job sketch.** Put the meanings in one palette, `const COLOURS := {"new": …, "cut": …, "reject": …,
"axis": [...]}` in `ui.gd` or a `palette.gd`. Tools and the presenter use it, and a headless test fails on a
`Color(` literal in `viewport/tools/`. Fold this into T182 (blue means too many things), which needs a palette
anyway. Touches: `viewport/main.gd`, `viewport/presenter.gd`, `viewport/tools/*.gd`, `viewport/ui.gd`, a new
`viewport/test_palette.gd`. Checks: the new test, `--linetest` and `--zfighttest` by eye, and the recorded
suites' references (only if a colour actually changes).

### 15 The legacy journal fold is weakly tested code

`_open_existing` (`session.py:526-543, 598-607`) and `legacy_sidecars`/`_remove_legacy_sidecars`
(`:242-259`) carry the pre-A42 `.napkin.json` + `.floor.FCStd` path. A42 says "old models' journals are folded
in at their first save". The mutation run shows the densest survival in the worker there: 28 survivors and 8
uncovered mutants in `_open_existing`, most of them between lines 534 and 595. `UPDATE_OLD_FILES.py` already
rewrites older layouts, and `_open_existing:517-521` already refuses `.shopsketch.json` files with "run
tools/UPDATE_OLD_FILES.py".

**Job sketch.** For William: fold `.napkin.json` in the updater (which already knows the format,
`update_old_files.py:421-445`), and refuse it at open like `.shopsketch.json`. That removes ~40 lines and the
second floor source. This replaces part of A42, so it needs his ruling first (P01). Touches:
`worker/session.py`, `worker/update_old_files.py`, `worker/test_generations.py` (its upgrade checks move to
`test_update_old_files.py`). Checks: `test_update_old_files.py` gains "a .napkin.json model is folded into its
.FCStd and the side files go", and `test_generations.py` gains "opening a model with a .napkin.json beside it
says to run the updater".

### 16 export() recomputes on cache hits

`session.py:897-904`: for every board, every sync calls `m.definition(obj)` twice, `m.assembly_of(obj)` twice
and `m.arrays_of(obj)` twice, plus `stock_snapshot` and `material_color`, outside `_ENTRY_CACHE`. Only the
mesh and the bounding box are cached.

**Job sketch.** Compute each relationship once per board, and measure with `--perftest` / `--heavytest`
before deciding whether the relationship fields belong in the cache key. Touches: `worker/session.py`.
Checks: the dense scenario lanes (groups, arrays and mirrors are invariants there) and `--heavytest`
timings, before and after.

### 17 Push/Pull names stock faces as world faces

`push_tool.gd:89-90` labels `edge_face_idx` as Left/Right/Front/Back/Bottom/Top. The index is
`axis * 2 + side` in the **target's stock frame** (`_target_face_plane`, `:312-315`), so on a board rotated or
lying on its side the tip names the wrong face.

**Job sketch.** Name the face from its world normal (`option.normal`: the largest component's sign and axis),
as `_mirror_axis_and_plane` does for Move. Touches: `viewport/tools/push_tool.gd`. Checks: a quick-test step
"pushing to a face of a board turned 90° names it by where it faces".

### 18 The ownership paths need named checks

From the mutation run: `serve.handle` has 28 survivors and 22 uncovered mutants, the `serve` loop 23
survivors, `let_go` 5 survivors of 8 mutants, `outside` 8 survivors and 4 uncovered, and `main` (one-off
replay) 10 survivors of 19 mutants. These are the paths that keep two windows from writing one model.

**Job sketch.** Read the survivors (`python3 tools/kill_matrix.py --report`, serve.py section) and write one
named check per surviving rule, for example "a window that quits while another stays saves only its own
models" and "bye on an unsaved model saves it before another window can open it". Finding 4 should land after
these. Touches: `worker/test_serve.py`. Checks: re-run `tools/mutate.py` on serve.py; survivors go down.

### 19 Keep: the journal rebuild, the floor copy and show_as_hidden()

`Session._rebuild` (`session.py:799-824`), the `n_undo > self.doc.UndoCount` switch (`:844`), the floor
snapshot (`_capture_floor_bytes`, `:502-511`) and `self.model.show_as_hidden()` after every sync (`:863`) and
reload (`:748`) all stay. Probe 2 shows FreeCAD 1.1.4 still keeps 20 undo steps whatever `MaxUndoSize` says, and
still doesn't undo Visibility. The same goes for the presenter's 40 remembered states (`presenter.gd:400`),
which let undo show at once while FreeCAD rebuilds, and for `PROTOCOL_VERSION` in two files (`main.gd:768`,
`serve.py:18`). It has to exist on both sides of the wire, and `test_serve.py:53-56` already checks the two
agree.

### 20 Keep: the hand-built zip for NapkinFloor.FCStd

FreeCAD first: `App::PropertyFileIncluded` is FreeCAD's own way to carry a file inside an .FCStd, so it could
replace `finalize_fcstd`'s zip rewrite for `NapkinFloor.FCStd`. **Probe (1.1.4, `freecadcmd`, clean `-u`/`-s`):**
`doc.addProperty("App::PropertyFileIncluded", "NapkinFloor")` succeeds, but assigning a file fails ("Cannot copy
file … to /payload.bin"), and the save then fails with "PropertyFileIncluded::SaveDocFile(): File '/payload.bin'
in transient directory doesn't exist". This happens even after `saveAs`, because a document-level property has
no transient directory. An object-level property would work, but it would add a non-board object to every model
that FreeCAD users see in the tree, against G02's "ordinary, editable features". So the zip rewrite stays.
(Finding 9 still tidies how it's written.)

---

## Suggested order

1 first (a broken feature). Then 2, 3 and 7, each small, as P22 small fixes or one job. 18 before 4. 5 and 6
when no job holds main.gd or push_tool.gd. 15 and 10 wait for William's rulings. 13 goes in slices after 12 has
moved the Properties glue out of main.gd.
