### H649 — Straggler sweep: anything still on the wrong side of the comitatus / Napkin line (T426)

Author: opus-integrator | Date: 2026-12-19 | Status: queued (after H650) | For: small
Kind: tooling
Item: T426
Completes: T426
References: T330, T425, H642, H648, H650

Today (2026-12-19): after H648, Napkin should hold only its app, its tests and its own decisions, and comitatus the
organization's tools, habits, job records and org decisions. The T330 move and H642/H648/H650 each moved what they knew
of; this is the sweep for what they missed. William, 2026-12-19: "make a small job of someone to look for any
straggling files".
Touches: (not any file in Napkin or comitatus: found by the sweep; list each one you change in your response),
docs/handoff-archive.md

Request:
- Look on both sides for:
  - org files still in Napkin (tools, habits, job records, org proposals or Work items, scripts that only the
    engine runs) and app files in comitatus;
  - live references to paths that moved (`tools/<moved>.py`, `docs/handoff/`, `BOARD.md` in Napkin, the old
    `.githooks`), in code, tests, guides and READMEs. Leave decision records, archived briefs and old probe
    write-ups as written (history), unless a test or tool reads the path;
  - leftovers: empty folders, duplicate copies of a moved file, shims or "moved to" stubs nothing calls any more,
    and `.gitignore` lines for files that no longer exist.
- Move or fix each one; delete what nothing uses. Something you're unsure of goes in your response as a question,
  not a guess.
- Small job: if the sweep finds something big (a whole tool to redesign), list it in your response for its own
  brief instead of doing it here.
- Napkin's quick test and comitatus's tests (`python3 "$COMITATUS"/09_Tools/RUN_THE_TESTS.py`) pass.
