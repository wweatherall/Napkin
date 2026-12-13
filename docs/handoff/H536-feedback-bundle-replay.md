### H536 — Feedback bundles carry the whole story, and replay in one command

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: medium

Kind: tooling
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H535's digest (workers on H519, H522, H524 each rebuilt William's case by hand: H522 had to recover 17 of
57 ops from the saved drawing); T302/H366 (the feedback bundle), P107 (every bundle becomes work, so reproducing them
fast matters).

Touches: viewport/feedback.gd, tools/READ_WILLIAMS_FEEDBACK.py, tools/replay_bundle.py (new), tools/test_read_williams_feedback.py, viewport/tests/quick/feedback.gd,
viewport/tests/quick/, viewport/CLAUDE.md, docs/integrator.md

Request:
1. `feedback.gd` writes the whole journal in `ops.json` (not the last `OPS_TAIL_COUNT` = 40), with each op's status, the
   rolled-back ops of the branch it was on, the selection's edge and face references (`ctx.selection.edges()` / `faces()`,
   model mm), and a selected group's member IDs expanded.
2. `python3 tools/replay_bundle.py "<bundle>" [--then ops.json] [--model out.FCStd]`: rebuilds the bundle's model in
   freecadcmd from `ops.json`, appends extra ops if given, and prints each op's result (ok / refused with the worker's
   words, time). `READ_WILLIAMS_FEEDBACK.py` prints the replay command for each bundle.
3. Tests: a bundle written by the quick test replays to the same boards (count and bounds); an appended refused op is
   reported, not raised. Bundles written before this change still replay from what they have, saying what is missing.
4. One line in docs/integrator.md and viewport/CLAUDE.md on using it.

Result line: 142205 replayed in one command, op count and time.

Changed from the brief:
- `viewport/document.gd`: added `op_statuses` (seeded in `accept_open`, updated in `on_sync_reply`, cleared in `reset`) so `feedback.gd` has each op's worker status.
- `viewport/main.gd`: moved `var feedback = ...` after `var worker = ...` because `feedback` was previously initialized before `measure`, `sel`, `rejections`, and `worker`, leaving `_sel`/`_measure`/`_rejections`/`_worker` null in `feedback.gd`.
- `tools/replay_bundle.py`: added `--json` flag so `viewport/tests/quick/feedback.gd` can verify replayed board count and `world_bbox` bounds directly.

Response:
- `viewport/feedback.gd`: writes the full journal in `ops.json` (removed `OPS_TAIL_COUNT = 40` truncation) along with `statuses` (per-op worker status) and `branches` (rolled-back ops from `model_history_tree.export()`), and writes `selected_edges`, `selected_faces` (model mm), and `selected_groups` (expanded member IDs) in `state.json`.
- `tools/replay_bundle.py`: rebuilds any bundle's `ops.json` in `freecadcmd` (`--then` to append extra ops, `--model` to save `.FCStd`, `--json` for structured output), prints each op's result (`ok` or `refused` with the worker's message and time) without raising on refused ops, and notes missing data on pre-H536 bundles (`total_ops > len(ops)`, missing `statuses` / `branches`).
- `tools/READ_WILLIAMS_FEEDBACK.py`: prints `selected_groups`, `selected_edges`, `selected_faces`, non-ok op statuses, rolled-back branch count, and the `python3 tools/replay_bundle.py "<bundle>"` command for each bundle.
- `docs/integrator.md` & `viewport/CLAUDE.md`: added one-line usage note for `tools/replay_bundle.py`.
- Tests: `viewport/tests/quick/feedback.gd` (21/21 passed, including > 40 ops, statuses, rolled-back branches, edge/face/group selection, and `replay_bundle.py` board count & `world_bbox` match) and `tools/test_read_williams_feedback.py` (10/10 passed, including `--then` refused op, `--model`, and pre-H536 missing-data notes). Full `TEST_YOUR_CODE_FAST.sh` passed (QUICK 1355/1355 in 46.6 s, all 47 feature suites).

Result: 142205 replayed in one command: 10/40 ops ok in 87.0 ms (missing first 17 of 57 ops, op statuses, and rolled-back branch ops noted).
