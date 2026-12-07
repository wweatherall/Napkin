### H340 — One board-kind layer in the worker

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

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

### Design (G18 — awaiting integrator review)

#### Baseline kind-check count (outside `board_kinds.py`, excluding `test_*.py` and `update_old_files.py`)
- Brief's 4 predicates (`is_pd_body`, `is_linear_row`, `is_mirror`, `is_instance`): **108**
  (`assembly` 20, `model` 19, `move` 18, `rows` 18, `object_properties` 7, `push` 7, `solid_tools` 5, `visibility` 4, `export` 3, `session` 3, `mirror` 2, `naming` 1, `paint` 1).
- Full kind-check set (adding `is_board_container`, `is_draft_row`, `is_ortho_row`, `is_point_row`, `is_array_member`, `is_array_assembly`, `linear_host_body`, `outside_tip`, and `TypeId` checks on `PartDesign::Body | App::Part | App::Link | Part::Mirroring | Napkin::Array*`): **249**.

#### 1. `worker/board_kinds.py`: `BoardRef` (`m.board(bid_or_obj)`) and row helpers

`Model.board(target)` accepts a `BodyId` string or an already-fetched board object (`obj`) and returns a lightweight `BoardRef(model, obj)`.

Canonical `kind` values:
- `"body"` — plain `PartDesign::Body` (standalone or inside an `App::Part` component)
- `"link"` — `App::Link` to a shared definition Body
- `"linear_station"` — one station (`ArrayMember`) of a `PartDesign::LinearPattern` row
- `"ortho_station"` — one station (`ArrayMember`) of a Draft Ortho Link Array
- `"point_station"` — one station (`ArrayMember`) of a Draft Point Link Array
- `"mirror"` — `Part::Mirroring`

Orthogonally, any board may carry an outside stack (`ref.outside_tip` is non-None: either an A52 `outside-feature` tip on `ref.outside_scope`, or the host Body itself when a `linear_station` has A57 post-pattern features).

**`BoardRef` interface:**
- Identity & predicates: `id`, `obj`, `kind`, `is_body`, `is_link`, `is_station`, `is_linear_station`, `is_draft_station`, `is_instance` (`is_link or is_station`), `is_mirror`.
- Geometry (always one station, never the whole row):
  - `world_shape()` — evaluated world `Part.Shape` including any A52/A57 outside stack.
  - `upstream_shape()` — evaluated world `Part.Shape` beneath any outside stack (for A58 inside-component cuts and outside-stack overlap).
  - `visible_bounds()` — world `App.BoundBox` from already-evaluated `.Shape` without calling `Part.getShape` on links (preserves `test_undo_untouched` in `session.visible_box`).
  - `shape_key()` / `held_shape()` — fast geometry cache key / shape handle (replaces `export.shape_key` and `plane_fit._held_shape` kind branches).
- Definition & placement:
  - `definition` — `PartDesign::Body` whose features an edit changes (unwraps mirrors, links, stations).
  - `single_tip` — single unpatterned board tip (`arr.BaseFeature` for `linear_station`, else `_single_board_tip(definition)`).
  - `placement`, `parent_placement` (`App.Placement()` for stations, else `_parent_placement(obj)`), `world_placement`.
  - `motion_path` — `"Base"` for mirrors, `"Placement.Base"` otherwise.
  - `label_target` — `arr` for stations, else `obj` (for `naming.py` `Label2` undo nudge).
  - `edit_frame()` — `(definition_body, Frame)` for inside edits.
- Feature targets (A52 / A57 / A58):
  - `inside_target()` — `(body, frame, pattern_or_None)` for `push.py` inside edits.
  - `outside_scope` — scope object for outside edits (`arr` for stations, `SSOutsideScope`, enclosing `App::Part` component, `obj` if `link`, else `None`).
  - `outside_frame` — frame object carrying placement for outside features (`row_host(scope)`).
  - `outside_tip` — active outside tip (A52 `outside_tip(scope)` or A57 host Body if `host.Tip is not lp`).
  - `outside_mode` — `"after_pattern"` (A57), `"stack"` (A52), or `None`.
