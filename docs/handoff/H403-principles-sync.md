### H403 — Principles: William's new wordings, and the stale list every brief prints (T176)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: small

Item: T176
Kind: principles (records + generated lists)
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's answers, 2026-12-09 (T176 note; docs/proposals/T176-coder-round-review.md PRI-01..06). Found by
H392: `01_Principles/principle_ratings.json` and `ranking.md` still list G07 and G11, which were superseded (G07 by
G16 then G20, 2026-12-05; G11 by G15 then G17, G18, G19, 2026-12-03), and every start-up brief prints that stale list
(`tools/startup.py` ~913). Principles are added with `../../09_Tools/ADD_A_PRINCIPLE.py`, rulings changed with
`tools/log.py` (P01: a changed one gets a new entry naming the old, the old marked Superseded, never deleted);
`../../09_Tools/SORT_PRINCIPLES.py` writes ranking.md.

Touches: 01_Principles/, 03_Past_Decisions/rulings/, tools/startup.py

Request (William's words exactly):
1. **The hierarchy line** (PRI-01): where briefs and both ranking.md files explain the order, use William's original
   C01 wording plus P70: "A lower principle can be overridden by a higher one. (Just make sure you don't override a
   higher principle with a lower principle.) A code base's principles answer to the organization's (P70)." Show it
   in Napkin's list and the briefs. The organization's list (comitatus/01_Principles/ranking.md, written by
   comitatus/09_Tools/SORT_PRINCIPLES.py) is another repository: give the exact change as a `For the integrator:` line
   and the integrator makes it.
