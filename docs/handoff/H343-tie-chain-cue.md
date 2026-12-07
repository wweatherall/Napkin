### H343 — Tied faces show a teal chain; a broken tie crumbles in red

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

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

Response (Gemini, 2026-12-07):
- Worker (`worker/plane_fit.py`, `worker/push.py`, `worker/session.py`, `worker/serve.py`, `docs/protocol.md`):
  - Added `plane_fit.live_ties(model)` (covering both face-following Pads with `Length` expressions, `kind: "pad"`, and sloped/Slice fits, `kind: "fit"`) and `PushActions.pocket_ties()` (covering same-board pocket-floor ties `kind: "pocket_floor"` and cross-board face-following blind Pockets `kind: "pocket_face"`).
  - `Session.sync()` snapshots live ties before/after forward edits (never on undo or no-op sync) and `Session.export()` attaches `ties` and `broken_ties` to every board entry in `bodies.json`.
  - Bumped `PROTOCOL_VERSION` 44 → 45 in `worker/serve.py` and documented both fields in `docs/protocol.md` (`tools/protocol_map.py --check` passes); left `viewport/worker_process.gd` `MIN_PROTOCOL` at 44 (missing fields default to empty).
- Viewport (`viewport/ties.gd`, `viewport/presenter.gd`, `viewport/preferences.gd`, `viewport/live_preferences.gd`):
  - Added `viewport/ties.gd` (`pres.ties`): draws a camera-facing, depth-independent interlocking teal chain (`Palette.LINKED` RGB with a dark contrast rim) at each live tie's joint, visible only while the tied board or its target is selected or hovered (plus during its lock-click animation).
  - New ties play a lock-click animation (two links snap together + brief teal spark ring, default `TIE_LOCK_MS = 280` ms ≤ 0.4 s); broken ties play a red 8-shard crumble animation and disappear (default `TIE_CRUMBLE_MS = 450` ms).
  - Drafts first (G01): `presenter.gd` `present_draft` spawns draft tie chains immediately for `fit`, `new_board` with `fit`, and `push_pull` with `to_face`; `apply_confirmed` adopts matching draft cues without replaying the lock-click, and `show_state` restores live ties silently on undo.
  - Added live preferences tunables `TIE_LOCK_MS` (50–1000, default 280) and `TIE_CRUMBLE_MS` (50–2000, default 450) in `viewport/preferences.gd` and `viewport/live_preferences.gd`.
- Scope question answered by integrator:
  > Yes: touch viewport/preferences.gd, viewport/live_preferences.gd and worker/serve.py (no other open job holds them). Since H338 the protocol version lives only in serve.py: bump PROTOCOL_VERSION 44 -> 45 there, update docs/protocol.md (tools/protocol_map.py --check), and worker/test_link_composite.py, which pins the version: touch it too. Leave viewport/worker_process.gd's MIN_PROTOCOL at 44: new bodies.json fields are additive, so an older worker can still serve this window (the window must treat missing tie fields as no tie).
  (`worker/test_link_composite.py` already read `PROTOCOL_VERSION` dynamically from `worker/serve.py`, so it needed no edit.)
- Tests: added `worker/scenario/99_ties.py` (10 checks: face-following Pad, sloped Slice fit, same-board pocket-floor tie, cross-board pocket-face tie, delete/detach broken ties, no-op clear, undo no-break) and `viewport/tests/quick/ties.gd` (8 checks: draft-first fit chain, confirmed promotion, hide/show on selection & hover, live preferences tunables, target deletion red crumble and cleanup). `tools/TEST_YOUR_CODE_FAST.sh` passed completely: parse check, all 36 feature suites (including `SCENARIO TESTS: 1827 passed, 0 failed` and `PREFERENCES TESTS: 201 passed, 0 failed`), and `QUICK 696 passed, 0 failed`.
- Result: each board entry in `bodies.json` carries `ties` and `broken_ties` arrays of `{id, kind, board, point, normal, target_board, target_face: {point, normal}}` (world mm / dimensionless; `kind` in `"pad" | "fit" | "pocket_floor" | "pocket_face"`); screenshots in `probes/H343-tie-cues/tie_chain_selected.png` and `probes/H343-tie-cues/tie_crumble_red.png`.
