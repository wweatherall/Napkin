### H412 — Touches fill themselves in when a brief goes on the board

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium
Kind: tools
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: William, 2026-12-10 (integrator-round markup, page 13, beside BUILD_THE_TOUCHES / dependency_map /
protocol_map): "how automatic is the running of these"; and: "maybe build the touches should run automatically when
you put a job on the board ... we want to make it possible to do things by hand but also to eliminate everything that
doesn't have to be." C05 (can it just be a Python script?). The H410 digest: H408's brief skipped the new-op pins and
H407's lacked `viewport/tools/tool.gd`.

Today: `dependency_map.py` and `protocol_map.py` already run by themselves (`.githooks/pre-commit`). Touches is still
written by hand: the integrator runs `tools/BUILD_THE_TOUCHES.py <file>[:<function>]... [--new-op] [--new-tool]
[--protocol] [--preference] [--new-drawing]` (`tools/brief_touches.py`) and trims by judgment, and `job.py board`
(`touches_gaps`, tools/job.py ~line 2263) only prints "Hxxx Touches may be missing: ..." afterwards, which nobody has
to act on. The pre-commit hook runs `python3 tools/handoff.py check --staged` on any staged `docs/handoff/` file.

Reading path: `tools/job.py` (`touches_gaps`, `coupling_companions`) → `tools/brief_touches.py` (`build_touches`) →
`tools/handoff.py` (`staged_briefs`, `touches_problems`, the `check` command) → `.githooks/pre-commit`.

Touches: tools/handoff.py, tools/job.py, tools/brief_touches.py, .githooks/pre-commit

Request:
1. When a commit on main **adds** a brief to `docs/handoff/` (a new file, Status open or queued), add what
   `brief_touches.build_touches` finds missing to its Touches line, each with its reason in brackets, the way
   `touches_gaps` words it today, and stage the file again. [The integrator writes the files it knows; the tool adds
   callers and pinned files nobody remembers.] Derive the flags as `touches_gaps` does (`new op`, `new tool`,
   PROTOCOL_VERSION); add `viewport/tools/tool.gd` to the new-tool pins (H410).
2. Only on the commit that adds the brief. Later edits by hand stand, so the integrator can remove an added file
   and it stays removed. [Possible by hand, automatic by default.]
3. Leave out what is only a test covering a listed file (as `touches_gaps` does); a probe or spike brief gets its
   `probes/<ID>-<what>/` folder rather than one file (H409).
4. Fail-open: a problem in this step prints one line and never blocks the commit.
5. `job.py board` keeps printing "Touches may be missing" for briefs already on the board (it can stay as it is).

What can fail:
- A brief edited by hand loses its edits. Check: a test in `tools/test_handoff.py` (or the test file that covers
  handoff.py) commits a new brief, removes an added path by hand, commits again, and the path stays gone.
- The hook blocks a commit. Check: a test where `build_touches` raises still commits.

Checks: the two tests above; `python3 tools/job.py test`.

**Response** (2026-12-10, claude-ash-1210-090052 / sonnet-coder, branch claude/h412-touches-by-themselves, a919effb):
`tools/handoff.py fill --staged` (run by `.githooks/pre-commit` on main, before `check --staged`) takes each brief the
commit adds (`git diff --cached -M --diff-filter=A`, Status open or queued), asks `missing_touches` what's missing, and
closes the Touches paragraph with one sentence: "Added when it went on the board: tools/b.py (caller of
tools/a.py:f), ...", then restages the file. The sentence keeps added paths together, so removing them by hand is one
cut. `missing_touches` is now the one place the gap logic lives: `job.py touches_gaps` calls it, so "Touches may be
missing" on the board reads exactly as before. Tests only covering a listed file are left out; a `Kind: spike|probe`
brief (or one naming `probes/<ID>-...`) gets `probes/<ID>-<what>/ (new: its probe folder, probes/README.md)`, <what>
from a listed probe file, else the brief's file name less `-spike`. `viewport/tools/tool.gd` joined the new-tool pins.
Fail-open twice: `fill_staged` catches everything and prints one line; the hook's `|| echo` covers a crash.
Verified: `tools/test_handoff.py` (20 checks) runs the real hook in a scratch repo with a stub `brief_touches`: new
brief filled and committed with the working file matching; a path removed by hand stays gone on the next commit; a
raising `build_touches` still commits with one line; spike folder and tool.gd; off main nothing; a brief with unstaged
edits is left alone. Replayed on H409's brief: adds `probes/H409-thread-preview/`. `touches_gaps` run on today's board.
Changed from the brief: new file tools/test_handoff.py; the brief named it for its two checks (P73).
Changed from the brief: "derive the flags as touches_gaps does"; `new op` / `new tool` now count only in prose, not
when quoted in backticks or as `--new-op`; H412's own brief named both and got 15 op/tool pins, harmless as a
printed hint, wrong once written into the brief.
Behaviour choices: a brief added with unstaged edits is not filled (printed line instead), since staging it would
commit half-written text; G09.
Behaviour choices: "adds" means a new file with rename detection on, so a brief renamed at merge (number_ids
H-new-N -> H412) isn't refilled; a worker's H-new brief therefore isn't filled on merge; C03 (one rule, by hand stays).
Follow-up: tools/README.md could mention `handoff.py fill` in handoff's one line, if the integrator wants it there.
Result: a919effb; quick test passed (tools scope, HANDOFF TESTS 20 passed, INTEGRATE 123 passed); new briefs on main get their missing Touches written in by the pre-commit hook
