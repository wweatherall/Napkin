### H332 — A resumed Claude worker can sit idle

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: claude

Item: T261

References: P16, P19, P96. Our workflow tools get no tests (use finds their bugs): check by a real resume.

Today: after William's Mac shut down (2026-12-06 ~19:00), RELAUNCH_A_STALLED_JOB.py resumed H327's Claude session
(`claude --resume ...` from `find_resume_command`, tools/job.py ~1303, launched by `_default_resume_launch` ~2219).
The window opened, the conversation loaded, and the session never took a turn: no tool call, no reply. The integrator
closed it and ran `job.py done --job H327` by hand. H317's Gemini resume in the same relaunch worked.

Reading path: tools/job.py `find_resume_command`, `_default_resume_launch`, the relaunch path (~2367);
tools/RELAUNCH_A_STALLED_JOB.py; how a fresh launch hands its first prompt to `claude` versus how a resume does.
H327's transcript under ~/.claude/projects (find it by its session name) shows what the resumed session received.

Touches: tools/job.py, tools/RELAUNCH_A_STALLED_JOB.py, docs/integrator.md (the relaunch paragraph).

Request: find why the resumed session waited, and make a resume always start working: it gets a first message
(the return notes, or "you were interrupted: carry on from your last step"), the way a fresh launch gets its brief.
If a resumed session hasn't made a tool call within a few minutes, the hopper says so (or relaunches fresh on the
same branch) rather than leaving it idle.

Checks: commit the probe you use to reproduce it under probes/H332-resume/ (P96); describe one real resume of a
returned Claude job that started working on its own.

Result line: the cause and what a resume sends now.

Kind: bug

## Response

Cause: `launch.resume_command` built `claude --resume SID --add-dir WT "<prompt>"`. `--add-dir` takes a list, so the
prompt was read as a second folder and the session opened with no first message (H327's prompt file appears in no
transcript). Checked with real `claude -p`: prompt after `--add-dir` errors "read as a value of --add-dir"; before it, works.
Fix: the prompt goes before `--add-dir` (tools/launch.py). Probe: probes/H332-resume/ (README + check.py).
Not done: the idle-after-resume watch (relaunch_idle only covers launches not yet taken; a relaunched in-progress job is
not watched) and no live resume of a returned job was run: the order was verified with `claude -p` and the built command.

Result: the cause was `--add-dir` swallowing the resume prompt; a resume now sends the return notes (or the stalled prompt) as the first message, placed before `--add-dir`.
