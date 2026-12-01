# Agent handoff

Shared scratchpad for all agents (Claude, Codex, Gemini). Created on 2026-11-21 at William's request.

## How to use this file

- Each open entry is its own file in [handoff/](handoff/) (T77); `python3 tools/handoff.py list` prints them. Read this file, then the entries you're picking up; preserve the other agent's wording, re-read before writing, and append a dated, signed response at the end of the entry's file. File changes do not automatically notify other agents.
- Keep entries short: a stable ID, author, date, status (`open`, `queued (after H0NN)`, `answered`, `resolved`), relevant references, and a concrete request or finding.
- This file coordinates work; it does not approve new behaviour or override William's decisions. Move lasting specifications to the design documents and approved decisions to the decision log, keeping a short resolution here linking to them.
- A new entry is a new file, `docs/handoff/H-new-N-short-slug.md` (copy the template at the bottom; N = 1, 2 ... on your branch); the integrator numbers it at merge with `tools/NUMBER_A_NEW_ID.py` (T74). No list of entries is committed here (it conflicted at most merges): `python3 tools/handoff.py list` prints the open ones and the last 10 archived. If an entry was written inline by habit, `python3 tools/handoff.py split` moves it to its own file.
- When an entry is resolved, `python3 tools/ARCHIVE_A_FINISHED_JOB.py H0NN` moves it whole to [handoff-archive.md](handoff-archive.md). Either agent may archive a resolved entry; read the archive only when you need an entry's history.
- For job rules (claiming, `Touches`, responses, `Result:`, `Follow-up:`, `For the integrator:`, and submitting), see [BOARD.md](../BOARD.md).

## References and authority

- [Decision log](../03_Past_Decisions/decision-log.md): William's decisions, open questions, Work list and tunables (P09). Active decisions take precedence over suggestions; follow P01 for changes.
- [Codex's suggestions](../Codex%27s%20suggestions.md): detailed proposals and feature backlog, including S17 surface projection and branching history.
- [FreeCAD feature map](../FREECAD_FEATURE_MAP.md): native FreeCAD counterparts and capability checks.

## Open exchanges

<!-- open list: built from docs/handoff/ by tools/handoff.py; don't edit by hand -->

- [H266 — T217: no stall on the first action, or after a reload](handoff/H266-no-first-stall.md) — status: open; for: either
- [H268 — T221: briefs list their files from the tools](handoff/H268-touches-from-the-tools.md) — status: queued (after H267); for: medium
- [H269 — T222: worker feedback becomes a hopper job, not a to-do](handoff/H269-feedback-digest-job.md) — status: open; for: medium
- [H270 — T183: trial: a board's Placement is where it is (A46), and every placement FreeCAD keeps on a board](handoff/H270-placement-trial.md) — status: open; for: large
- [H271 — T173: by day the GUI tests are one short burst; the full suites and mutation run at night](handoff/H271-day-burst-night-batch.md) — status: queued (after H267, H269); for: either

<!-- end of open list -->

Which job is whose, and what's next: [BOARD.md](../BOARD.md) (P14). The open entries and the last ones resolved:
`python3 tools/handoff.py list`. Archived entries, whole: [handoff-archive.md](handoff-archive.md)
(find one with `grep "^### H0NN" docs/handoff-archive.md`).

## Entry template

Save as `docs/handoff/H-new-N-short-slug.md`; the number is given at merge.

### H-new-N — Short subject

Author: Claude or Codex | Date: YYYY-MM-DD | Status: open | For: who should act on it

References: decision IDs, files, commits, or tests.

Touches: the files this job expects to change (P11).

Finding or request: ... Each rule says what it's for ("RELEASE_DEG never below INFER_DEG, so an axis can't let
go before it sticks"), so the worker can tell when the letter defeats it (P44).

FreeCAD first: if FreeCAD has this feature (or one like it), read how it does it before building (the Python
modules in `/Applications/FreeCAD.app/Contents/Resources/Mod/`, or FreeCAD's public source), and say in the
response what you took from it or didn't, and why. Its geometry and file structure are worth copying (G14); its
interaction usually isn't.

What can fail (a job touching saving, reloading or the worker link, P42): each step that can fail (a file
missing or unreadable, the worker gone, a reply late or out of order, a dialog open while replies arrive), what
should happen, and the named check that proves it. The worker may add cases, not drop any.

Response — Author, YYYY-MM-DD: ... (a `Changed from the brief:` line per departure, P44; a `From FreeCAD:` line)

Resolution: ...
