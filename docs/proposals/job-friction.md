# What slows our jobs down, from the records (T214, H263)

2026-11-30, Claude. Records cover H001–H261, but each source starts at a different date; each section says how far
it reaches. Counts are jobs unless said otherwise.

## The short answer

Jobs are rarely sent back (11 of about 257). The friction is smaller and more constant: briefs that list too few
files, one shared file that conflicts in most conflicting merges, and queueing behind shared files.

| Rank | Friction | Jobs affected | Smallest fix | In the architecture plan? |
|---|---|---|---|---|
| 1 | The brief's Touches missed a file the job had to change | 100 of 208 (48%) | Build Touches with the tools we have: callers and covering tests added to the brief | Partly |
| 2 | `docs/agent-handoff.md` conflicts at merge | 85 (92 merges); 15 settled by hand | Stop committing its generated lists | No |
| 3 | Queued behind another job's files | 65 queued behind a shared file; median 1.3 h | Nothing new while Pace is one at a time; shrink `main.gd` | Yes (steps 1, 5–7) |
| 4 | A test failed for a reason unrelated to the change | about 23 | `gate.sh` records each verdict and failing check, and reruns a failed check alone once | No |
| 5 | Returned after review | 11 (13 returns) | A brief for a new check or tool asks the worker to show it failing on a broken case | No |

These are ranked by jobs affected, which is not the same as time lost. Most of friction 2 costs nothing, because
`integrate.py` settles it.

## 1. Returns

Sources: usage ledger (11 `return` events, from H122 on), integrator Log, worker feedback, integrator transcripts
(the H093 notes). Returns before the ledger are only those found that way, so this is a lower bound. A reassignment
because an agent ran out of quota is not counted as a return, though `docs/metrics/jobs.jsonl` counts it as one
(H240, H242, H245).

| Reason | Jobs (returns) | Files |
|---|---|---|
| Review found behaviour wrong | H093 (2), H201 | `document.gd`, `main.gd`, `session.py`, `serve.py`, `plane_fit.py`, `push_tool.gd` |
| Review found a check or tool that could not catch what it was for | H174, H184, H214, H215, H227 | `dependency_map.py`, `field_audit.py`, `model.py`, `test_inventory.py`, `line_trace.py`, `job.py`, `reading_cost.py` |
| Gate failed, or a stale expectation (read from the commits after the return) | H129, H138 (2) | `rect_tool.gd`, `presenter.gd`, `units.gd`, `measure_box.gd` |
| William added to the request | H203 | `hopper_picture.py` |
| Not recorded | H128 | `regions.gd`, `line.py`, `push.py` |

- The largest group is checks and tools that looked fine and had a blind spot. In H214 the integrator's note says one
  of the two blind spots was the brief's fault.
- Reviews are worth their cost here: every return note recovered gave a concrete reproduction or reason, and the four
  workers who left feedback after resubmitting a return (H201, H214, H215, H227) called it clear.
- Not a return, but the same kind of delay: five jobs changed hands because the agent ran out of quota mid-job (H240,
  H242, H245, H260, H261), all on 2026-11-30.

## 2. Merge conflicts

Method: every two-parent merge commit replayed with `git merge-tree --write-tree` (356 merges, 103 conflicted).
Rebases and conflicts avoided by ordering leave no trace.

| File | Conflicting merges | Settled by hand | Who collided (hand-settled) |
|---|---|---|---|
| `docs/agent-handoff.md` | 92 | 15 | H041, H056, H063, H075, H093, H111, H152, H153, H155, H177, H201, H203, H211, H243, H256 |
| `docs/decision-log.md` (old layout) | 11 | 2 | H083 with H052/H085–H087; H056 with H046/H049/H051/H057 |
| `ARCHITECTURE.md` | 3 | 3 | H041/H042+H044; H213/H215–H218 |
| `docs/follow-ups.md` | 3 | 3 | H075/H073; H091/H078+H087; H205 |
| `docs/protocol.md` | 3 | 3 | H041/H042; H167 |
| `docs/dependency-map.md` | 2 | 2 | H213/H215–H218; H256/H252 |
| `viewport/main.gd` | 2 | 2 | H041/H042; an early redo merge |

- In 74 of the 103, `docs/agent-handoff.md` was the only conflict.
- It still happens: 25 merges that included it are dated 2026-11-28 or later, after Pace became one at a time. The
  conflict is in lists that `handoff.py tidy` generates from `docs/handoff/`, which `BOARD.md`'s table also shows.
- Real code conflicts are rare and mostly old: of 28 merges needing a hand, 21 involved another file, and the large
  ones are from the first two days (H041's registry migration) or two close pairs (H208/H211, H240/H243).

## 3. Waiting

Source: `Status: queued (after …)` lines in the history of `docs/handoff/` (76 jobs, 73 with a readable Touches) and
take times from the usage ledger.

- 65 of the 73 shared at least one file with a job they were queued after.
- From the queued brief to the take: median 1.3 h over 56 jobs; 22 waited more than 2 h. The sum (283 h) is not time
  lost: it includes nights, and other jobs ran meanwhile.
- Overlap refusals at claim time are not recorded anywhere, so they are not counted.

| File shared with the blocker | Jobs | Median wait (h) |
|---|---|---|
| `viewport/main.gd` | 22 | 1.4 |
| `docs/protocol.md` | 17 | 0.2 |
| `ARCHITECTURE.md` (before H064 made it the integrator's) | 11 | 0.3 |
| `worker/serve.py` | 10 | 1.0 |
| `tools/job.py`, `tools/test_job.py` | 9 each | 0.9 |
| `worker/push.py` | 7 | 16.6 (overnight chains) |

Since 2026-11-27 the hopper runs one job at a time (H185, P75), so a file queue now rarely delays anything that the
pace would not. It will matter again if Pace goes back to all at once.

## 4. Gates that failed for unrelated reasons

Gate failures are not recorded. These come from responses, follow-ups and briefs, so only failures someone wrote
down are here.

| What failed | Jobs that hit it | State |
|---|---|---|
| A second click missed or misread (`[rect]`, `[circle]` quick checks) | H021, H022, H096, H109, H230 | Still live (H230, 2026-11-29) |
| `test_startup.py` 10 s timeout under load | H065, H066, H070, H071 | Fixed (H069, H074) |
| Godot crashes at start (sandbox, or signal 11) | H006, H028, H036, H039, H228 | Retried once (H039); sandbox cause found (H228) |
| Worker takeover check | H039, H042, H043 | Not seen since H045 |
| Outside-save `unsaved: False` | H066, H071 | Fixed (H069) |
| Other one-offs (`[move]`, `[selection]`, `rect_amend` crash, suite differences, viewport gestures) | H036, H038, H083, H127, H144, H154, H235 | Unexplained |
| Whole run too slow (load average 348, 120 s timeout) | H176 | Pace one at a time (P75) |

- Saved Claude and Codex transcripts still hold 55 distinct gate verdicts: 41 passed, 14 failed. Most failures name
  the job's own feature tests, so 14 is not the flake count. Gemini's runs and expired transcripts are missing.
- Fix: have `gate.sh` append `{commit, verdict, failing checks, load average}` to a file in `.git/`. A check that
  fails and then passes on the same commit is then a flake by definition. Two earlier feedback entries ask for
  close to this (H242: write the verdict into the log folder).

## 5. Reading before the first edit

Source: `tools/reading_cost.py` rerun today into scratch (the committed `tests/reading_cost.json` stops at H215);
171 jobs have a measured first edit. Tokens are cumulative, cached input included.

| Agent | Jobs | Median tokens before the first edit | Median share of the job's tokens |
|---|---|---|---|
| Claude | 15 | 540k | 31% |
| Gemini | 97 | 445k | 19% |
| Codex | 56 | 357k | 9% |

| Read during the job | Jobs (of 171) |
|---|---|
| `BOARD.md` | 125 |
| `CLAUDE.md` | 82 |
| `docs/agent-handoff.md` | 71 |
| `viewport/CLAUDE.md` / `worker/CLAUDE.md` / `viewport/tools/CLAUDE.md` | 40 / 31 / 21 |
| `docs/integrator.md` (a worker needs none of it unless the job is about it) | 27 |
| `tools/job.py` (3,150 lines) | 94 |
| `tools/gate.sh`, `tools/quicktest.sh`, `tools/featuretest.sh` | 61 / 56 / 44 |
| `viewport/main.gd` | 51 |

- These are reads over the whole job; the tool does not say which came before the first edit.
- The test runners are read far more often than they are changed. That suggests workers read them to learn how to run
  a test or read its result. This is an inference; I did not check what each reader was after.
- 122 of 165 briefs in the ledger have a reading path. The median brief is 497 words.

## 6. "Changed from the brief"

Touches misses come from `docs/metrics/jobs.jsonl` (`touches_missed`, 208 jobs with a predicted list). Reasons come
from the 70 jobs whose archived responses have a non-empty `Changed from the brief:` line, sorted by keyword, so a
job can be in several rows and the counts are approximate.

| Reason | Jobs |
|---|---|
| A test, fixture or registry pinned the old behaviour (op registry, protocol version, capability allowlist) | 40 |
| Another caller or module had to change with it | 34 |
| The commit hook regenerated a map | 23 |
| Scope asked for and approved | 19 |

- Of the 100 jobs with a miss: 51 missed a test file, 44 a code file, 27 a generated map. 50 missed only tests,
  maps and records.
- Most often missed: `worker/test_serve.py` (9; H198, H199, H200 and H232 name its
  protocol-version assertion), `tool_context.gd` and its test (7 each), `serve.py` (7), `main.gd` and `tests/harness.gd` (6 each),
  `99_op_registry.py` (5).
- P73 already lets a worker make these without asking, so the cost now is less in questions than in the overlap
  check: a file missing from Touches is invisible to it.

## The five, with their fixes

**1. Touches too short (100 jobs).** When a job is written, add to Touches: the callers
`dependency_map.py touches <file:function>` finds, and the tests `tests/test_coverage.json` ties to those files.
Say once in `BOARD.md` that generated maps are always in scope. Then compare `touches_recall` in the job metrics
before and after. The coverage file must be fresh for this to work. *Architecture plan:* partly. Steps 6–7 remove
the `main.gd` forwarders, so fewer changes spread through it. D5 (`refers`/`makes` in the op contracts) removes one
pair of lists that must change together.

**2. The handoff file (85 jobs).** Remove "Open exchanges" and "Archived" from `docs/agent-handoff.md`, or generate
them into an untracked file. `BOARD.md` already lists open jobs and `handoff-archive.md` the finished ones. What is
left is rules that rarely change, which would also let workers skip reading it (71 jobs did read it). *Architecture
plan:* no, it is about the app.

**3. Queueing on shared files (65 jobs).** No process change while Pace is one at a time. The lasting fix is
smaller shared files. *Architecture plan:* yes, steps 1, 5, 6 and 7 aim at `main.gd` (changed by 59 of the 133 app
jobs in the metrics; 13 of 39 since H190). Codex's review would drop step 3 and take test changes with their owners
rather than in one sweep. `serve.py` (41 of 133) is left alone by both beyond a low-priority note; `docs/protocol.md`
(26) is not addressed.

**4. Unrelated gate failures (about 23 jobs).** Record verdicts as in section 4, rerun a failed quick check alone
once and report it as "flaked" rather than passing or failing silently, and fix the second-click check, which has
five sightings. A rerun can hide a real race, so every flake it reports should be written to follow-ups.
*Architecture plan:* no.

**5. Returns (11 jobs).** For a job whose product is a check or a tool, the brief's Checks section asks for one
planted failure that the new thing catches. That targets the five jobs in the second row of section 1.
*Architecture plan:* no.

## Records we lack

Each of these made a number above a lower bound or a guess:

- Gate verdicts and failing checks (section 4).
- Return reasons: the queue keeps `notes` only while the job is live; add them to the ledger's `return` event.
- Overlap refusals at claim time (section 3).
- `tests/reading_cost.json` is only as new as its last manual run.
