### H392 — Coder-round review: what's already true for each of William's points, and the questions answered (T176)

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H391) | For: medium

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
