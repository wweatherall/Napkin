# H452 measure after Phase 1: H263's job-friction counts, recounted
Findings: docs/proposals/phase-1-measure.md (section 3; sections 1 and 2 rerun ../H261-frame-probe and ../H262-sync-probe).
Rerun from a Napkin worktree: `python3 probes/H452-measure-phase-1/friction.py [<main checkout>/.git/napkin-usage.jsonl]`
(the usage ledger defaults to the git common dir's). It prints three tables split by job number: H001–H263 (H263's span),
H264–H436 (to the end of Phase 1), H437 on. Edit `PHASE1_DONE` and `period()` to measure after Phase 2.
friction-2026-12-11.txt is its output on main d403bf2a.
H477 added `PHASE3_FROM` (spans H437-H452 and H453 on) and a conflicts-settled-by-hand table; its output is in ../H477-measure-after-phase-3/.
