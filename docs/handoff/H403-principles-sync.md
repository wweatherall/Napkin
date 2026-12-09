### H403 — Principles: William's new wordings, and the stale list every brief prints (T176)

Author: Claude (integrator) | Date: 2026-12-09 | Status: queued (after H402) | For: small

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
