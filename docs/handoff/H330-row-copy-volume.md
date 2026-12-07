### H330 — Row copies report the whole row's volume

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: small

Item: T259

References: A56 (a single-board row is a PartDesign LinearPattern in its Body), H317 (built it), H308 (Codex found
this), A57.

Today: in bodies.json each board's `volume_mm3` is `m.world_shape(obj).Volume` (worker/session.py, the entry around
line 873). For a station of a LinearPattern row that shape is the whole patterned Body, so the recorded Move suite's
three /3 copies read 12,000,000 mm3 each where the reference has 2,400,000 (one board). `world_bbox` may have the same
fault; `size` already reads the pattern's BaseFeature. Reproduce on main: `tools/TEST_YOUR_CODE_THOROUGHLY.sh
--gate-ui-only` (movetest b8, b9, b10).

Reading path: worker/session.py export entry; worker/model.py `world_shape`, `ArrayMember`, `is_linear_row`;
H317's station solids (the viewport picks a station's solid by overlap with its placed stock, worker/CLAUDE.md).

Touches: worker/session.py, worker/model.py, worker scenario files (the array ones), tests/reference/movetest only if
a value there was itself wrong.

Request: each station of a row reports its own solid: volume, world box and mesh are one board's, for LinearPattern,
Draft Ortho and Draft Point rows alike; an outside cut on one station (A57) shows in that station's volume only.

Checks: the recorded Move suite matches its reference again; a scenario check that a /3 row's stations each report one
board's volume and box, and that after an outside cut only the cut station's volume drops.

Result line: the movetest volumes for b8-b10 after the fix.

Kind: bug
