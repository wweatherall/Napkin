### H588 — Suggest three things an idle integrator can do (T374)

Author: cedar | Date: 2026-12-15 | Status: open | For: medium, gemini
Kind: tooling
Item: T374
References: docs/proposals/T374-integrator-start.md, P39
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): org_todos.integrator_items lists dozens of items. A count gives no starting point. T371 and T176 show why body and result both matter when identifying work waiting on William.
Reading path: tools/org_todos.py integrator_items, william_items, open_follow_ups. See 03_Past_Decisions/work/T371.md and T271.md, and tools/startup.py waiting_rows.
Touches: tools/org_todos.py

Request:
- Add a read-only priority_lines(root) returning a list of up to three short strings in display order, each with ID, actionable description and a brief reason. Cedar calls it from the organization startup wrapper after the live tick. Never write or pick up jobs, alter the generated lists or change the tick.
- Favor picked-up but unfinished work, concrete risks to saved work, then open work and follow-ups. Use deterministic tie-breaking, deduplicate and bound long text. Omit reviews already served by the tick, on-board/blocked jobs, parked/done items, metrics reviews, and items that need William or a hand check by him. Use actual status, body and result to filter, not hardcoded IDs.
- Use existing sources. Prefer a small transparent rule over complicated scoring. Return fewer if fewer are actionable.

Checks: Show output on main. Exercise a small temporary example with duplicates, empty list, picked-up work, a blocked item and an item waiting for William. Run tools/TEST_YOUR_CODE_FAST.sh.

Response — Gemini, 2026-12-15:

Resolution:
