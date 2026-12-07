### H333 — Tell a running worker something

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: claude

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
