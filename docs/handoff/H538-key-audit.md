### H538 — Key audit: every key Napkin uses, by tool and state, and a free key for snap cycling

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: small

Kind: research
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-13, on H534's snap-cycling research: "I'm thinking the moving board should be the one that
has its snap point tabbed through. I assume we can be accurate enough with the non-moving boards points. tab may be the
wrong key or over loaded. Let's do a key audit. As far as the mirror we should tab through mirror plane, and then the three
on the board." docs/proposals/snap-alignment-research.md (H534), G03 (SketchUp feel: its own keys where they mean the same).

Touches: docs/proposals/key-audit.md (new), tools/key_audit.py (new)

Request (no app code):
1. `tools/key_audit.py` lists every key binding from the code, not by hand: `keys.gd` shortcuts, each tool's `TOOL.key`,
   `VARIANTS` keys, each tool's `key(e)` and `before_gui` branches, `menus.gd` accelerators, the measurements box's
   `accepts`, the camera's keys, the property panel and profile editor's `handle_key`. One row per key and modifier:
   where it's handled, in which tool and state (idle, mid-gesture, typing), and what it does. It prints a Markdown table,
   so the audit can be rerun when keys change.
2. `docs/proposals/key-audit.md`: that table, then a grid of key × tool (with mid-gesture marked), the keys that mean
   different things in different tools (Tab first), and SketchUp's own key for each Napkin action where there is one.
3. For H534's cycling (the moving board's grab point → inside face → middle plane → outside face; with Mirror: the mirror
   plane, then the board's three), list the candidate keys that are free in Move, Copy and Mirror mid-gesture, with
   what each already means elsewhere and what SketchUp/AutoCAD/SolidWorks/Blender use. Recommend one, with the reason.

Result line: how many bindings, the overloaded keys, and the recommended cycling key.

Response — gemini-cherry-1213-135733, 2026-12-13:
- Branch: `gemini/h538-key-audit` at `8997349d`
- Verified: `python3 tools/key_audit.py --count` (115 bindings parsed from GDScript sources); `python3 tools/job.py test` passed on `8997349d` (15 tools suites in 48 s; viewport skipped, tools-only).
- Added `tools/key_audit.py` (parses `keys.gd`, `menus.gd`, `live_preferences.gd`, `main.gd`, `model_history_panel.gd`, `camera_rig.gd`, `property_panel.gd`, `properties_controller.gd`, `profile_editor.gd`, `tilt_plane.gd`, `tools/tool.gd`, and `viewport/tools/*_tool.gd`, printing a Markdown table).
- Added `docs/proposals/key-audit.md` with the 115-row table, key × tool grid (marking idle vs mid-gesture vs both), overloaded keys (`Tab` first, then `Option/Alt`/`Ctrl`, `Shift`, `Up`, `Delete/Backspace`, `R`/`L`/`A`/`F` variant toggles, Profile Editor `L`/`A`/`C`/`M`/`Z`), SketchUp key comparison (G03), and H534 snap-cycling candidates (`Tab`, `Down`, `` ` ``, `V`, `S`).
- Open questions: none.
Changed from the brief: Touches listed docs/proposals/key-audit.md and tools/key_audit.py; commit hook also updated docs/dependency-map.md; new files added.
Result: 8997349d; tools/TEST_YOUR_CODE_FAST.sh (15 tools suites, 48 s); 115 bindings, overloaded Tab / Option-Alt / Shift / Up / Delete-Backspace / R-L-A-F / Profile-Editor L-A-C-M-Z, recommended cycling key Tab (with Shift+Tab reverse)
