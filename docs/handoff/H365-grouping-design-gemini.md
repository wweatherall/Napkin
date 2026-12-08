### H365 — Design contest, Gemini's entry: grouping boards from the toolbar

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: gemini

Item: T301

References: William, 2026-12-07: "I don't even think we have groups yet. Or I don't know how to get them, nor
components really." / "We'll need a button. Same deal as before. Make a design contest." This is one of three
independent entries (Claude: H364, Gemini: H365, ChatGPT through William in chat). **Don't read the other entry's
branch or files**; William compares them. I97 (variants behind a toolbar down arrow), I99 (a cut in an assembly stays
on its board, tentative), I100 (a Union of boards that don't touch makes a Component), A52, A53, A58, G03 (SketchUp's
feel), G07 (one meaning per colour), I85 (blue selected, teal linked).

Today (read from the code):
- Assembly group: Edit > Make assembly (Cmd+G) and Ungroup (Shift+Cmd+G) (viewport/menus.gd ~52-53, keys.gd ~32);
  op `make_assembly` (worker/assembly.py ~233; an App::DocumentObjectGroup, SSRole assembly) and `ungroup` (~270).
  Moving an assembly moves its members; a cut stays on one board (I99).
- "Component" means two different things in Napkin today:
  (a) op `make_component` (worker/move.py ~81, docs/protocol.md ~292: one body becomes a shared definition plus a
      linked instance; copies follow it, SketchUp's component);
  (b) an App::Part of several Bodies acting as one piece (A53: an Option-pull makes one; I100: a Union of boards that
      don't touch makes one; A58: a cut goes through the whole component). Neither has a button.
- Entering a group or row is a double-click (select_tool.gd); the toolbar has tool segments, variant arrows (H354),
  Solid (H355), Undo/Redo, the drawing button, and right-hand toggles (viewport/ui.gd).

Reading path: viewport/ui.gd toolbar build; menus.gd Edit menu; select_tool.gd header; worker/assembly.py and
move.py `op_make_component` headers; rulings A53, A58, I99, I100 (python3 tools/log.py show <ID>).

Touches: docs/proposals/T301-grouping-gemini.md (new), docs/proposals/T301-grouping-gemini.svg (new),
docs/handoff/H365-grouping-design-gemini.md.

Request (design only, no app code):
1. Propose how a woodworker groups boards from the toolbar: the button(s) (one with a down arrow, or separate), what
   each makes, their names (is (a) or (b) the "component"? say which and what the other is called, so each word has
   one meaning), what's greyed when, keys, and how Ungroup / Explode / Make unique sit beside them.
2. How you see what you're in: the selection's outline and colour for an assembly vs a component (G07, I85), the
   breadcrumb or label when you've entered one, and what a double-click does.
3. A mock-up .svg: the toolbar with your button(s) and a menu open, and the model view showing an assembly and a
   component selected. Keep it to one page.
4. Questions for William, at most three, each with your recommendation.
5. Stop and ask William (job.py wait "<question>" naming your proposal file). Do not build.

Result line: your proposal's path and its one-line pitch.

Kind: research

Result: docs/proposals/T301-grouping-gemini.md — One Group ▾ button beside Solid ▾ with Assembly (⌘G, loose group) and Component (⌥⌘G, linked/cut-together part), distinguished in the view by dashed vs solid blue bounds and teal siblings.

### Gemini response (2026-12-07)

Wrote the grouping design proposal in [T301-grouping-gemini.md](docs/proposals/T301-grouping-gemini.md) and its one-page toolbar + viewport mock-up in [T301-grouping-gemini.svg](docs/proposals/T301-grouping-gemini.svg).

William's `job.py wait` answer:
> 1. Yes 2 concepts (compinent should behave like a single object; group should be for conveniently copying and moving) 2. Last picked; default component 3. Yes

Updated [T301-grouping-gemini.md](docs/proposals/T301-grouping-gemini.md) to set **Make Component** as the default button face and record all three answers. No app code touched (`Kind: research`).

Branch: `gemini/h365-grouping-design-gemini` | Commit: `7f974601` | Tests: none (Kind: research, docs only).
