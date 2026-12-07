### H348 — One quota reader, with live Codex quota

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T174

References: P78 (the hopper routes by quota), P83 (no job without 15% left), C06. William, 2026-11-28 (one reader)
and 2026-12-07 (the watcher may run agy-usage, codex-usage and claude-usage).

Today: tools/job.py `_quota_left` (~2725) reads Gemini from /Users/Will/Sites/agy-usage-monitor/history.jsonl,
Claude from /Users/Will/Sites/claude-usage/history.jsonl, and Codex by scanning ~/.codex/sessions rollouts, which
often leaves Codex's weekly figure "unknown" (no fresh rollout). comitatus/09_Tools/MEASURE_TOKEN_USE.py
(`load_quota_history` ~491, `_codex_quota_buckets` ~288) reads the same sources its own way for reports. The
codex-usage monitor (/Users/Will/Sites/codex-usage, `codex-usage`) polls Codex live every 30 s into its own
history.jsonl: `{"ts", "buckets": {"codex-5h", "codex-weekly"}, "resets": {...}}`.

Reading path: job.py `_quota_left`, `_last_line`, `quota_low`, `quota` command; MEASURE_TOKEN_USE.py's readers;
the three monitors' history.jsonl formats (one line each).

Touches: tools/quota.py (new), tools/job.py, tools/startup.py if it shows quota, docs/integrator.md.

Request: tools/quota.py with `quota_left(agent, now) -> ({bucket: fraction}, {bucket: resets_at})`, the one reader;
job.py calls it. Codex reads codex-usage's history.jsonl when fresh (same freshness rule as Gemini), else the
rollouts as today. Write it so comitatus/09_Tools/MEASURE_TOKEN_USE.py can import it by path (the integrator makes
that one-line change in comitatus after merge: that repo isn't this branch's). Fail open as today.

Checks: `python3 tools/job.py quota` shows all three with codex-usage running; with its history older than the
freshness limit, Codex falls back to rollouts.

Result line: quota output before and after.

Kind: tooling