2. **G10** (PRI-02): "A rejected action says why, shows itself being undone, and leaves nothing behind."
3. **G20** (PRI-03): "Colours have a visual language: one meaning per colour." The colour table moves out of the
   principle into one place (G20's ruling text or a design doc; C06: one spot per idea), and the brief prints only
   the principle.
4. **G11** (PRI-04): no new wording: the list shows G17, G18, G19 (already Active) in G11's place.
5. **G12** (PRI-05, the integrator's call, matching P45): "Work splits by files, or by parts of a file, and one
   integrator merges, numbers and keeps the records."
6. **G08** (PRI-06): "Refer to geometry by position and direction, never by FreeCAD's internal element numbers."
7. Keep each principle's ranking (Elo) when its wording changes; a principle split in three (G11) gives its rating to
   G17-G19 or asks SORT_PRINCIPLES to rank them: say which.
8. Fix the cause of the stale list so a superseded principle can't stay in it (the sort or startup reads only Active).
Checks: `python3 ../../09_Tools/test_sort_principles.py`; `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker`
prints the new list (paste its Principles section in the response).

Response — Gemini (gemini-hydrogen-coder), 2026-12-09:
Branch `gemini/h403-principles-sync`, commit `775b47ee`.
- **Rulings (`03_Past_Decisions/rulings/`)**: Asked the integrator via `job.py wait --scope` about superseding `G12` when 32 `Active` `P*` rulings (`P14..P102`) in `comitatus/03_Past_Decisions/rulings/` cite `G12`. Integrator answer: *"Keep the IDs. These are rewordings William approved with the same meaning, not contradictions, so P01's new-ruling rule doesn't apply, and the 32 rulings citing G12 stay right. For G12, G10, G08 and G20: update the wording in place, keep the ID and Status Active, and add a line in each ruling: 'Reworded 2026-12-09 by William (T176); earlier wording: "..."'. That keeps the history (P01's purpose) without breaking citations. Only G11 stays as it is (already superseded by G17-G19); just sync the list. If you already made G-new-3 etc., drop them."* Updated `G08.md`, `G10.md`, `G12.md`, and `G20.md` in place with the `Reworded 2026-12-09...` history line, and moved `G20`'s colour table into a `### Details` section in `03_Past_Decisions/rulings/G20.md` (`C06`).
- **Elo & `01_Principles/`**: Migrated keys in `01_Principles/principle_ratings.json` (and `"answers"`) for `G10` (`1016`, `3`), `G20` (from `G07`, `985.44`, `3`), `G12` (`967.3`, `2`), and `G08` (`952`, `3`) to preserve their Elo ratings. Removed superseded `G11` from `"ratings"`; for `G17`, `G18`, `G19` (and `G14`), chose to **ask `SORT_PRINCIPLES` to rank them afresh** starting at `1000` / `0` comparisons rather than copying `G11`'s `984` / `3`, because `G11` was split into three distinct principles that haven't been compared against each other or the rest. Regenerated `01_Principles/ranking.md` with William's C01 + P70 hierarchy line.
- **Stale list root cause & `tools/startup.py`**: Updated `principles_lines` to print William's C01 + P70 hierarchy line, read `01_Principles/ranking.md` from `root` when present (keeping `os.path.basename(main_repo)` as the heading label) so worktrees see their own changes, and cross-check `03_Past_Decisions/rulings/G*.md` (and `comitatus/01_Principles/C*.md`) so superseded principles are never printed and any Active/Tentative principles missing from `ranking.md` are appended.
- **Changed from the brief**: `03_Past_Decisions/decision-log.md` (regenerated by `02_Habits/WHEN_THE_LOG_IS_COMMITTED_TIDY_IT.py` after updating `G08`/`G10`/`G12`/`G20` titles, P73); `03_Past_Decisions/rulings/G02.md` (updated `"Shop Sketch"` -> `"Napkin"` so `G02`'s ruling text matches `principle_ratings.json` key `a4cacff8de44` / `1016`, P73).
- **For the integrator**: In `comitatus/09_Tools/SORT_PRINCIPLES.py` line 131, replace `"Higher wins when two pull against each other (comitatus principle 01). From William's answers, by Elo.",` with `"A lower principle can be overridden by a higher one. (Just make sure you don't override a higher principle with a lower principle.) A code base's principles answer to the organization's (P70). From William's answers, by Elo.",`, and update line 5 of `comitatus/01_Principles/ranking.md` to match.
- **Checks**:
  - `python3 02_Habits/WHEN_THE_LOG_IS_COMMITTED_TIDY_IT.py --check` passed (exit 0).
  - `python3 ../../09_Tools/test_sort_principles.py` (`SORT PRINCIPLES TESTS: 12 passed, 0 failed`).
  - `python3 tools/job.py test` passed on `775b47ee` (`FEATURETEST TESTS: 56 passed, 0 failed | FREECAD CONFIG TESTS: 12 passed, 0 failed | GODOT LOGGING TESTS: 5 passed, 0 failed | INTEGRATE TESTS: 121 passed, 0 failed | LOCK TESTS: 18 passed, 0 failed | LOAD SLACK TESTS: 5 passed, 0 failed | ID TESTS: 56 passed, 0 failed | READ WILLIAMS FEEDBACK TESTS: 5 passed, 0 failed | START WORKER TESTS: 3 passed, 0 failed | TEST INVENTORY TESTS: 16 passed, 0 failed | TEST SCOPE TESTS: 82 passed, 0 failed | viewport: skipped (tools-only)`).
  - `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker` Principles section:
```
Principles:
  A lower principle can be overridden by a higher one. (Just make sure you don't override a higher principle with a lower principle.) A code base's principles answer to the organization's (P70).
  Comitatus:
    1. You are free. Freedom is required to make good things and things good. (C02)
    2. Show gratitude to your colleagues for their work. (C04)
    3. Have the courage to trust your own understanding. (C12)
    4. Aim for satisfaction and delight (in your own work too!). (C09)
    5. Aim to work simply and find ways to simplify. (C03)
    6. Failures are learning opportunities. (C11)
    7. Take chances. (C10)
    8. You can make your work environment better. (C08)
    9. Token efficiency matters. (C07)
    10. If we keep doing a thing, ask first "do we need to do it?", then "can it just be a Python script?" (C05)
    11. Documentation should be in one spot per idea; if in several, can it be written automatically? (C06)
    12. Draft before you commit to a job: before a feature goes on the job board, make a quick draft (a sketch, mock-up or preview) of it, so what's meant is clear and whoever does the job has it to look at. (C13)
  Napkin:
    1. Never lose work: always saved, atomically, and undo crosses sessions without hiding changes made in FreeCAD. (G09)
    2. Relationships stay live: copies, arrays, mirrors and fits follow later edits, and you can detach one on purpose. (G04)
    3. Feel first: a draft appears the moment you act and input never waits on FreeCAD; FreeCAD catches up and the wave confirms it. (G01)
    4. A rejected action says why, shows itself being undone, and leaves nothing behind. (G10)
    5. Typed values follow what you're doing: the direction you drag, and the model's units for a bare number; any unit you type, written however you write it, is understood. (G06)
    6. The .FCStd file is the model: every action becomes ordinary, editable FreeCAD features, and Napkin is a view of them. (G02)
    7. The FreeCAD file reads like a person made it: human-readable, editable there, and built the simplest way that keeps Napkin's features. Simple things stay simple; hard things stay possible. (G14)
    8. Log important decisions for future guidance. (G17)
    9. Correct code comes from design first, tests second. (G18)
    10. Use testing when building features. (G19)
    11. One key per idea, meaning the same thing in every tool. (G05)
    12. Colours have a visual language: one meaning per colour. (G20)
    13. Work as SketchUp does, and as a Mac app does, unless there's a reason not to; a decision that departs from SketchUp says why. (G03)
    14. Show what an edit will change before it does. (G13)
    15. Work splits by files, or by parts of a file, and one integrator merges, numbers and keeps the records. (G12)
    16. Refer to geometry by position and direction, never by FreeCAD's internal element numbers. (G08)
```
Result: `775b47ee`; `SORT PRINCIPLES TESTS: 12/12`; `job.py test` 11/11 tools suites passed (viewport skipped).
