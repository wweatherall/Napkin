### H636 — Coder stats: the Duet PRs as their own coder (T407)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium
Kind: fix
Item: T407
Completes: T407
References: T407, T406, T186

Today (2026-12-18): William ran 15 jobs as GitHub pull requests from Claude Code on the web through Duet
(PRs #1–#15, merged 2026-12-16/17; `gh pr list --state all`). docs/metrics/jobs.jsonl doesn't see them as one coder:
- H600, H605, H610 (PR #3), H615 (PR #2) and H616 have no agent or model; H601 (PR #1) says agent gemini with model
  gpt-6.2-sol. H611 (PRs #8, #9) says Opus 5.5.
- PRs with no H id have no row at all: #4 test gate, #5 links module, #6 reference models, #7 deletion probe,
  #10 T345 ÷2 to a face, #11 units probe, #12 tape links, #13–#15 assembly mode.
- H619's origin "T345 (PR #10, 1f3570fa) design" names no job, so the fault counts nowhere.
Touches: tools/job_metrics.py, tools/integrate.py, tools/test_integrate.py, docs/metrics/jobs.jsonl

Request:
- A coder name for this route, `duet` (Claude on the web; its model as the PR's session reports it, if findable,
  else "unknown (duet)"), shown as its own line in the review's model tables.
- A way to record a merged PR as a row: `job_metrics.py record-pr <number>` (gh for merge commit, files, size,
  dates; the H id from the title/body when there is one, else `PR<number>` as the job id). Backfill #1–#15; fix the
  rows above rather than adding duplicates where an H id row exists.
- Origins that name a PR ("PR #10") count against that PR's row.
- Say in the response what the review's tables show for duet afterwards.
- Tests in tools/test_integrate.py for record-pr, the PR origin and the model label.

Response (2026-12-18, opus-coder, Claude session claude-alder-1218-070401; branch claude/h636-duet-stats, commit b487e5ab)
Coder `duet`: rows from Claude Code on the web carry `agent: duet`, `pr: N`, `pr_created`, and the model the PR's commits name in their Co-Authored-By lines (all 15 say Claude Opus 5.5). The tables label them `Opus (duet)` (or `unknown (duet)` with no Co-Authored-By line), so Duet gets its own line in the card's per-model tables, the review's compact tables and "Bug origins by origin job's model". The web session's quota isn't on this machine, so duet rows have no quota (wk —); the old H601 quota (0.01 weekly) was a local Codex attempt's, not the PR's, and is gone.
`python3 tools/job_metrics.py record-pr N... [--historical]` (gh pr view): which jobs the PR did: an archived Response that names the PR's branch, else the H ids in the title. A named job's row is taken unless its Response names another branch (another coder's work landed). With no row taken, a `PR<N>` row from merge_row: files and lines diffed base...head (#14 and #15 were merged without a merge commit, so merge^1...merge^2 fails), merged = GitHub's mergedAt, score None (no brief, no tier), `title`, `for_jobs`. Running it again changes nothing. `backfill` leaves a duet row's model, thinking and quota alone.
Backfilled #1–#15 (--historical): H601, H615, H600, H605, H610, H616 (PR #9: its Response names its branch, though its title says "follow-up H611") are now duet. PR4–PR8 and PR10–PR15 are new rows. H611 stays Opus 5.5: its Response is opus-coder's local branch 7e70bce2, which is what landed ("The local request controller covers..."), so PR #8 is its own row PR8 with for_jobs [H611]. Rows 593 → 604.
Origins: parse_origin reads "PR #10" as job PR10 when no H id is named; H619 refreshed: origins now PR10 design, H127 brief, H318 coder.
What the tables show for duet now: card "Per-model cost (all H200+ jobs)": `Opus (duet) 17 — bugs 0 partial 0 William $0.00 Quota — Total —` (the PR rows have no tier, so tier 2-3 has 3 and tier 4-5 has 3). It's not in the last-10 window: those rows merged before it. Bug origins: `Opus (duet): 1 (design: 1)` (H619's T345 line). No coder/brief bug traces to a duet job yet, and with no quota there's no total, so duet can't be costed against the others until its usage is recorded.
Tests: tools/test_integrate.py +9 checks (PR origin, brief_fields keeps it, model labels, record-pr taking by title, by branch over the title, not taking another branch's job with its own row from its diff, idempotent, cost rows and bug origins name the duet line). INTEGRATE 279/0; quick test passed on b487e5a.
Origin: H558 design — job rows take agent/model/quota from the local usage log and feedback (merge_row, 47d40cc2, 2026-12-13); the Duet PR route started 2026-12-16, so its rows got none or a local attempt's (H601 gemini/gpt-6.2-sol from a Gemini take and a Codex done).
Origin: H559 design — parse_origin (2e496c24) knew only H ids; PR-only work came later.
Changed from the brief: the H id "from the title/body"; I read it from the title and from Responses naming the PR's branch, not the body; bodies name other jobs as references (PR #10's body names H600), and H616 is found only by its branch.
Changed from the brief: "H611 (PRs #8, #9) says Opus 5.5"; I left H611 as Opus 5.5 and gave PR #8 its own row; the archive says opus-coder's local H611 landed, and PR #9 is H616.
Behaviour choices: duet rows carry no quota rather than the local attempts' readings; G17/C12 (a number from the wrong coder is worse than none).
Follow-up: record the Duet session's own usage (5-hour/weekly) so duet gets a quota and total cost; until then its tables read —.
Follow-up: integrate.py doesn't call record-pr when merging a PR; the integrator runs `python3 tools/job_metrics.py record-pr N` after merging one (or a next job hooks it into the PR merge path).
For the integrator: jobs.jsonl is regenerated data; if main recorded rows since, rerun `python3 tools/job_metrics.py record-pr --historical 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15` after merging and refresh H619 (`refresh_rows`), rather than hand-resolving.
Result: b487e5ab; INTEGRATE 279/0, quick test passed; Duet PRs #1–#15 recorded as coder duet (6 rows fixed, 11 PR rows added), PR origins counted, `Opus (duet)` its own table line.
