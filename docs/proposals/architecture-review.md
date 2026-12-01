# Architecture review (T209, H258): one state, one direction

Read at main `2a1a046` (2026-11-30). No code changed. Builds on H252, H253, H255, H256 and H257 as given.

**A word first about who wrote this.** The brief asked for a second family (Codex). The board gave the job to a
Claude worker (Opus), so this is *not* the outside view the brief wanted: it is one more Claude reading Claude's
code, and its blind spots are probably ours. I tried to read the code against the principles rather than against
our own guides, and I say where I disagree with us. But a Codex pass on the same question is still worth having;
this one can serve as the thing it argues with.

## Summary for William (half a page)

Napkin's two halves are in good shape where it matters most. FreeCAD's side (the worker) is close to how I would
build it from the principles today. The window's side has one healthy core, the **document** (`document.gd`: the
list of actions and the conversation with FreeCAD), and the tools reach the rest of the program through one
narrow door (`tool_context.gd`). Those two parts have their own tests that run without opening a window, and they
are the parts nobody has had trouble changing.

The friction is in between, in three places:

1. **The window has no single "what FreeCAD last said".** When FreeCAD answers, the answer is torn into pieces:
   the shapes go to the presenter, which boards belong together goes to selection, the wood goes to appearance,
   and a glue file (`history.gd`) hands each piece over by hand. Undo has to remember and restore each piece
   separately. Think of a job where the drawings, the cut list and the hardware list are each kept by a different
   person and nobody keeps the master set.
2. **Each tool draws its own draft.** A tool records the action *and* draws what it will look like. So redo,
   reopening a file and FreeCAD's reloads each need their own code that knows how every kind of action looks
   (there are 37 places in the window that ask "what kind of action is this?"). If the drawing came from the
   action, every path would get it for free.
3. **main.gd is a switchboard everyone calls through.** Splitting it (T113, H177, H187) moved the code but left
   about 75 "forwarders" behind, because the tests reach into the window through main.gd 323 times
   (`m.ops` alone 344). The files that take main.gd as a handle (`history.gd` uses it 121 times, `ui.gd` 76,
   `save_prompts.gd` 69) can only be tested by opening a window.

**The plan** (section 3) is seven small steps, each mergeable with the app working after it. The first is the
cheapest and removes the most daily friction: **the status line listens** instead of being written from seven
files. Then the confirmed answer becomes one object everyone listens to (this finishes what H257 starts), then
drafts are drawn from the action, then the glue file and the forwarders go. A mechanical step (tests stop
reaching through main.gd) is best done by a script the integrator runs at a quiet moment, not by a worker.

## 1. How I'd build Napkin today, from the principles alone

Written before reading the module list; only the wording was tidied after reading.

**Two processes, client and server (G01, G02, P21).** The window predicts; FreeCAD decides. Nothing in the
window waits for FreeCAD.

**FreeCAD side, the worker.** Owns the truth: the `.FCStd` with the action list (journal) inside it (G02, G09,
G14). Each action is one FreeCAD transaction; a failed one is rolled back and answered with a reason (G10). Undo
is FreeCAD's undo. Saving is atomic. The worker answers every request with: which actions it accepted, which it
refused and why, and the boards as they now are. One table says, for every kind of action, what it needs, what it
refers to and what it creates; both sides read that table.

**Window side, five parts, data flowing one way:**

```
 input ──► tool ──propose(op)──► STATE ──signals──► views (boards, drafts, waves, selection
                                   ▲                         highlights, panels, status line)
            FreeCAD's answer ──────┘
```

- **State** (one object): the action list (confirmed + waiting), and FreeCAD's last answer (boards, cuts,
  relationships, wood). It changes in exactly two ways: an action is proposed (or taken back), or an answer
  arrives. Each change is announced as a signal. Undo and redo are just changes to the list.
- **Prediction**: a function from (last answer + waiting actions) to "what it should look like now". Its guesses
  are checked against FreeCAD by named tests (G15).
- **Tools**: gesture state machines. They read the state and the snapping engine, show a live preview (G13), and
  end by proposing an action. They don't draw committed drafts; the views do, from the action.
- **Views**: everything on screen listens to the state and redraws from it. None writes to another.
- **Shell**: menus, files, keys, the Mac behaviours (G03). It builds the parts above and connects them; it holds
  no state of the model.

Shared by all: one snapping engine, one key map (G05), one length parser checked against FreeCAD (G06), one
palette (G07).

## 2. Compared with what exists

