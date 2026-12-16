### H606 — Build the Moravian workbench in Napkin (T379)

Author: cedar | Date: 2026-12-16 | Status: open | For: large, gemini
Kind: research
Item: T379
Completes: T379
References: T379, G04, G14
Brief effort: files_read=3 questions=0 revisions=0 full=true

Today (2026-12-16): William requests Neon build the bench in Napkin. We will compare the result with the earlier native FreeCAD drawing separately.
Reading path: 04_Napkin_Drawings/moravian-workbench.FCStd (read-only reference), probes/freecad-models/moravian-workbench/notes.md and preview.png, README.txt and the existing examples/stool_session workflow. Check actual Napkin model and journal conventions before saving.
Touches: 04_Napkin_Drawings/moravian-workbench-napkin.FCStd (new), 04_Napkin_Drawings/moravian-workbench-napkin.napkin.json (new), probes/moravian-napkin/notes.md (new), probes/moravian-napkin/preview.png (new)

Request:
- Build a separate editable reproduction using Napkin tools or its own operation pipeline, with real Napkin history. Use the native file for measurements only. Do not copy/import the finished solids, invoke the native builder to construct the result or bypass Napkin with direct FreeCAD geometry. No app changes.
- Match the documented 88 × 24 × 36 inch bench, slab and recessed tray, 15 degree splayed trestles, stretchers, joinery, vise and remaining components as faithfully as supported. Use meaningful part names and preserve placement and units for later comparison. Document every approximation, missing feature, workaround and concrete blocker with a reproducible step. Preserve a useful partial model if blocked.
- Save the distinct model, its corresponding journal and any necessary portable companions in the worktree. Supply a Napkin view and concise construction notes with build revision, component inventory, dimensions and reproduction instructions. Leave the comparative evaluation for William and the integrator.

What can fail:
- A visually plausible file might be a static solid or depend on scratch paths. Check: reopen a clean copy in Napkin, inspect history, edit a representative part and undo. Verify bounds, component count and successful recomputation. Record evidence in probes/moravian-napkin/notes.md.
- The reference might be overwritten. Check: compare its checksum before and after and ensure no changes to the original or its native probe.

Checks: Confirm both outputs are tracked, reopen without relying on a prior session and report exact paths and scope achieved.