- Row, component & assembly:
  - `row` (`arr` for stations, else `row_slot(obj)`), `row_kind` (`"linear" | "ortho" | "point" | "legacy" | None`), `row_host`, `station_index`, `station_entry`, `station_part`.
  - `component` (enclosing `App::Part` component or `ArrayAssembly`, else `None`), `assembly`.
- Mirror:
  - `mirror_source`, `mirror_root` (unwraps nested mirrors to non-mirror `BoardRef`), `mirror_plane`.
- Capabilities / native source:
  - `can_make_component` (`is_body`), `can_copy_as_link` (`is_instance or (is_body and SSRole == "body")`), `can_fit_native_bound` (`is_body and parent_placement.isIdentity(1e-9)`), `is_standalone_body` (`is_body and getParentGeoFeatureGroup() is None`), `native_source_object` (`arr.BaseFeature` for `linear_station`, `LinkedObject` for draft station, else `obj`).

**Row-level helpers in `worker/board_kinds.py`** (for row objects `arr`):
- `row_kind(arr)` -> `"linear" | "ortho" | "point" | "legacy" | None`
- `is_native_row(arr)` -> `row_kind(arr) in ("linear", "ortho", "point")`
- `row_host(arr)` -> `linear_host_body(arr)` if `"linear"` else `arr`
- `linear_row_of(body)` -> `LinearPattern` inside a `pattern-host` Body, or `None`
- `outside_tip(scope)`, `outside_base(feature)`, `outside_features(scope)`, `outside_dependents(scope)`

#### 2. Existing adapters (`ArrayMember`, `ArrayAssembly`, `world_shape`, `definition`, ...)
- **`ArrayMember` and `ArrayAssembly`**: move into `worker/board_kinds.py` (re-exported from `worker/model.py` for compatibility). `ArrayMember` remains the station object in `model.bodies()` so existing callers/tests reading `.BodyId`/`.Placement`/`.Label`/`.SSHidden` keep working unchanged.
- **`world_shape`, `definition`, `edit_frame`, `outside_scope`, `outside_tip`, `_array_member_shape`, `_native_world_shape`, `_outside_member_shape`, `_single_board_tip`, `_parent_placement`**: fold into `worker/board_kinds.py`; `Model` keeps thin 1-line delegating wrappers for tests and incremental migration.
- **Predicates (`is_pd_body`, `is_instance`, `is_mirror`, `is_array_member`, `is_array_assembly`, `is_linear_row`, `is_draft_row`, `is_ortho_row`, `is_point_row`, `linear_host_body`)**: fold into `board_kinds.py`; thin wrappers remain on `Model` only for external test callers, while all migrated worker modules stop calling them.

#### 3. Check replacement map & what stays
- `is_mirror(obj)` -> `ref.is_mirror` / `ref.motion_path` / `ref.mirror_root` / `ref.mirror_plane`
- `is_instance(obj)` -> `ref.is_instance` / `ref.is_link` / `ref.can_copy_as_link`
- `is_pd_body(obj)` / `obj.TypeId == "PartDesign::Body"` -> `ref.is_body` / `ref.can_make_component` / `ref.can_fit_native_bound` / `ref.is_standalone_body`
- `is_array_member(obj)` -> `ref.is_station` / `ref.is_linear_station` / `ref.native_source_object` / `ref.label_target` / `ref.parent_placement`
- `is_linear_row` / `is_draft_row` / `is_ortho_row` / `is_point_row` / `linear_host_body` -> `row_kind(arr)` / `is_native_row(arr)` / `row_host(arr)` / `linear_row_of(body)` / `ref.outside_mode` / `ref.outside_frame`
- `session.visible_box` `App::Part`/`App::Link` placement math -> `ref.visible_bounds()`
- `export.shape_key` & `plane_fit._held_shape` -> `ref.shape_key()` & `ref.held_shape()`
- `push._push_boolean` / `_outside_*` / `_component_cut_members` -> `ref.inside_target()`, `ref.outside_mode`, `ref.outside_frame`, `ref.upstream_shape()`, `ref.world_shape()`
- `solid_tools` station/link/body dispatch -> `ref.is_station`, `ref.is_link`, `ref.is_standalone_body`, `ref.native_source_object`, `ref.outside_tip`

