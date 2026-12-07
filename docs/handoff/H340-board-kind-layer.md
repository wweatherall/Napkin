### H340 — One board-kind layer in the worker

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H336, H337) | For: large

Completes: T267 | Builds on: H336, H337

References: A54 (Bodies), A55-A58 (rows, outside stacks, cuts through components), I95 and H311 (solid tools), H330
(a row station read as the whole row: the kind of bug this removes), H308 (had to teach export, plane fit and
visibility the new stack one by one), G02, G18 (design first). William, 2026-12-07: "do all three".

Today: a board can be a plain PartDesign Body, a Link to a component (App::Part of Bodies), a station of a
LinearPattern row, a station of a Draft Ortho or Point row, a mirror, or a station with outside features stacked on
it (A57/A58). Each module decides which with its own checks: `is_pd_body`, `TypeId in ("App::Part",
"PartDesign::Body")`, `is_linear_row`, `is_mirror`, `is_instance`, about 110 uses outside tests (move 37, assembly 21,
model 19, push 8, object_properties 7, solid_tools 5, visibility 4, export 3, session 3, mirror 2, ...). worker/model.py
already has partial adapters: `ArrayMember` (~122), `ArrayAssembly` (~219), `world_shape` (~777), `definition`
(~812), `_array_member_shape` (~750), `_single_board_tip` (~742). After H336 the legacy App::Part board kind is gone;
after H337 the row code is in worker/rows.py.

Reading path: worker/CLAUDE.md's board-kind table (H338) or model-structure bullets; worker/model.py the adapters
above; then each module's checks (`grep -n "is_pd_body\|is_linear_row\|is_mirror(\|is_instance(" worker/*.py`),
starting with session.py's export entry, push.py's outside/inside branch, solid_tools.py, plane_fit.py.

Touches: worker/model.py, worker/board_kinds.py (new), worker/move.py, worker/rows.py (new, from H337), worker/push.py,
worker/plane_fit.py, worker/assembly.py, worker/object_properties.py, worker/solid_tools.py, worker/visibility.py,
worker/export.py, worker/session.py, worker/mirror.py, worker/fillet.py, worker/paint.py, worker/naming.py, worker
tests, worker/CLAUDE.md.

Request:
1. Design first (G18), then stop and ask the integrator (job.py ask) with the design in the brief's response: one
   object per board reference (e.g. `BoardRef = m.board(bid)`) answering what every module asks today: its kind,
   world shape (one station's, never the whole row), definition Body, placement in its row or component frame,
   where an inside and an outside feature goes (A52/A57/A58), its row and component, mirror source. List each
   current check and which question replaces it; say which checks stay (and why). Wait for the answer.
2. Then move modules onto it one at a time, behaviour unchanged, each module its own commit with the gate's quick
   test passing.
3. The existing adapters (`ArrayMember`, `ArrayAssembly`, `world_shape`, ...) fold into it or become thin wrappers;
   say which.

Checks: full gate (`GATE_FULL=1`) passes with every recorded reference unchanged; the count of kind checks outside
board_kinds.py before and after; a scenario check that each kind's station shape, definition and feature target
come from the layer (one row per kind).

Result line: the check count before and after, and anything left outside the layer.

Kind: refactor