**Where it already matches.** The worker (`session.py`, `model.py` and its action mixins, `op_contracts.py`)
is this sketch: diff the action list, take back the tail with FreeCAD's undo, apply the rest in transactions
(`Session.sync`, `session.py:737`). Sending the *whole* list each time with a sequence number
(`document.gd:_send`) is exactly how a game server stays honest, and it is why a late or lost reply can't corrupt
anything (H042). `document.gd` already emits signals for every change (`op_added`, `op_removed`, `synced`,
`sync_failed`, ...) and has 878 lines of headless tests. Tools reach the program only through `tool_context.gd`,
checked by an allowlist test. `selection.gd` has no handle on main.gd at all. Keep all of this.

The real differences, worst first:

### D1. No single "last answer" in the window

**Today.** A sync reply goes `worker_client → history._on_worker` (a 13-branch `if cmd ==` ladder,
`history.gd:117-157`) `→ doc.on_sync_reply → synced → history._on_synced`, which then writes to the waves
(`m.op_waves`), the rejections, the presenter (`show_confirmed`), the profiles (`apply_drawing_edits`,
`drop_confirmed_drafts`), the status line, the drawing script and back to the document (`remove_op`), all by
hand (`history.gd:164-199`). The presenter then reads `bodies.json` and emits `boards_read`, which
`history._on_boards_read` hands on to selection, appearance and the menus (`history.gd:207-212`). The facts of
one answer end up kept in four places: `presenter.body_tris/body_cuts/stock_frames`, `selection.body_assembly/
body_row/body_family/...`, `appearance`'s per-board wood, and the 40-state cache.

**What it costs.** Undo from the cache has to restore each keeper separately; the viewport guide has a line
saying "cached undo/redo states restore relationship metadata as well as geometry": a rule that exists because
the pieces can come apart. `bodies.json` is read and parsed twice per answer (probe finding 7). Rejections need
their own bookkeeping across three files (`document.gd:reject`, `rejections.gd`, `history._on_synced`'s
`drop_now`; H109 moved part of it). H257 (in review) already moves the boards into the reply and makes "one place
take the boards and hand them on": it is the first half of this.

**What moving costs.** Medium. A new small `answer.gd` (or a field in `document.gd`) holding the last reply's
boards; the presenter, selection and appearance read it on one signal. The presenter's cache stores whole answers
instead of pieces.

### D2. Tools draw their own committed drafts

**Today.** Every tool's commit is `ctx.document.append(op)`, then `ctx.view.register_profile / register_line /
present_draft(op, pieces, wave)`, then `ctx.document.sync()` (`rect_tool.gd:291-302`, `push_tool.gd:532-549`,
`move_tool.gd:316-339`, `:593-614`, `:629-642`, and the line, arc, circle and polygon tools). Redo cannot ask the
tool, so `history.redo` has its own switch on op type that redraws profiles but not Push/Pull or Move drafts
(`history.gd:63-73`): those come back only if the state is in the 40-state cache, or when FreeCAD answers.
Opening a file and FreeCAD's reloads rebuild drawings a third way (`profiles.rebuild_rect_drafts`). The
presenter's `present_draft` decides the wave by op type too (probe finding 8).

**What it costs.** Every new kind of action has to be taught to several places, and forgetting one is silent:
there is no test that asks "does redo draw this action like the tool did?". 37 places in the window's own code
switch on op type (19 in `profiles.gd`, 9 in `document.gd`). The draft-by-type code was a recurring source of
follow-up jobs (H096 split profile drafts, H188's profile prediction from Move and Delete).

**What moving costs.** Medium, and the most behaviour-sensitive step: Push/Pull's and Move's predicted pieces are
computed from the gesture, not from the op alone. So the step doesn't try to recompute them: the tool hands its
prediction *with* the proposal (`document.append(op, prediction)`); the document keeps it beside the op (never
sent to FreeCAD) and `op_added(op, prediction)` is what the presenter draws from. Redo re-emits the same pair.
No geometry code moves.

### D3. Modules take main.gd as a handle; tests reach through it

**Today.** `history.gd`, `ui.gd`, `save_prompts.gd`, `measure_box.gd`, `keys.gd`, `menus.gd`, `model_files.gd`,
`presenter.gd` and `rejections.gd` are each built with `self` and use `m.<anything>` (counts above). About 75
forwarders stay in `main.gd` (`var ops: get: return doc.ops`, `func undo(): history.undo()`, ...) and 10 in
`presenter.gd`, because the UI tests read the window as `m.ops` (344), `m.tools` (151), `m.ui_sync` (58),
`m.selection` (45) and so on.

**What it costs.** main.gd is the most-changed file in the repo (114 commits), so jobs touching it queue behind
each other (H252 had to wait for H249). Every split since T113 was a "behaviour unchanged" job spent moving code
without changing who calls it (H177, H181, H187, H188), which is why the forwarders are still here. Modules built
on `m` can't get headless tests; the ones built without it (`document.gd`, `selection.gd`, `tool_context.gd`,
`appearance.gd`, `property_panel.gd`) all have them.

**What moving costs.** Low per file but wide: the test rewrite touches most of `tests/`. It is mechanical
(`m.ops` → `m.doc.ops`), so it should be a script (C05), run once by the integrator when nothing else holds
`tests/`.

### D4. The status line has seven writers

**Today.** `ui_sync.text` (and its colour) is set in 30 places across `history.gd` (10), `main.gd` (8),
`save_prompts.gd` (5), `measure_box.gd` (4), `model_files.gd`, `worker_process.gd` and `ui.gd`; each picks its
own words and its own red/green/amber literal (`Color(0.75, 0.1, 0.1)` and friends: probe finding 14, G07). The
message on screen is whoever wrote last, so `_on_synced` has to know about the rejection note *and* the
preferences problem to decide what wins (`history.gd:186-192`).

**What it costs.** Small but daily: every feature that wants to say something edits a shared file and must
know who else writes there. 58 test reads of `m.ui_sync` check wording that comes from scattered places.

**What moving costs.** Low: one `status.gd` that listens (document state, rejection, worker link, saving) and
works out the line, with the palette in one place.

### D5. What an action refers to and creates is written twice

`document.gd:_op_refs/_op_makes/_op_touches` (`:592-633`) and `session.py:creations` (`:52-68`) both list, by
op type, which ids an action creates. They match today; nothing checks that they keep matching. The worker's op
contracts (`op_contracts.py` → `tests/op_contracts.json`) are the natural home: add `refers` and `makes` to each
contract, and both sides read them (H256's shared-facts file is the place they'd travel in).

### Worker side: small things only

`serve.serve()` is one 330-line function with the request handling nested inside (`serve.py:65-395`); the
probe's finding 4 covers its five copies of the claim-or-raise block. Pulling the handler out as
`handle(conn, req)` with a table of commands would make it testable without sockets. Low priority; nothing has
broken there recently.

## 3. The plan: seven steps toward one state and signals

Each step merges on its own, behaviour unchanged unless it says so, the quick test passing after it. In order:

| # | Step | Touches | Named checks that prove it | Risk |
|---|---|---|---|---|
| 1 | **The status line listens.** New `status.gd` owns `ui_sync`'s text and colour. It listens to the document (`sync_started`, `synced`, `sync_failed`, `removed`), rejections, the worker link and the saving signals, and works out the line by a fixed priority (rejection > worker error > catching up > confirmed). Writers become signals or a `status.say(text, kind)` call; colours come from one palette table (G07). | new `viewport/status.gd`, `history.gd`, `main.gd`, `save_prompts.gd`, `measure_box.gd`, `model_files.gd`, `worker_process.gd`, `ui.gd`; new `viewport/test_status.gd` | `test_status.gd` (headless): each signal sequence gives the line it gives today, including "rejection wins over confirmed" and "the preferences problem shows once"; `grep ui_sync.text` finds only `status.gd` (a check in the test); quick test and `--rejecttest` unchanged | low |
| 2 | **One answer object** (finishes H257). `answer.gd` holds the last confirmed reply (boards, cuts, relationships, wood, the ops key). The document sets it in `on_sync_reply` and emits `answered(answer)`. Presenter, selection and appearance each take it from that one signal; `history._on_boards_read` goes; the presenter's 40-state cache stores answers, so a cached undo restores relationships and wood with the geometry by construction. | new `viewport/answer.gd`, `document.gd`, `presenter.gd`, `selection.gd`, `appearance.gd`, `history.gd`; `test_document.gd` | `test_document.gd`: "an accepted reply sets the answer once and emits `answered` once"; "a stale reply leaves the answer as it was"; new headless check: "undo shown from the cache gives the same selection relationships as FreeCAD's later answer"; `--undotest` and the recorded suites unchanged | medium |
| 3 | **Replies are routed, not laddered.** `worker_client.gd` emits one signal per `cmd` (or a small table maps `cmd` → handler) built once in main's setup; `history._on_worker`'s ladder goes. | `worker_client.gd`, `history.gd`, `main.gd`, `test_document.gd` | headless: "a reply of each cmd reaches its one handler and no other" (table-driven over the 13 cmds in `docs/protocol.md`); `--lifecycletest` unchanged | low |
| 4 | **Drafts are drawn from the proposal.** `document.append(op, prediction := {})` keeps the prediction beside the op (never in the oplog) and emits `op_added(op, prediction)`; the presenter draws on that signal; tools stop calling `register_profile` / `register_line` / `present_draft`. `take_redo` re-emits the pair, so redo draws Push/Pull and Move drafts too (a small, visible improvement: say it in the handoff). `present_draft`'s op-type switch becomes a field of the prediction (probe finding 8). | `document.gd`, `presenter.gd`, `profiles.gd`, `tool_context.gd`, every `tools/*_tool.gd` commit (2-4 lines each), `history.gd` (`redo` shrinks to `doc.take_redo()`) | `test_tool_context.gd`: "a tool's commit calls only `document.append` and `document.sync`" (no `view.*` after append); `test_document.gd`: "redo re-emits the same prediction"; new quick step "redo of a Push/Pull shows its draft before FreeCAD answers"; oplog unchanged ("the prediction never reaches the worker") | medium |
| 5 | **history.gd dissolves.** What's left (open, undo-floor message, `_on_synced`'s wave and drop bookkeeping) moves to its owners: open → `document.gd` + `model_files.gd`; waves listen to `answered` themselves; rejected-op removal is the document's own (`reject` already lives there). | `history.gd` (deleted), `document.gd`, `waves.gd`, `rejections.gd`, `model_files.gd`, `main.gd` | every existing check of `test_document.gd`, quick test, `--rejecttest`, `--undotest`; `history.gd` gone | medium |
| 6 | **Tests stop reaching through main.gd; forwarders go.** A script (`tools/rewrite_test_names.py`, run once by the integrator with the hopper paused) rewrites `m.ops` → `m.doc.ops`, `m.drafts` → `m.pres.drafts`, `m._begin_wave` → `m.pres.waves.begin_wave`, and so on, from one table it also uses to delete the forwarders from `main.gd` and `presenter.gd`. Then `presenter.gd`'s forwarders to `profiles`/`waves`/`selection_view` go the same way. | `tests/**`, `viewport/test_*.gd`, `main.gd`, `presenter.gd`; the script | the gate, unchanged; the script's own table check "no forwarder name is still read anywhere" | low risk, wide reach: run alone |
| 7 | **main.gd is setup and wiring.** With 1-6 done, main keeps `_ready` (build the parts, connect signals), input entry (`_input`, `_unhandled_input`) and the window lifecycle. Materials go to the presenter; the Properties-panel glue (`_request_properties`, `_on_properties`, `_edit_property`, probe finding 12) goes to `property_panel.gd`, listening to `idle` and the selection. Target: under 350 lines. | `main.gd`, `presenter.gd`, `property_panel.gd` | quick test; `wc -l main.gd` < 350 as a line in `test_tools.gd` or the parse check | low |

**Where the forwarders go.** main.gd's ~75: the property forwarders (`ops`, `seq`, `drafts`, `selection`, ...)
vanish in step 6 when their readers (almost all tests) name the owner; the method forwarders (`undo`, `sync`,
`_on_worker`, `_rebuild_rect_drafts`, `_on_rejected`, `apply_vcb`, ...) go in steps 3-5 as their callers connect
to the owner's signal or call the owner directly. presenter.gd's ~10 go in step 6: callers name
`pres.profiles`, `pres.waves` or `pres.selection_view`.

**Why this order.** Step 1 is low risk and touched by nearly every feature job (anything that wants to say
something). Steps 2-3 are the "one state" half; step 4 is the "one direction" half; 5 and 7 are then mostly
deletion. Step 6 can run any time after step 3, but it conflicts with every job that edits a test, so it wants a
quiet moment, not a hopper slot.

**What I'd not do.** Rewrite the presenter's geometry code, the tools' gesture code, or the worker. None of them is
where the friction is.

## 4. Other things, ranked; and what to keep

1. **Make `refers`/`makes` part of the op contracts** (D5). The window and the worker each have their own list of
   what an action creates; one table read by both closes a quiet way to drift. Small; fits H256's file.
2. **A "redo draws what the tool drew" check for every tool.** Today no test compares the draft after redo with
   the draft after the gesture. After step 4 it's one loop over the registry in the quick test.
3. **`serve.serve()` as a dispatch table** (worker side, above). Makes the ownership paths testable without
   sockets, which is where the mutation survivors were (probe finding 18).
4. **Op types as a small enum shared with the worker**, instead of strings compared in 37 places. Only worth it
   after step 4 has removed most of the switches; then it might not be needed at all.
5. **The Circle/Polygon drift** (duplicates probe item 1) is a real bug in waiting; a small fix on its own, before
   anything else in this list.

**Keep, and say so in the guides:**

- The whole-list sync with `seq` (`document.gd:_send`, `on_sync_reply`), and `Session.sync`'s diff-and-undo.
  This is the best decision in the code base: it makes every reply idempotent and every stale reply harmless.
- `tool_context.gd` and its allowlist test. It is the reason tools stayed easy to add (H065-H083).
- The worker's mixin discovery (`action_mixins()`) and per-op contracts: a new action is one method.
- `tests/length_cases.json` (and the rule behind it, P21): every prediction is checked against FreeCAD.
- The scenario tests and the atomic saves.
- `document.gd` knowing nothing of meshes, and `selection.gd` drawing nothing. They are what "one state, one
  direction" looks like already; the plan above extends their shape to the rest of the window.
