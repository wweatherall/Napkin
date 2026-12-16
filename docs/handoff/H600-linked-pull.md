### H600 — Keep a pull linked to the target face through later edits (T334)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: feature
Item: T334
Completes: T334
References: G04, T334, I74, A03, G10, P42, H565
Brief effort: files_read=7 questions=0 revisions=0 full=true

Today (2026-12-15): A dragging endpoint can come from another body's face. commit_push emits a fit for some edge_fit cases. The separate face-behind, profile and numeric paths need tracing. H565 covered chained pad/fit refits. Do not assume a coincident endpoint means an intended link.
Reading path: viewport/tools/push_tool.gd _snap_to_face_behind, _push_drag, _preview_push, _finish_push and commit_push. Trace the actual snap state through worker/push.py op_push_pull and new boards, worker/plane_fit.py refit_inputs, refit_changed and native fit, worker/scenario/97_plane_fit_refit.py. Inspect existing fit and push tests and applicable design decisions before editing.
Touches: viewport/tools/push_tool.gd, viewport/test_tools.gd, viewport/tests/quick/push.gd, worker/push.py, worker/plane_fit.py, worker/scenario/97_plane_fit_refit.py, worker/test_scenario.py, worker/test_native.py, (not worker/test_op_contracts.py: focused gesture and fit scenarios cover the change), (not worker/test_properties.py: focused gesture and fit scenarios cover the change), (not worker/test_link_composite.py: focused gesture and fit scenarios cover the change), worker/test_combos.py, worker/test_undo_untouched.py, (not worker/test_drawing.py: focused gesture and fit scenarios cover the change), worker/test_field_audit.py, worker/test_runs.py, worker/test_update_old_files.py

Request:
- Start with the actual gesture that loses the relationship. Trace which explicit snap supplies the terminating face. Document the durable reference, invalidation and migration strategy in your response. Implement the relationship from gesture through native recompute. Prefer existing geometric fit machinery and stable identities. No transient face index, cached world coordinate, or one-off distance patch.
- A pull explicitly ending on another object's supported face must follow that face after edits. Preserve offsets, direction, existing joins and dependent features. Show the linked target in the existing preview/feedback language. Typed distances, through cuts, independent pulls and old numeric models must retain their meaning. Detect cycles, ambiguity, invalid/deleted targets and unsupported faces without silently retargeting or corrupting work. If scope is blocked explain precisely which gesture and why.
- Exercise a moved and resized target, a target whose interior face changes order, a linked or mirrored target, negative direction, a chained dependent and independent controls. Keep one gesture one undo. Compare incremental results to fresh reconstruction and repeat after reopening. Report what follows and what does not.

What can fail:
- A target's generated face number changes after recompute. Check: `worker/scenario/97_plane_fit_refit.py` verify actual end coordinates and the intended target through move, resize, undo, redo, reopen and another move.
- A deleted target or cycle could save an invalid graph. Check: `worker/scenario/97_plane_fit_refit.py` targeted native scenario showing refusal and survival of the prior model and unrelated edits.
- A stale snap could link a numeric pull by accident. Check: `viewport/tests/quick/push.gd` drive actual input, then move the target. Include snap followed by typed distance and cancelled preview.

Checks: Demonstrate a failing real-world sequence first, then verify the same sequence and controls. Run focused native and viewport checks plus normal job submission. Include reproducible steps and measured geometry so a second engineer can independently challenge the fix.