**Checks that stay outside `board_kinds.py` (and why):**
1. `worker/update_old_files.py`: pre-A54/A59 converter inspecting retired `App::Part` boards and `App::Placement` rows (out of Touches).
2. `worker/session.py:308` (`_is_old_layout`): refuses retired `App::Part` board/definition files on open (A59 file-format gate on raw `doc.Objects`).
3. `worker/rows.py` & `worker/object_properties.py` (`array()`): row-implementation and property-editor dispatch by `row_kind(arr)` (`"linear"` / `"ortho"` / `"point"` / `"legacy"`) where the three native FreeCAD row types genuinely have different properties (`Spacings`/`Occurrences` vs `NumberX`/`IntervalX` vs `PointObject`/`SSSpacing`).
4. Non-board FreeCAD feature/container checks (`App::DocumentObjectGroup`, `PartDesign::Pad`/`Pocket`/`LinearPattern`, `Sketcher::SketchObject`, `TechDraw::*`, `Part::GeomPlane`).
5. Thin compatibility wrappers on `Model` in `worker/model.py` (for tests that call `m.is_mirror(...)` / `m.is_pd_body(...)` directly).

#### 4. Migration order (one module per commit, quick test passing each)
1. `worker/board_kinds.py` + `worker/model.py` (introduce layer, move `ArrayMember`/`ArrayAssembly` & shape/definition/outside helpers into `board_kinds.py`, thin wrappers on `Model`)
2. `worker/export.py` + `worker/session.py` + `worker/paint.py` + `worker/naming.py` (read-only / simple consumers — one commit per module)
3. `worker/visibility.py` + `worker/mirror.py` + `worker/deletion.py` + `worker/plane_fit.py` (one commit per module)
4. `worker/push.py` + `worker/solid_tools.py` + `worker/object_properties.py` (one commit per module)
5. `worker/assembly.py` + `worker/move.py` + `worker/rows.py` (one commit per module)
6. Scenario check (one row per kind verifying station `world_shape`, `definition`, `inside_target`, `outside_mode`/`outside_frame`/`outside_tip`) + `worker/CLAUDE.md` update + `GATE_FULL=1`.

### Response (Gemini, 2026-12-07)

Integrator design approval (`job.py wait --scope`):
> Approved; go ahead with the migration as planned (one module per commit, quick test passing each). Five conditions: (1) Keep BoardRef lean (C03): add a member only when a migrated call site uses it, and a capability name (can_make_component, can_fit_native_bound, is_standalone_body, ...) only when two or more sites ask the same thing; otherwise the caller reads ref.kind. List in the Result any member you designed but didn't need. (2) BoardRef holds no state across calls: build it per call from the live object and cache no shape or placement on it, because undo and recompute replace FreeCAD's objects and a held one goes stale (A23). shape_key()/held_shape() compute and return, nothing more. (3) No extra cost on big models (H351 follows you): visible_bounds() and m.board() in loops over model.bodies() must not call Part.getShape or recompute where today's code doesn't; check the 200-board timing in the perf test before and after if one covers it. (4) worker/fillet.py is in Touches but not in your migration order: migrate it, or say in the Result why it has no kind checks. (5) Thin wrappers on Model: keep only those a test or a module outside the migration still calls, and name them in the Result. The rest of the design (kinds, the ArrayMember/ArrayAssembly move with re-export, which checks stay and why) is right.

