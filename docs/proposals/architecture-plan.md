# Architecture plan: one state, one direction (2026-11-30)

The integrator's plan, from two reviews and four probes. William chose the direction (2026-11-30): the window's
state lives in one place, tools propose actions, the state changes only when an action is added or FreeCAD answers,
it says so by Godot signals, and everything else listens and redraws.

Sources: docs/proposals/architecture-review.md (Claude, H258), architecture-review-codex.md (Codex, H259),
half-applied-answer.md (H260), big-answer-frame-time.md (H261), sync-time-breakdown.md (H262), job-friction.md
(H263), snapshot-probe.md (H254), code-probe-review.md (H248).

## What the evidence says, in five lines

1. The worker is close to right. Its slowness on big models is two uncached computations, not its design (H262).
2. The window's friction is where FreeCAD's answer meets the screen: no single ordered step applies it, and that
   already hides boards (H260's vanishing board).
3. Tools drawing their own drafts is the next cost: redo, reopen and reload each redraw actions their own way.
4. main.gd holds jobs back more than any other file (22 jobs queued behind it, median 1.4 h; H263).
5. Most job friction isn't the app at all: briefs that miss files (48% of jobs), one generated doc that conflicts in
   most merges, and flaky gates (H263).

## Phase 0: fixes the probes found (queued, H264-H267)

| Job | What | Why first |
|---|---|---|
| H264 | One `reconcile()` squares the screen with confirmed boards and live drafts; rejected actions removed in one step | Fixes the vanishing board; it is also the first piece of "one ordered path for applying an answer" |
| H265 | Stock frames cached, array index once per export | 486 -> ~55 ms per sync on 200 boards (G01) |
| H266 | Warm the shaders; mesh files named by content | The 200 ms first-action stall; reloads rebuild only what changed |
| H267 | Generated handoff lists out of git; gate reruns a failed check once; one-call merges | The commonest conflicts and gate noise |

## Phase 1: one state

**1a. The answer is applied in one ordered step, and "last answer" is kept apart from "what's shown".**
H264's `reconcile()` is the core. This step finishes it: `document.gd` keeps the last accepted answer (boards,
cuts, ops key) and emits one `answered` signal; the presenter, selection and wood take it from there;
`history._on_boards_read` goes. A cached undo changes what's shown, never the last answer (Codex's distinction).
Reload and sync use the same path. Checks: a stale reply changes neither; a rejected action, its dependent and an
unrelated one in one reply; reload with changed geometry and a pending edit (H260's cases). Medium. For: codex.

**1b. The status line listens.** First record today's message sequences as checks (Codex: a fixed priority changes
what you see), then one `status.gd` owns the line and the palette's status colours. Low after the checks exist.

## Phase 2: one direction

**2a. Drafts come from the action, piloted on Push/Pull.** `document.append(op, prediction)` keeps the prediction
beside the op (never sent to FreeCAD) and emits it; the presenter draws on that signal; redo re-emits it, so redo
shows its draft at once even on a cache miss. Reopen and reload keep the journal-based redraw. Then Move, including a
typed amendment under the same id (Codex: a prediction keyed by id alone replays the old distance). Then the other
tools, one per job. Check per tool: "redo draws what the gesture drew". Medium. For: codex.

## Phase 3: the glue goes

**3a. history.gd dissolves by transition** (Codex: not in one go): open and reload to the document and
model_files; reply routes go with their handlers (Claude's step 3 folds in here); rejection and wave completion to
waves and rejections. Each move keeps the order H264 and 1a pinned.

**3b. The Properties panel gets a controller** with explicit document, selection and transport inputs; main.gd's
property glue goes (probe finding 12). Check: a delayed reply for an old request is ignored.

**3c. Forwarders retire with their owners.** Each step above rewrites the tests that touch the part it changes to
name the owner, and deletes the forwarders that leave no readers. No single big rename script (Codex: the wide
change carries real risk). Measure main.gd by what it depends on and how many jobs queue behind it, not a line count.

## Beside the phases (small, any time)

- **Touches built by a tool** (H263 friction 1, 48% of jobs): when the integrator writes a brief,
  `dependency_map.py callers` and the coverage map suggest the callers and the covering tests (test_serve.py's
  protocol assertion, tool_context.gd, the op registry are the usual misses).
- **What an action refers to and makes, in one table** both sides read (Claude review, section 4.1): a quiet way for
  the window's and the worker's lists to drift today.
- **serve.py's loop as a dispatch table**, so its ownership rules are testable without sockets (H250's survivors).
- **Workers read less before their first edit**: Claude workers spend a median 31% of a job's tokens before it
  (H263 section 5); a short "how to run and read a test" in the worker brief would stop the reads of gate.sh and
  quicktest.sh.

## Keep (both reviews agree)

The whole-list sync with `seq` and the worker's diff-and-undo (every reply idempotent, every stale reply harmless);
FreeCAD's own undo and the journal (the snapshot probe); `tool_context.gd` and its allowlist test; the worker's
mixins and op contracts; the prediction checks against FreeCAD (P21); the scenario tests and atomic saves;
`document.gd` knowing nothing of meshes and `selection.gd` drawing nothing.

## Order and size

Phase 0 is running. Then 1a (one job), 1b (one), 2a (Push/Pull, then Move: two), 3a (two or three), 3b (one), with
3c inside each. About nine jobs after Phase 0, one at a time; each leaves the app working and the gate passing.
Re-run H261's frame probe and H262's sync probe after Phase 1 and Phase 2: they are the measure of whether it helped,
along with H263's counts (jobs queued behind main.gd, Touches misses).
