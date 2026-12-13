### H538 — Key audit: every key Napkin uses, by tool and state, and a free key for snap cycling

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: small

Kind: research
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-13, on H534's snap-cycling research (I107 records the behaviour): "I'm thinking the moving board should be the one that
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

Next: the integrator briefs the build of I107 with the key William picks from this audit.

Result line: how many bindings, the overloaded keys, and the recommended cycling key.
