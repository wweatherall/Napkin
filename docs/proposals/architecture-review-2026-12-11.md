# Architecture review, Napkin and comitatus (2026-12-11)

Read at Napkin main `6d3de9d` (H429 merged at `49b1fc4` while this was written; noted where it matters) and comitatus
main `f2e7ac5`. No code changed. Written by Claude from outside the hopper, at William's request; it builds on
`architecture-review.md` (H258), `architecture-review-codex.md` (H259) and `architecture-plan.md` (2026-11-30) rather
than repeating them. Numbers are counted from the code (method below each claim); anything inferred says so.

## Summary

1. The 2026-11-30 plan ("one state, one direction") is still right, and almost none of it is built. Phase 0 landed
   (H264 `reconcile()` and the rest); Phases 1-3 did not, and the coupling they target has grown since.
2. The global history tree (U01) now lives in the window. Who saves it (H431) is the decision that matters next.
3. The worker's action mixins are one class split into files, not modules; the copies, rows and assembly code is a
   tangle that would pay for a real boundary.
4. Most of Napkin's `tools/` is comitatus's job engine living in the wrong repo, and the two repos reach into each
   other by relative path.

---

## Part 1: Napkin, ranked by payoff

### 1. Settle who owns the history tree before H431

**Now.** H429 put the tree in the window (`viewport/history_tree.gd`, owned by `document.gd`). H431 asks the window
to send it to the worker so the worker saves it in the journal. That makes the window, the side that predicts, the
source of part of the saved model, against the U01 spec's own line: "do not introduce competing viewport and worker
journal writers". `history_tree.amend()` also edits a node's op in place (Move's typed correction), and rejections
delete nodes; the spec's invariant 2 says a node's payload never changes. That may be deliberate while T69 is parked,
but it should be a ruling, not a side effect.

**Option.** The worker already sees every branch. When `Session.sync` keeps the common prefix and takes back the
rest, that tail is exactly the path the user left. The worker could record it as a branch, so the tree has one
writer and survives a window crash without a new message. The window needs to say only which removals are not
undo (a rejection the worker already knows; U06's merged History clicks and Move's amendment by the same op id could
carry a flag). The window keeps a read-only mirror for the rail.

**Cost.** A design decision now; much more once H431 has shipped a journal format.

### 2. Build Phases 1a and 3a before more features go into the window

Verified at `6d3de9d`:

- No `answered` signal; `history.gd` still applies FreeCAD's answer by hand (and grew from 224 to 329 lines with
  H429).
- Ten tool files still draw their own drafts (`present_draft` / `register_profile` / `register_line`), and
  `profiles.gd` switches on op type 30 times.
- Modules built on main's handle grew: `ui.gd` 76 to 97 uses of `m.`, `history.gd` 121 to 127. Tests reach through
  `m.` 2,849 times. `main.gd` had 43 commits from 2026-11-30 to 2026-12-10, more than any other file.
- `ui_sync.text` is still written from seven files.

The plan's own estimate (about nine jobs) still holds. Doing 1a first matters most: every feature landing in
the window adds to the glue it removes.

Already done since the plan: op contracts carry `refers_to` / `creates` and the window reads them from `hello`
(H298), so D5's drift is gone.

### 3. A real boundary for copies, rows and assemblies in the worker

**Now.** `action_mixins()` joins about twenty `*Actions` classes into one `Model`. They share one namespace and make
765 `self.` calls into each other's files (counted with `ast`: a `self.<name>` whose method is defined in another
worker file). The tight cluster is `move.py`, `rows.py` and `assembly.py`: move calls rows 40 times and assembly 28,
rows calls assembly 25, assembly calls rows 18. About 250 places outside `board_kinds.py` test a board's kind
themselves (`SSRole`, `SSArrayKind`, `row_kind(`, `TypeId ==`, `isDerivedFrom(`; rows 60, assembly 34, model 31,
move 28, push 23). `BoardRef` exists (T267) but is a view with `is_*` predicates, and callers mostly bypass it.

**Change.** Make the kind the unit: each board kind (the rows of `worker/CLAUDE.md`'s kind table) answers how it
moves, detaches, is made unique, is deleted and where a feature goes, so ops ask the kind instead of testing it.
Give copies/rows/assemblies one interface the other ops call. Inferred: new features keep paying the "teach it all
seven kinds" tax until this exists.

**Cost.** High, but it can go one column of the kind table at a time.

### 4. Give "history" one meaning per word

It currently means `history.gd` (really "apply FreeCAD's answer"), a board's History (Body.Tip steps, U06), the U01
tree, FreeCAD's 20-step undo, the 40-state cache and the journal. Suggest: journal (the saved op path), tree or
timeline (U01), board steps (U06), and rename `history.gd` for what it does, or dissolve it (Phase 3a). Low cost.

### 5. `serve()` as a dispatch table

`worker/serve.py` `serve()` is about 430 lines with an `if cmd ==` ladder (was 330 at H258). A table of handlers
makes ownership rules testable without sockets. Low cost, low urgency.

## Part 2: comitatus and the boundary with Napkin, ranked

### 1. Move the job engine into comitatus

About 21k of the roughly 27k lines in Napkin's `tools/` are organization code: the hopper, integrator tools,
`job.py`, handoffs, to-dos, personal spaces, quota, and the decision-log tooling (by file name; the rest is build,
test and FreeCAD checks). comitatus's own `09_Tools` is about 5.4k lines, 4.5k of them token measurement and its
test. `02_Habits` in comitatus is empty until T134; the habit scripts live in Napkin.

**Change.** comitatus owns the engine. A code base supplies a small adapter: how to build, how to run the quick test
and the gate, and which tests cover a changed file (`tests/test_inventory.json`, `tests/test_coverage.json`,
`tools/test_scope.py` are already most of it). Napkin's `tools/` shrinks to the app's own tools. Inferred: any
second code base gets the engine without copying it.

**Cost.** High, mostly mechanical moves; the adapter needs defining first.

### 2. One-way dependency

Fourteen Napkin scripts reach into comitatus (`comitatus_commit.py`, `integrate.py`, `job.py`, `launch.py`,
`log.py`, `number_ids.py`, `org_todos.py`, `personal_space.py`, `quota.py`, `reading_cost.py`,
`sort_decision_log.py`, `startup.py` and two tests), several by `../../`; `IM_THE_INTEGRATOR.py` runs Napkin's
`02_Habits/REMEMBER_WHO_YOU_ARE.py`. Neither repo works checked out alone (this review's clones had dangling
paths), which also matters for hosting Napkin as a web app. comitatus should call code bases; Napkin should never
name comitatus. First step, cheap: replace the relative paths with one setting.

### 3. Generated views in git

286 of comitatus's last 300 commits are generated (Logs, `05_Jobs/Napkin.md`, to-dos), committed and pushed from
Napkin's hooks (`tools/comitatus_commit.py`, William 2026-11-26: "commit the generated files automatically").
William's own edits are hard to find in that history. A command that renders the same views on demand would give
the same visibility. William's call: this would change his 2026-11-26 decision.

### 4. One layout for principles and rulings at both levels

comitatus keeps principles as `01_Principles/C*.md`; Napkin keeps its `G*` principles among its rulings in
`03_Past_Decisions/rulings/`, with ratings in `01_Principles/`. Same idea, two layouts. Small once Part 2 item 1 is
done.

### Keep

The whole-list sync with `seq` and `Session.sync`'s diff-and-undo; `tool_context.gd` and its allowlist test; op
contracts beside their handlers; prediction checks against FreeCAD (P21); comitatus's principles outranking each
project's; the role files; Process rulings living in comitatus.
