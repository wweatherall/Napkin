### H269 — T222: worker feedback becomes a hopper job, not a to-do

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: medium

Completes: T222

References: T222; P82 (today's batching), P93 (this change); William, 2026-11-30: "make it an automatic job to
summarize the worker feedback and make a recommendation ... I just want to make sure we are improving our process for
everyone, and to do so with as little friction as possible." G15: workflow tools get no tests, use finds their bugs.

Today: `SUBMIT_JOB.py` appends each worker's two answers to `docs/worker-feedback.md`. When 10 or more entries are
unread (`job.py` `_check_feedback_todo`, called from `done`), a to-do for William and the integrator is written to
`comitatus/06_To-dos/` and committed there; `python3 tools/job.py feedback-read` marks every entry read (the queue
state's `feedback_read`) and closes the to-do. Nobody got to them: 40 entries are unread now (H207 onward).

Reading path: `tools/job.py` `_check_feedback_todo`, `_feedback_todo_files`, `feedback_read`, and where `done` calls
the check (~line 2542); how the hopper picks a Ready job (`hopper`, `next_job`) and what makes a handoff entry Ready
(`docs/handoff/<ID>-<slug>.md`, `Status: open`); `tools/number_ids.py` (an H-new-N gets its number on main);
`tools/startup.py` `unread_worker_feedback` and its brief line.

Touches: tools/job.py, tools/startup.py, docs/handoff/ (the generated digest entries). The integrator's guide is the
integrator's to update after the merge (H267 and H268 hold it): say in a `For the integrator:` line what it should say.

Request:
1. At 10 unread entries (and no digest job already open, queued or in progress), instead of the to-do, write a
   digest job: a handoff entry, `For: small`, `Status: open`. Write it from the hopper's poll, on main, numbered with
   `number_ids.py` and committed there (only main's checkout may commit main: the hopper already does for
   `save-settings`, P88), not from a worker's `done`, which runs in its worktree. Its brief, generated from a template in job.py,
   lists the unread entries by their keys and asks the worker to:
   - read them and group them by what they're about (briefs, tools, tests, the gate, the hopper, docs);
   - check each against main as it is now: already fixed, still true, or no longer applies (say which, with the
     commit or file that shows it);
   - write each live one as a recommendation in its response: `For the integrator: <what to change>; <who it helps>;
     <entries it comes from>`, most useful first. A change that is a P22 small fix (nothing William would notice,
     ~30 lines, no protocol or saving) it may make on its own branch and name in its response; anything else stays a
     recommendation;
   - keep its own reading small: the entries and only the files a recommendation names.
   The digest job's Result line says how many entries it read, how many were already fixed, and how many
   recommendations it made.
2. When a digest job merges, its entries are marked read (the keys its brief listed, not ones that arrived since):
   the hopper's poll does it when it sees the job merged in the queue, so integrate.py (H267's) isn't touched.
   `integrate.py` prints its `For the integrator:` lines under "for you now:" already: no change there.
3. Remove the to-do path (`_feedback_todo_files`, the to-do writing) and change `startup.py`'s line to say how many
   are unread and that a digest job is queued at 10. `feedback-read` stays for the integrator's own use.
4. In your branch, write the first digest entry for the 40 entries unread now, with the same template (with an
   `H-new-N` placeholder ID, numbered at merge), so it's on the board when this merges; say so in
   your response. It's fine for that one to be large-ish: 40 entries.

Checks: none (G15); step 4 is the check. Show the generated brief in your response.

Result line: what triggers the job, what its brief asks, and the first digest job's ID.

#### Response (Claude, claude-walnut-1130-235000, 2026-11-30)

Branch claude/h269-feedback-digest-job.

Result: 20654e4; quick test (tools-only) all passed; at 10 unread entries the hopper's poll writes, numbers and commits a `For: small` digest job (group, check each against main, make P22 small fixes, recommend the rest); entries are marked read when it merges; first digest: H-new-1 (42 entries).

What it does:
- `hopper_step` calls `mark_digested_feedback`, then `queue_feedback_digest`, in place of the to-do check.
- A digest job is told apart by its file name, `<ID>-feedback-digest.md`. None is written while one is unmerged.
- The hopper writes only when main's checkout is on main, not mid-merge, with nothing staged and no uncommitted change
  in `docs/agent-handoff.md`, `BOARD.md` or `03_Past_Decisions/`. Otherwise it waits for the next poll, silently.
- The to-do writing and closing are gone; `feedback-read` only marks entries read.

Step 4: `docs/handoff/H-new-1-feedback-digest.md`, 42 entries unread on main now (the brief said 40). It is numbered at
merge. Entries from H266, H267 and this job aren't in it.

Tried once in a throwaway clone: with the first digest open nothing was written; with it removed, one job was written,
numbered and committed; a second call wrote nothing; marking it merged left 0 unread, before and after archiving. Not
tried: the real hopper, or a failed commit.

Changed from the brief:
- Touches in the generated brief is only `docs/worker-feedback.md`, with small fixes' files in scope: a wide Touches would have
  made the digest overlap most other jobs.
- `docs/agent-handoff.md` and `docs/dependency-map.md` regenerated.

For the integrator: after merging, restart the hopper (a running one keeps the old code and would write the to-do again).
For the integrator: delete the two stale `Napkin_FEEDBACK_REVIEW_42_...` to-dos in `comitatus/06_To-dos/`
(waiting_on_William and waiting_on_integrator): nothing closes them now.
For the integrator: guide line for `docs/integrator.md`: "At 10 unread worker feedback entries the hopper queues a
`feedback-digest` job and commits it on main (push it with the next merge); act on its `For the integrator:` lines and
bring William only what changes what he'd notice (P93)."

The generated brief (without its 42 `- entry:` lines):

> **H-new-1** — Worker feedback digest: 42 entries
>
> Author: Claude (H269, from the template in tools/job.py) | Date: 2026-11-30 | Status: open | For: small
>
> References: P93; G15 (workflow tools get no tests: use finds their bugs).
>
> Today: workers answer two questions when they submit; the answers are in docs/worker-feedback.md. Turn the 42
> entries listed below into recommendations, so the process improves for everyone with as little friction as possible.
>
> Reading path: the listed entries in docs/worker-feedback.md (each is a `###` heading equal to its key), then only the
> files a recommendation names. Don't read the other entries.
>
> Touches: docs/worker-feedback.md
>
> A small fix's own files are in scope without asking: name them under `Changed from the brief:` (P73).
>
> Request:
> 1. Read the listed entries and group them by what they're about (briefs, tools, tests, the gate, the hopper, docs).
> 2. Check each point against main as it is now: already fixed, still true, or no longer applies. Say which, with
>    the commit or file that shows it.
> 3. In your response, write each live one as a line `For the integrator: <what to change>; <who it helps>;
>    <entries it comes from>`, most useful first.
> 4. A change that is a P22 small fix (nothing William would notice, ~30 lines, no protocol or saving) you may make
>    on your branch and name in your response. Anything else stays a recommendation.
> 5. Don't mark entries read: the hopper does when this job merges.
>
> Checks: none (G15).
>
> Result line: how many entries you read, how many were already fixed, and how many recommendations you made.
>

