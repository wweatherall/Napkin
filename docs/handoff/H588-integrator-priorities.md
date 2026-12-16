### H588 — Suggest three things an idle integrator can do (T374)

Author: cedar | Date: 2026-12-15 | Status: answered | For: medium, gemini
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
Added read-only `priority_lines(root, limit=3)` (plus helpers `_active_board_items`, `_needs_william_or_hand`, `_is_blocked_work`, `_short_desc`, `_id_sort_key`) in `tools/org_todos.py` (`82fba8a`), leaving `integrator_items`, `william_items`, `one_day_items`, and `open_follow_ups` untouched.

- Tiers: (0) `Picked up` Work-list items (`picked up`), (1) concrete risks to saved work (`risk to saved work`), (2) `Open` Work-list items (`open work`) then open follow-ups (`open follow-up`), sorted deterministically by tier, source, parsed ID, ID, and bounded description (72 chars), deduplicated by ID and normalized description.
- Filtering: omits answered handoff reviews, metrics reviews, non-Open/non-Picked-up Work-list statuses (`Parked`, `Done`, `In progress`, `On the board`, etc.), items referenced by active `docs/handoff/` `Item:` lines or `queued`/`on the board`/`blocked` results/text, and items needing William or a hand check across `startup.waiting_rows`, `body`, and `result` (so `T371` is excluded while `T176` with resolved `P103` is not).
- Output on main (`org_todos.priority_lines('.')`):
  - `T271 • Saving edge case: after a crash during an outside-save wait, Keep... (risk to saved work)`
  - `H465 • Design how an eligible earlier save can survive reopening while... (risk to saved work)`
  - `H530 • If the worker crashes between an outside save and recording its... (risk to saved work)`
- Temporary directory check: empty repo returned `[]`; populated repo with picked-up `T101`, blocked `T102`, William-waiting `T103` (`your call:` in body + `waiting on William's drawing` in result), answered handoff `H200`, open `T104`, duplicate follow-ups `H300`, `metrics-review-H301`, and hand-check `H302` returned `T101` (`picked up`), `T104` (`open work`), `H300` (`open follow-up`).
- Result: `python3 tools/job.py test` (`TEST_YOUR_CODE_FAST.sh`) passed on `82fba8a` in 48 s (all 16 tools feature suites passed; viewport skipped, tools-only).

Resolution:
