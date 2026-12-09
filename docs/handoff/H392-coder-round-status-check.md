### H392 — Coder-round review: what's already true for each of William's points, and the questions answered (T176)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T176
Kind: research (read-only, writes one proposal file)
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: `docs/briefs/coder-round-markup-gpt-2026-12-08.md` (GPT's grouping of William's handwritten markup: items
HOP-01..06, DOC-01..07, AUT-01..04, PRI-01..06, TEST-01..03, PER-01..03, Q01..Q08); H391's transcript
`docs/briefs/coder-round-full-markup.md` (his exact words, page by page: use it where GPT's wording and his differ);
`docs/briefs/coder-round-full.md` (what the H215 coder read). The round is from 2026-11-28; much has changed since
(the hopper launches workers now, H366 added the feedback box, P71 personal time), so check today's main.

Touches: docs/proposals/T176-coder-round-review.md (new)

Request: write `docs/proposals/T176-coder-round-review.md` with one short section per item, in GPT's order:
1. **Today**: what main does now, with the file and line or commit that shows it (e.g. `tools/job.py:1789` for P71's
   personal-time line). Say "already done", "partly", or "not done".
2. **In the way**: any ruling, principle or doc it conflicts with, by ID (`python3 tools/log.py show <ID>`).
3. **Simplest change**: one or two lines, preferring removing a step to automating it, and automating to instructing
   (William's direction). Files it would touch.
4. For the Q items, an answer from the repo and the saved transcripts (`python3 tools/reading_cost.py H215`, the
   Gemini transcript it reads), saying what is Comitatus's and what is Gemini's app's (Q04, Q06, Q08). Where the
   evidence isn't there, say so.
5. PRI-01..06 change principles, which are William's: for each, quote the current text and offer two short wordings
   for him to pick from; don't change any principle.
Then `## Jobs`: group what isn't done into a few coherent jobs (title, items, files, size), the ones that remove the
most reading per coder round first; and `## For William`: the decisions only he can make, one line each.

Don't change any brief, guide, tool or principle in this job: it's the map for deciding with William (T176).

Checks: none (G15). Result line: items checked, how many already done / partly / not done, jobs proposed, decisions
for William.

Response — Gemini, 2026-12-08:
- Branch: `gemini/h392-coder-round-status-check`, commit `9a165141`
- Wrote `docs/proposals/T176-coder-round-review.md` checking all 29 action items (`HOP-01..06`, `DOC-01..07`, `AUT-01..04`, `PRI-01..06`, `TEST-01..03`, `PER-01..03`) against current `main` (`f431cecc`) and answering `Q01..Q08` from the repo and H215's Gemini transcript (`6af2a9f7-b0af-486e-b5d4-546a2f71b0a5`, via `reading_cost.py H215`).
- Verified: `python3 tools/job.py test` passed on `9a165141` (11 tools feature suites passed in 33 s; viewport skipped as tools/docs-only).
- Summary: 5 already done (`HOP-02`, `HOP-05`, `AUT-03`, `AUT-04`, `TEST-03`), 10 partly (`HOP-01`, `HOP-03`, `HOP-04`, `DOC-03`, `DOC-04`, `PRI-01`, `PRI-03`, `PRI-04`, `PRI-05`, `TEST-02`), 14 not done (`HOP-06`, `DOC-01`, `DOC-02`, `DOC-05`, `DOC-06`, `DOC-07`, `AUT-01`, `AUT-02`, `PRI-02`, `PRI-06`, `TEST-01`, `PER-01`, `PER-02`, `PER-03`), 8 questions answered (`Q01..Q08`); grouped into 6 coherent jobs and 6 decision items for William.
- Result: 9a165141; quick test passed (11 tools feature suites, viewport skipped); 37 items checked (5 already done, 10 partly, 14 not done, 8 Qs answered), 6 jobs proposed, 6 decisions for William.
