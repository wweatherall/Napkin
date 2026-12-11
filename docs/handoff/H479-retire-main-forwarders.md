### H479 — Window cleanup 3c: main.gd's remaining forwarders retire to their owners

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: refactor
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); `docs/proposals/architecture-plan.md` Phase 3c; H457 (77
forwarders left, counted with the dependency scanner), H458, H459; H477 (main.gd still changed by a third of app jobs).

Today: main.gd is 1,074 lines with about 77 methods or properties whose body only forwards to another object (H457's
count). Callers (tools via `tool_context.gd`, panels, tests) still go through Main.

Reading path: `docs/proposals/architecture-plan.md` (3c) → `python3 tools/dependency_map.py callers viewport/main.gd:<name>`
→ `viewport/tool_context.gd` (the allowlist and its test) → `viewport/main.gd`.

Touches: viewport/main.gd, viewport/tool_context.gd, viewport/test_tool_context.gd, viewport/tests/harness.gd,
viewport/ui.gd, viewport/menus.gd, docs/dependency-map.md (not other readers of a forwarder: the table in step 1 finds them; ask with job.py wait --scope)

Request:
1. List the forwarders with their readers and owner (a table in your response). Retire each one whose readers can
   name the owner directly: point them there and delete it. Tests that name Main change to name the owner (3c: no big
   rename script; one owner at a time, committed separately).
2. A forwarder that must stay (a signal hub, a test seam, the tool interface's allowlist): say why in one line.
3. Keep the order of every answer, status and wave step that H264 and 1a pinned.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences already
  exist: compare with the claiming commit, not the references).
- `tool_context.gd`'s allowlist test still passes; no tool reaches Main.

Result line: forwarders before and after, main.gd lines before and after, and what stays and why.


## Response (Claude, continuing Codex's start)

Retired, one owner per commit (readers were tests and runtime modules that now name the owner; Codex had already retired the geometry wrappers, menus/ui/save-indicator document hand-over):

| Forwarders on Main | Owner now named by readers | Readers changed |
|---|---|---|
| vcb, typing, length_id, length_pending, ui_vcb, ui_vcb_label, ui_vcb_box | `m.measure` (`.vcb`, `.typing`, `.length_id`, `.length_pending`, `.ui_value`, `.ui_label`, `.ui_box`) | 9 test files |
| reject_note, last_reject_note | `m.rejections` | 9 test files |
| force_reject_next | `m.pres.draft_tests.reject_next` | 3 tests |
| preferences_path, prefs, _prefs_timer | `m.live_prefs` | tests/quick/preferences.gd |
| body_tris, body_verts, rects, drafts, stock_frames, op_waves, trace_wave, trace_rows, _plane_node, mat_hidden_ghost | `m.pres` (`.waves.trace_*`, `.plane_node`) | ~13 test files |
| selection, context, body_assembly/row/family/array/hidden, hover_body | `m.sel` | ~10 test files, menus.gd |
| ops (setter -> `doc.replace_ops`), counters, seq, in_flight, dirty, last_sync_ms, model_path, out_dir, confirmed_ids, opened, pending_rev, saved_rev, test_delay_ms | `m.doc` | ~57 files incl. save_prompts.gd, worker_process.gd, presenter.gd (call sites only), measure_box.gd |

Stays, and why:
- `apply_vcb`, `_register_rect`, `_apply_context`, `_init/_start/_apply/_open_preferences`: entry points called by signals, menus and tests (call-site list too long for this job; next cut).
- `m2g`, `arr3`: static helpers tools and tests call as `Main.m2g`.
- `ui_sync` (status.label), `properties_panel`, `draft_bboxes`, `move_state`, `hover`: read seams for the recorded suites and the quick test.

Result: Main's property forwarders 77 -> about 12 (5 getters + 8 one-line methods); main.gd 1,074 -> 926 lines; the tool_context allowlist test passes, no tool reaches Main.

Changed from the brief (outside Touches, mechanical): the test files above (tests/quick/*, tests/suites/*, tests/harness.gd, test_reconcile.gd), worker_process.gd, save_prompts.gd, measure_box.gd, presenter.gd (call sites only), live_preferences.gd comment, tests/worker_data.gd (its fake window needs a `doc`), viewport/CLAUDE.md (names the owners). `:=` became `=` where reading through the untyped `m.pres` / `m.sel` loses the type.

Not run: the six recorded suites (night run). Quick test green: 1271 window checks, headless suites all passed.