Implemented `worker/board_kinds.py` (`BoardRef = m.board(bid_or_obj)`, stateless with `__slots__ = ("_model", "obj")`, `ArrayMember` and `ArrayAssembly` moved and re-exported from `worker/model.py`, plus `row_kind`, `is_native_row`, `row_host`, `linear_host_body`, `linear_row_of`, `outside_tip`, `outside_base`, `outside_features`, `outside_dependents`, `outside_member_shape`) and migrated every worker module in `Touches` one module per commit with the quick test passing on each:
- `aa782da6` `board_kinds.py` + `model.py`
- `aa537532` `export.py`
- `177982ff` `session.py` (`visible_bounds()` reads `.Shape` directly without calling `Part.getShape` on links; `test_undo_untouched` passes)
- `25387e6d` `paint.py`
- `f8882a6e` `naming.py`
- `fe764987` `visibility.py`
- `6d247f18` `mirror.py`
- `d2a39c03` `plane_fit.py`
- `35dfffab` `push.py`
- `4bba4195` `solid_tools.py`
- `e962e605` `object_properties.py`
- `651f98e6` `assembly.py`
- `7c17fee9` `move.py`
- `9cdf2eb2` `rows.py` (also fixed a latent `AttributeError` when `PointObject`/`SSSpacing` lacked `SSRole` after `arr.SSRole = "deleted"` previously masked `is_point_row(arr)`)
- `d2deb5a2` pruned unused `BoardRef` members and `Model` wrappers, added `worker/scenario/99_board_kinds.py` (7 checks, one row per kind + outside-stacked station), and documented `board_kinds.py` in `worker/CLAUDE.md`.

Verified with full gate (`GATE_FULL=1 tools/TEST_BEFORE_MERGING.sh`): `GATE PASS: full test passes; QUICK 688 passed, 0 failed in 36.2 s ; 0 known failure(s); 409 s total` (all 1816 scenario checks, all feature suites, and all recorded viewport suites unchanged).

Result: Brief-predicate kind checks outside `board_kinds.py` (excluding tests and `update_old_files.py`): **108 -> 3** (0 call sites; only the 3 `def` lines of kept thin wrappers on `Model`). Full kind-check set: **249 -> 18** raw checks outside `board_kinds.py` (9 thin `Model` wrapper `def`s, 2 in `worker/deletion.py` outside Touches, 1 in `worker/session.py:291` A59 `_is_old_layout` refusal, 5 FreeCAD `App::Part` container checks in `assembly.py:501`/`move.py:595`/`push.py:700,711`/`solid_tools.py:191`, 1 non-Napkin fallback in `naming.py:309`; plus 15 direct calls to `board_kinds` helpers `linear_host_body`/`outside_tip`/`is_array_assembly`). `worker/fillet.py` has 0 board-kind checks (already routes through `edit_frame` and `definition`). Designed `BoardRef` members dropped as unneeded (condition 1): `can_make_component`, `can_copy_as_link`, `is_standalone_body`, `is_draft_station`, `single_tip`, `station_index`, `station_entry`, `station_part`, `component`, `assembly`, `placement`, `row_kind` (kept `can_fit_native_bound` for its 2 sites in `plane_fit.py`). Thin wrappers kept on `Model` (condition 5): `is_linear_row`, `is_ortho_row`, `is_point_row`, `linear_host_body`, `is_array_member`, `is_instance`, `is_mirror`, `is_draft_row` (`deletion.py`), `mirror_source`, `mirror_plane`, `_parent_placement` (`update_old_files.py` + mixins), `outside_dependents`/`outside_features`/`outside_base`/`outside_tip`/`outside_scope`, `world_shape`, `_native_world_shape`, `definition`, `edit_frame`; removed 7 unused wrappers (`is_pd_body`, `is_board_container`, `is_array_assembly`, `_linear_row_of_body`, `_single_board_tip`, `_array_member_shape`, `_outside_member_shape`). No dedicated 200-board perf test exists in the repo; `BoardRef` holds no state (`__slots__`) and `visible_bounds()` avoids `Part.getShape` on links.
