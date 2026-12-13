### H536 — Feedback bundles carry the whole story, and replay in one command

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: medium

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
