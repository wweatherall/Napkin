# T-new-2 — Guide tool parallel guide near fillets: dragging from a filleted corner on b1 starts a ...

Status: Open | Covers: viewport/tools/guide_tool.gd, viewport/inference.gd

Guide tool parallel guide near fillets: dragging from a filleted corner on b1 starts a guide point instead of a parallel guide line because hit.edge_direction is zero on curved/filleted faces (2026-12-08 204957)

Result / next step: Reproduced from replay (clicked b1 back/fillet face at 680,335). Needs edge-snap fallback near straight edges or a clearer cue when starting a guide point vs parallel guide.
