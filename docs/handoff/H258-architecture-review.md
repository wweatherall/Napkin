### H258 — T209: an architecture review by a second family

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: codex

References: T209; the code probe (docs/proposals/code-probe-review.md, code-probe-duplicates.md); the snapshot
probe (docs/proposals/snapshot-probe.md). William, 2026-11-30: Napkin is past halfway and "it's getting hard to
work on ... a bit cludgy in some places", which he expects from how it was built (one job at a time, by agents).
The code so far was written and reviewed by Claude models: you are here as a second family, for the blind spots we
share. Disagree with us wherever the code says so.

Reading path: the 13 principles (`python3 tools/log.py show --top`); ARCHITECTURE.md and docs/protocol.md by
section; viewport/CLAUDE.md, worker/CLAUDE.md, viewport/tools/CLAUDE.md; the two probe reports above; then the code
you need, starting with viewport/main.gd, document.gd, presenter.gd, history.gd, selection.gd and
worker/session.py, serve.py.

Touches: docs/proposals/architecture-review.md (new). No code changes.

Already decided or in the queue, so take them as given and build on them: the sync reply carries the boards, mesh
files stay files (H257); facts both sides need in one shared file (H256); undo past 20 steps rebuilds from the
newest autosave (H255); FreeCAD's undo stays, no copy per op (the snapshot probe); the viewport predicts and FreeCAD
decides, as an online game's client and server do (P21); main.gd's test flags become one suite name (H252).

Direction William chose (2026-11-30), to turn into steps: **one state, one direction**. The window's state lives in
one place (the op list plus FreeCAD's last confirmed answer); tools propose ops; the state changes only when an op
is added or an answer arrives, and says so by Godot signals; everything else (presenter, selection, panels, wood,
waves) listens and redraws from it; main.gd shrinks to setting things up and connecting them.

Request, in docs/proposals/architecture-review.md:
1. From the principles alone, sketch how you would build Napkin today, one page: the parts, what each owns, how
   they talk. Don't look at our module list until you have.
2. Compare with what exists. For each real difference: what it costs us today (name files, and the jobs it slowed
   or broke: `git log` and docs/handoff-archive.md tell you), and what moving would cost.
3. The plan: small steps toward one state and signals, each mergeable on its own with the app working after it,
   in order, each with Touches and the named checks that prove it. Start with the step that removes the most
   friction for the least risk. Say where the forwarders in main.gd and presenter.gd go.
4. Anything else you'd change that we haven't seen, ranked; and what's good and should stay.
At most ~15 pages of reading for William; lead with a half-page summary in plain words: he is a teacher with a
shop and construction background, not a software developer.

Checks: none: this job reads and reports. Result line: the summary's three main points.

**Response (Claude, opus-coder, 2026-11-30):** docs/proposals/architecture-review.md (~6 pages). Note: the board
gave this job to a Claude worker, not the second family the brief asked for; the report says so up front, and a
Codex pass on the same question is still worth queueing. Changed from the brief: none. Sketch from the principles
written before reading the module list; seven mergeable steps (status line listens; one answer object, finishing
H257; replies routed by a table; drafts drawn from the proposal, so redo draws Push/Pull and Move too;
history.gd dissolves; a one-off script rewrites the tests' `m.*` reads and deletes the forwarders; main.gd to
setup and wiring, <350 lines). Also found: what an action creates is listed twice (`document.gd:_op_makes`,
`session.py:creations`), unchecked: belongs in the op contracts.

Result: 23fbdf6; quick test passes (tools-only); (1) the worker and document.gd already work as "one state, one direction"; (2) the friction is that the
window keeps FreeCAD's answer in four pieces and each tool draws its own draft, so redo/open/reload each redraw by
op type; (3) seven small steps fix it, starting with the status line (low risk, touched by most jobs), with the
test rewrite done by a script at a quiet moment.
