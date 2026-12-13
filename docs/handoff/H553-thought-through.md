### H553 — Probe: which design changes came from work not thought through, per model (T361)

Author: Claude (integrator) | Date: 2026-12-13 | Status: queued (after H552) | For: large

Item: T361
Completes: T361
Kind: investigation
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-13: "me changing the design is sometimes caused by the coder not thinking it through.
When something is implemented in a sloppy way it could count as me implementing a design change. ... I want to see if
the little guys have a higher rate of that as well; so far it has looked like sol is the one to put on large jobs and
hydrogen and sonnet for the rest, but I feel like they may miss certain things that neon and opus would catch."
H550 (`probes/H550-correction-causes/pairs.csv`) counted 27 `william` changes as his design, not a fault. H552 traces
the origins of its inherited/nearby faults; this job is the other half. Builds on H550's folder; run after H552.

Touches: probes/H550-correction-causes/build_tables.py, docs/proposals/T361-thought-through.md

Request:
1. **Sources.** (a) H550's 27 `william` pairs; (b) every one of William's feedback bundles
   (`tools/READ_WILLIAMS_FEEDBACK.py --no-mark`, about 80; each note in a bundle is one item); (c) Work list items and
   rulings whose text quotes William reacting to something built (`python3 tools/log.py show <ID>`).
2. **Attribute** each item to the job that built what he was reacting to (the code under the screenshot, replay or
   named tool at that date: `git log` on the files, the handoff archive), with its model and `For:` size. Items about
   nothing built yet (a new idea from nowhere) are `new idea` and left out of the rates.
3. **Judge** each attributed item: `not thought through` if a careful implementer, given that job's brief and what
   was on main then (the principles G01-G20 and the decision log, especially G03 "work as SketchUp does, and as a Mac
   app does"), should have done it the way William then asked, without being told: an obvious case left out, a rough
   edge left in, a default no user would want, a tool that ignores how its neighbours behave. `real design change` if
   the brief and principles left it genuinely open. `unclear` otherwise. One line of evidence each, quoting the brief
   and William.
4. **Rates** per model and per size: `not thought through` per job and per 1,000 added lines, beside H550's coder and
   brief rates, so the total "cost of the coder" shows per model. Show the sample size and say plainly where it's too
   small to separate models (Neon has 16 code jobs, Opus 25). William, 2026-12-13: "I can handle some variation in the data; 16 and 25 will give me an idea if it is like a qualitative difference": say the per-model picture plainly, with the sample size stated once.
5. **What the small models miss:** group the `not thought through` items by kind (edge cases, consistency with other
   tools, feel/defaults, cleanup, Mac conventions...) and say per model which kinds it misses.
6. **Bake-off plan** (don't run it): pick 4-6 past briefs whose result drew a `not thought through` reaction, built
   by Hydrogen or Sonnet, and say how to re-run each from its parent commit on Neon, Opus, Sol and the original model
   in throwaway worktrees, and how to score whether each would have caught it. That is the only direct test of
   William's question; the counts above only suggest.
7. Mark items you judge where the job was coded by your own family; William spot-checks 15 of those and 15 others,
   listed with links. Add the columns to `pairs.csv` and a new `feedback_items.csv`; update
   `docs/proposals/T361-thought-through.md` (replace the draft). No change to `tools/hopper_settings.toml`.

Read-only on `.git/`, `docs/metrics/` and William's feedback bundles.

Checks: `python3 probes/H550-correction-causes/build_tables.py` reruns; `tools/TEST_YOUR_CODE_FAST.sh`.

Response —

Resolution:
