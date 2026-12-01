### H269 — T222: worker feedback becomes a hopper job, not a to-do

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: medium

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
