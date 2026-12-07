### H318 — Native linked cuts, fits and mirrors on Bodies (step 4)

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: large

Item: T255 | Builds on: H308

References: A54 (William, 2026-12-06, on H314's trial: each board is a PartDesign Body, rows are Draft link arrays; he
prefers PartDesign as 'lower burden intellectually on the user'), A53 (a pulled shape is a Pad in the board's Body; ⌥
makes a separate Body in a component), A52 (stacking: outside on the row, inside on the definition), I95 (solid
tools), A03 (geometric references; every sketch placed by Placement, never attached to a generated face), A22b and
Q18 (one boolean per run), G02 (the file stays a real, editable FreeCAD model). docs/spikes/t254/README.md is the
evidence and the plan: read it first, and reuse structures.py, features.py and edits.py where they fit. Breaking
changes are fine (William, 2026-12-06): old files are converted once from their journals (or remade); keep the old reader
until the converter is verified.
T59 (a cut's depth tied to a face behind, to_face), plane fits (resize_stock, fit), A26 (mirrors of linked
instances through a compound wrapper).

Today: cuts across boards, depth ties, plane fits and mirrors are Part features on the old App::Part boards.

Reading path: docs/spikes/t254/README.md "PartDesign capabilities"; worker/push.py (to_face, cross-board cuts),
worker/plane_fit.py, worker/mirror.py.

Touches: worker/push.py, worker/plane_fit.py, worker/mirror.py, worker tests and scenario files, worker/CLAUDE.md.

Request:
1. A cut through several boards: one master sketch, one whole-profile SubShapeBinder and Pocket per Body; one
   undo transaction across them.
2. Depth ties and parallel fits: Pad/Pocket Length expressions following the target plane; angled fits: a placed
   datum and Up to Face. Keep the existing geometric resolver, dependency order and cycle checks.
3. Whole-board mirrors: Part Mirroring of the placed Body, or of the component's world shape for a linked instance.

Checks: the trial's capability fixtures (cross-board cut, parallel and angled fit, mirror) pass through Napkin's
ops, save and reopen; the existing fit and mirror suites pass. Gate passes.

Result line: anything that stayed on the old path.

Messages: 23:31 opus-integrator: Your usage limit has reset (23:29). Carry on with H318 from your last commit (d00a188a): William's answer to your question is ruling A58 (a cut goes through the component it's drawn on, no further; see the answer recorded for you). Merge main first, then continue.

Kind: feature
