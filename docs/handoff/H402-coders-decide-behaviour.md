### H402 — Workflow rules from William's coder-round answers: coders decide behaviour (P103), Gemini small fixes, personal time, no agent-handoff.md (T176)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T176
Kind: workflow (docs + tools)
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William's answers, 2026-12-09 (T176 note; docs/proposals/T176-coder-round-review.md AUT-01, AUT-02,
HOP-06, Q05). P103 (new, comitatus/03_Past_Decisions/rulings/P103.md): "Take your best guess on principles and
previous decisions (look for the spirit). Send it through as a note in the submission to the hopper; flag the behaviour
choice in the summary when the integrator tells me about the feature implementation." Our own workflow tools get no
tests (CLAUDE.md); the merge and ID numbering are still tested.

Touches: CLAUDE.md, AGENTS.md, GEMINI.md, BOARD.md, docs/integrator.md, docs/agent-handoff.md (removed),
tools/integrate.py, tools/job.py, tools/startup.py, tools/handoff.py, tools/number_ids.py, tools/reading_cost.py,
tools/test_integrate.py, tools/test_integrator.py, tools/test_number_ids.py

Request:
1. **P103**: replace "Behaviour choices are William's/his: ask ..." in CLAUDE.md (~24), AGENTS.md (~19) and BOARD.md
   (~48) with one short line of P103. A coder's response gets a `Behaviour choices:` line per choice (what, which
   principle or decision it follows). `integrate.py` prints those lines in its "for you now" list at merge, like
   `Changed from the brief:`, so the integrator puts them in William's summary. `job.py wait` without `--scope` (a
   question for William) stays for real blockers only: say so in one line.
2. **Gemini small fixes** (AUT-02): delete GEMINI.md's "No small fixes" line; Gemini follows P22 like the others.
3. **Personal time** (HOP-06): remove the P71 line from the coder's start-up brief (`tools/startup.py` ~823-831,
   ~976-979); it appears only in the message a coder gets when its job comes back clean (`tools/job.py` ~1788).
   The integrator's brief keeps its line.
4. **Cut docs/agent-handoff.md** (Q05): move what's still needed (the entry template; how to read an entry) into
   BOARD.md in a few lines, delete the file, and point every reference at BOARD.md (the tools listed in Touches, and
   CLAUDE.md, AGENTS.md). `queue_feedback_digest` and `number_ids` must not try to `git add` it. Brief files in
   docs/handoff/ stay.
Checks: `tools/TEST_YOUR_CODE_FAST.sh` (the tools tests for integrate, integrator lock and numbering).

## Response — Gemini, 2026-12-09

Branch: `gemini/h402-coders-decide-behaviour` | Commit: `5c50e4b9`

- **P103**: replaced the "behaviour choices are William's/his: ask..." guidance in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, and `BOARD.md` with P103 (`Behaviour choices:` line per choice in the response, and `job.py wait` without `--scope` for real blockers only). Added `Behaviour choices:` parsing (`behaviour_choices`) and `"for you now:"` / merge-commit reporting in `tools/integrate.py` (single and batch merges, without triggering a P44 pause), noted it in `docs/integrator.md`, and added tests in `tools/test_integrate.py`.
- **Gemini small fixes**: removed the "No small fixes" line from `GEMINI.md` so Gemini follows P22 like the other agents.
- **Personal time**: removed `"worker"` from `PERSONAL_TIME` in `tools/startup.py` while keeping `"integrator"`; workers now see the P71 allowance only on clean submit in `tools/job.py`.
- **Cut `docs/agent-handoff.md`**: moved the entry-reading and entry-template summary into `BOARD.md`, removed `docs/agent-handoff.md`, updated references in `CLAUDE.md`, `AGENTS.md`, `tools/handoff.py` (including guarding `split()` when the file is absent), `tools/number_ids.py`, `tools/reading_cost.py`, and `tools/job.py` (`reused_quick_pass` and `queue_feedback_digest` no longer reference or `git add` it).

Verified: `python3 tools/job.py test` passed on `5c50e4b` (all 11 tools feature suites including `INTEGRATE TESTS: 121 passed`, `LOCK TESTS: 18 passed`, `ID TESTS: 56 passed`).

Result: 5c50e4b; tools quick test passed (11 suites, INTEGRATE TESTS 121/121, LOCK TESTS 18/18, ID TESTS 56/56); P103, Gemini small fixes, personal time, cut docs/agent-handoff.md
