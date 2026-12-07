### H318 — Native linked cuts, fits and mirrors on Bodies (step 4)

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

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

Response — Codex, 2026-12-06 (`codex/h318-pd-cuts-fits-mirrors`, code `6d225f08`)

The queue returned the following answer.

> William (ruling A58, now on main): a cut goes through the component it's drawn on, and no further. A single board: only that board (today's behaviour). A component of several boards (e.g. three stacked): every board of that component the cut's depth reaches, one master sketch with a SubShapeBinder and Pocket per Body, one undo transaction. Boards outside the component are never cut, so no explicit target list in the op: the worker derives the targets from the component of the board the cut is drawn on. A plain assembly group that isn't a component: keep the cut local to the board, and say so in your response so I can ask William. Merge main first (A57, A58, H330's row-station shapes).

A58 is already on main. An inside cut derives its target boards from the picked component and tests the finite
sweep in world space against those member definitions. A single transaction creates their Pockets from one
master outline. A plain assembly keeps the cut on the picked board. In a repeated component, an inside cut
propagates through the shared definition. An outside cut reaches only the picked station and retains the
existing A52 stack. An overlapping station that a single cutter would still hit causes an atomic rejection.

Plain PartDesign stock fits now use native Pads. Parallel stops use Length expressions, and a sloped Slice at
plane uses Up to Face with a placed datum. The fit resolver still handles dependency order, cycles, pauses, and
detach. A blind Pocket can follow another board's parallel stock face or an earlier Pocket's floor. Mirrors
read the placed Body or a compound of a world-placed link and keep following later native edits.

From FreeCAD: the SubShapeBinder shares the whole sketch in each Body's local frame. The fitted Pad keeps a
separate branch from the original stock Pad so the stock remains editable and detach can restore it. The Part
Compound retains an instance's placement for Part Mirroring.

Changed from the brief: `worker/model.py` creates the shared sketch and refreshes native cut stops. `worker/assembly.py` preserves the component marker on a copy and rebinds mirror inputs when an assembly is dissolved.
Changed from the brief: `worker/move.py` freezes the native fit on Make Unique. `worker/export.py` and `worker/session.py` read the world mirror plane. `worker/object_properties.py` keeps the fitted Pad out of the ordinary added-feature list.
Changed from the brief: the commit hook regenerated `docs/dependency-map.md` for the changed worker dependencies.

Legacy, previously modified-stock, and reverse nonrectangular fits retain their existing fit feature. Outside cuts retain their A52/A57
Part or post-pattern Pocket path, with scoped per-link cuts on a singly copied component. Mirrored or legacy
component definitions and component members sharing the same Body within one station retain their existing cut path.

Verified after save and reopen in FreeCAD 1.1.4. Changing the master radius updated all three Pockets. A blind
cut and parallel fit followed target move and resize, and removed targets detached at the last depth. An angled
fit followed changes through the datum, and a placed component mirror followed a native Pad edit. The array
scenario also verified one-off cuts in vertically stacked linked components, Draft rows, and LinearPattern rows.

Result: 6d225f08; full gate passed 673 viewport checks, 1,778 deep scenario checks, and all six recorded suites; A58 uses shared native Pockets inside components, with legacy fit and A52/A57 outside paths retained.
