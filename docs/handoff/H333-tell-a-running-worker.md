### H333 — Tell a running worker something

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: claude

Item: T262

References: P16, P97 (an open integrator is woken in its window), the hopper's `wake_open_integrator` (tools/job.py),
which already types into a Terminal tab found by tty.

Today: ANSWER_A_WORKERS_QUESTION.py delivers only to a worker waiting on a question; while a job is in progress it
refuses. On 2026-12-06 the integrator had to correct Gemini mid-job on H317 (ruling A56) and did it by hand: an
AppleScript `do script ... in t` into Terminal tab ttys020, found by matching the agent's tty with ps.

Touches: a new tools/TELL_A_RUNNING_WORKER.py, tools/job.py (reuse the window-typing helper), docs/integrator.md,
AGENTS.md / GEMINI.md / the worker brief if workers need to know such messages can arrive.

Request: `python3 tools/TELL_A_RUNNING_WORKER.py <job ID> "<message>" --as <integrator>`: finds the job's agent
process (its session name or worktree), its Terminal tab, and types the message as a new turn, for Claude, Codex and
Gemini alike (each one's way of taking typed input while busy: Claude queues it, check the others). The message is
also appended to the job's brief under a "Messages" line so it isn't lost if typing fails, and the tool says which.
Integrator only (lock holder).

Checks: one real message to a running worker of each agent kind, described in the response.

Result line: which agents took a typed message mid-turn, and how.

Kind: feature

## Response

Added `python3 tools/TELL_A_RUNNING_WORKER.py H0NN "<msg>" --as <session>` (`job.py tell`, tools/job.py `tell_worker`).
Lock holder / live watcher only. It finds the tty from the job's recorded window (checked still live), else a process
naming the worktree or session; types the message via the shared `type_into_terminal` (now also used by
`wake_open_integrator`); adds a `Messages:` line before `Kind:` in the brief in the worker's worktree (uncommitted);
records it in the queue (`messages`, a `told` event). It prints which of the three worked. AGENTS.md (read by Codex and,
via GEMINI.md, Gemini), docs/integrator.md and tools/README.md updated.
Checks: fake typer/queue run (refusal for a non-holder, typing, brief lines in order, typing failure still keeps the
brief + queue). Real typing: Claude only. I typed a line into my own window mid-turn: Claude queued it and showed it
with the next tool result, and I answered it. Codex and Gemini were NOT tried: H318 (Codex) is waiting on William and
H330/H331 (Gemini) are done, so no safe live target; the integrator should try one when one runs.
Result: Claude takes typed input mid-turn (queued, delivered with the next tool result); Codex and Gemini unverified.
