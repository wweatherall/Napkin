### H343 — Tied faces show a teal chain; a broken tie crumbles in red

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H342, H338) | For: large

Completes: T63

References: I86 (William, 2026-11-30: a small teal chain at the joint clicks shut with a short whimsical lock
animation; a broken tie crumbles in red), I85 (teal is linked; H342 adds the palette), G01, T59 (pocket floor ties),
I74 and plane fits (fit ties), A58/H318 (blind Pockets following another board's face).

Today: ties live only in the worker: fits (`SSTargetId`, `SSTargetNormal`, `SSTargetPoint` in worker/plane_fit.py),
pocket-floor ties (`SSTiedTo`, push.py `tie_to_floor`), and H318's Length expressions following another board's
face. bodies.json carries none of them, so the window can't show a tie or notice one breaking.

Reading path: worker/plane_fit.py (~1009, `_resolve_face`), worker/push.py `tie_to_floor` / `_detach_floor_cuts`, the
fit detach path; worker/session.py export entry; viewport/presenter.gd `apply_confirmed`; docs/protocol.md bodies.json.

Touches: worker/session.py, worker/plane_fit.py, worker/push.py, docs/protocol.md, viewport/presenter.gd,
viewport/history.gd, a new viewport/ties.gd, viewport/tests/quick/ (a ties section), worker scenario file.

Request:
1. The worker reports each live tie in bodies.json: `{board, face point and normal on the tied board, target board,
   target face}`, and each tie broken by the latest sync (target cut away, deleted, or detached on purpose).
2. The window draws a small teal chain at each tie's joint (I85's LINKED colour), only while the tied board or its
   target is selected or hovered so the view stays clean (say if you'd choose otherwise); a new tie plays a short
   lock-click animation (≤ 0.4 s); a broken one plays a red crumble and disappears. Drafts first (G01): a tie made by
   a fit or a to-face cut shows its chain at once, before FreeCAD answers.
3. Make the animation lengths tunables in the preferences (William likes values he can tune).

Checks: scenario check that ties and broken ties are reported for a fit, a pocket-floor tie and a face-following Pad;
a quick step that makes a fit, sees the chain, deletes the target and sees the crumble; screenshots.

Result line: what bodies.json carries per tie, and screenshots.

Kind: feature
