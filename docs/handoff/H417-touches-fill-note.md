### H417 — handoff.py: the Touches note it writes mustn't fail its own check; README names fill

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: small

Kind: tools
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H412 (the commit hook fills a new brief's Touches, `handoff.fill_staged`) and its follow-up; the
integrator's follow-up of 2026-12-10 (both cleared from `docs/follow-ups.md` with this brief). C05, C08.

Today (seen 2026-12-10, committing H414):
- `handoff.add_to_touches` (`tools/handoff.py` line ~412) closes the Touches paragraph with `FILLED` ("Added when
  it went on the board: ") and each path with its reason in brackets, the reason taken from `brief_touches`:
  `viewport/main.gd (pins op redo dispatch), ..., worker/session.py (tracks created body names for undo/redo).`
- The same commit's Touches check, `touches_problems` (line 307), reads every path-like word in the paragraph, so
  the reason's `undo/redo` failed the commit: `H414: Touches: path does not exist: undo/redo`. The tool's own
  words stopped the commit; the integrator rewrote the line by hand.
- H416's fill added `probes/H416-undo-tree/ (new: its probe folder, probes/README.md)`: it passed, but only because
  `probes/README.md` exists; a reason naming a path is read as a Touches entry.
- `tools/README.md` line 27-28 names `handoff.py archive`, `list`, `overlaps`, not `fill`.

Touches: tools/handoff.py (`add_to_touches`, `touches_problems`, `missing_touches`), tools/test_handoff.py,
tools/README.md

Request:
1. Make what `add_to_touches` writes pass `touches_problems` whatever the reasons say. Your choice how; say which in
   the response. One way: write each added file in the Touches form the briefs already use, the function names
   backticked (`viewport/main.gd (`redo`)`, as BUILD_THE_TOUCHES prints them), with the reasons left out of the
   line (they're printed when the commit fills it, so the integrator still sees why). Another: have
   `touches_problems` skip bracketed text after `FILLED`. Why: the tool must never block the commit it's helping.
2. `tools/README.md`: handoff's line names `fill` (what H412 added, one line, per H413's one-line rule).

Checks: `tools/test_handoff.py`: a brief whose missing file's reason holds a slash (`undo/redo`) and one whose
reason names a real path both come out of `add_to_touches` passing `touches_problems`; plant the fault (today's
code) first and see the first fail. `python3 tools/job.py test`.
