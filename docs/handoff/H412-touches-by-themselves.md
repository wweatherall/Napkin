### H412 — Touches fill themselves in when a brief goes on the board

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: medium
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
