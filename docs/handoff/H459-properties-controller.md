### H459 — Window cleanup 3b: the Properties panel gets a controller

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium, codex

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 3b)

References: `docs/proposals/architecture-plan.md` Phase 3; T329; William, 2026-12-11: *"Then once it comes back: 2. Batch out the tools as you see fit. 3. Do 3a 4. Do 3b"*. H264 and H435 pinned the order an answer is applied in: keep it (`viewport/test_reconcile.gd`). The plan: *"The Properties panel gets a controller with explicit document, selection and transport inputs;
main.gd's property glue goes (probe finding 12). Check: a delayed reply for an old request is ignored."*

Today: `viewport/property_panel.gd` draws the panel and also asks the worker (`inspect_properties`), applies edits,
runs board history clicks (H424-H426, H446), the step line (H451) and rotation (H449), reaching through main.gd.

Reading path: the plan's Phase 3 → `viewport/property_panel.gd` → `viewport/main.gd` (its property glue:
`grep -n "property\|inspect" main.gd`) → `viewport/document.gd` (`scrub_board`, board history ops) →
`viewport/tests/quick/properties.gd`.

Touches: viewport/property_panel.gd, viewport/properties_controller.gd (new), viewport/main.gd, viewport/ui.gd,
viewport/document.gd, viewport/test_properties_controller.gd (new), viewport/tests/quick/properties.gd,
viewport/CLAUDE.md

Request:
1. A `properties_controller.gd` made with the document, the selection and the worker link: it asks for a snapshot,
   applies edits and board history actions, and drops a reply for an older request. The panel only draws and
   reports what was typed or clicked.
2. main.gd's property glue goes; count its lines before and after.
3. No behaviour change.

What can fail:
- A delayed `inspect_properties` reply for an earlier selection is ignored (`Check:
  viewport/test_properties_controller.gd`, headless). Plant the fault first: without the request check, it fails.
- The Properties quick section unchanged (`Check: viewport/tests/quick/properties.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

Response — Codex, 2026-12-11:

Branch `codex/h459-properties-controller`, tested code commit `87f1f92a`. Properties now owns inspection
requests and their freshness checks, property edits, and Board history actions. The panel reports input and
draws snapshots, fits, step lines and waves. Main wires the reply and keeps Board history completion in the
existing sync order. Feedback capture and window tests use a read-only panel accessor. Main went from 1,233 to
1,074 lines after fast-forwarding to the H458 merge.

The headless test switches A → B → A on one document sequence. Without the request ID gate, the delayed
snapshot and delayed error each fail an assertion. With the gate, all five checks pass. The clean quick run
passed 1,268 viewport checks, including 52 in Properties and 104 in Board history, and all affected feature
tests, including 325 document and 28 reconciliation checks.

Changed from the brief: model_files.gd invalidates through a signal on model switch so the reset reaches the new owner.
Changed from the brief: tests/harness.gd reads readiness from the controller. The Properties, Push and Level Trail quick sections send the existing panel signals in place of the retired Main entry points.
Changed from the brief: test_tool_context.gd drives those same edit signals through the controller for its action-order checks.
Changed from the brief: docs/protocol.md points to the new request and reply handlers, and the commit hook regenerated docs/dependency-map.md.

Result: 87f1f92a; clean quick gate 1,268 viewport, 325 document, 28 reconciliation and 5 controller checks with zero failures; Properties inspection, edits and Board history route through the new controller.
