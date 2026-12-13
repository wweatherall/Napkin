### H532 — The hopper resumes a job its worker left at a usage limit, once the quota is back

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: small

Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-12 19:04: "Can you check in on codex. He seems stuck". H519's Codex worker hit its 5-hour
limit at 15:18 ("You've hit your usage limit... try again at 6:28 PM") and sat at its prompt; the quota came back at
18:28 and nothing resumed it until the integrator ran `RELAUNCH_A_STALLED_JOB.py` at 19:04. Meanwhile every other job
waited behind its overlaps. Fix in the tool, not the agents (comitatus memory); P79 (stalled jobs).

Touches: tools/job.py, tools/RELAUNCH_A_STALLED_JOB.py, tools/INTEGRATOR_TICK.py, tools/test_integrate.py, docs/integrator.md

Request:
1. When a job goes stale (`stale()`) while its agent's 5-hour or weekly quota is at or under its floor (the quota reading
   the hopper already makes), mark it "waiting for quota" with that quota's reset time, instead of only reporting it stale
   to the integrator. The board and the tick say "H519: waiting for Codex's quota (back 18:28)".
2. At the first hopper poll after that reset where the agent is above its floors again, the hopper resumes the job itself,
   as `RELAUNCH_A_STALLED_JOB.py` does (same session, `codex resume` / `claude --resume`), and notes it in the digest.
3. A job stale with quota left stays the integrator's, as now.
4. Checks in tools/test_integrate.py: stale with quota under a floor waits and resumes after the reset; stale with quota
   left is reported, not resumed.

Result line: H519's case replayed in the test: waits at 15:18, resumes at the first poll after 18:28.
