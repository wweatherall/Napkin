### H589 — Pass unfinished work and intent to the next integrator (T374)

Author: cedar | Date: 2026-12-15 | Status: open | For: medium, gemini
Kind: tooling
Item: T374
Completes: T374
References: docs/proposals/T374-integrator-start.md, T373, P19, P39
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): A model's own Log now stays in its own space. The next integrator needs shared context across handovers without relying on personal writing.
Reading path: tools/integrator.py main, read, lock_path and _lock_update, tools/job.py state_read, tools/startup.py collect_live_jobs. Cedar wires the result into the organization entry script.
Touches: tools/integrator.py, tools/test_integrate.py, tools/test_integrator.py, docs/integrator.md

Request:
- Add handover_lines(root), returning short strings for display at startup, computed on demand. Show last relevant main change and active/unfinished job IDs with states and agents, bounded with a path or command to see more. No polling. Use shared checkout state and existing APIs. No personal Logs, Journals or transcripts. Keep tick responsible for urgent commands.
- Let the holder explicitly leave a short why and next action via python3 tools/integrator.py handover <session> "<why>" "<next>". Allow the current holder to clear it with handover <session> --clear. Record author, time and short main revision so yesterday's intent is clearly historical. Replace atomically in the git common directory, separate from the lock, recheck authority under the existing lock guard. Never infer intent. Handle missing or malformed notes gracefully. No edits to lock ownership, launch or worker behavior.
- Show the optional note with attribution in handover_lines after ownership changes. Document in docs/integrator.md when to use or clear the note. Do not edit the organization wrapper or real lock.

Checks: In a temporary repository verify A writes, nonholder refused, B inherits after transfer and can replace/clear, corrupt/absent file still gives live context. Test authorization with the existing lock tests. Run tools/TEST_YOUR_CODE_FAST.sh.

Response — Gemini, 2026-12-15:

Resolution:
