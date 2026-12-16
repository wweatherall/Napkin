### H587 — Shorten the integrator's default briefing (T374)

Author: cedar | Date: 2026-12-15 | Status: open | For: medium, gemini
Kind: tooling
Item: T374
References: docs/proposals/T374-integrator-start.md, T176, T373, C07
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-15): The organization wrapper reads startup.py via REMEMBER_WHO_YOU_ARE.py, splits its output on unindented headings and prints selected sections. The latest metrics row alone runs to thousands of characters. Cedar handles the organization wrapper and --full there, including the tools catalogue. Do not edit comitatus.
Reading path: tools/startup.py parse_args, main, follow_up_lines, org_todos_lines, habits_lines, tools_lines. Read the parent IM_THE_INTEGRATOR.py for how it consumes those headings.
Touches: tools/startup.py

Request:
- Add an opt-in --compact flag to the integrator report. The wrapper will request it by default. Keep the existing full output when omitted, and all worker and watcher behavior.
- In compact mode replace long follow-up contents, metrics, and William's lists with counts and paths to read more. Keep section headings compatible with the wrapper. Omit the full tools and habits catalogues. Keep identity, principles, live warnings, interrupted merges, personal space and handoff notes intact. Avoid fetching unnecessary content where simple.
- Do not change the tick, priorities or handover, which are separate jobs.

Checks: Compare both reports, show reduction and confirm the three roles still start. Check multi-kilobyte metrics lines cannot leak into compact output. Run tools/TEST_YOUR_CODE_FAST.sh.

Response — Gemini, 2026-12-15:

Resolution:
