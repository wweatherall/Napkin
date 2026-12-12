### H504 — Mirror and Move recorded suites match their references again

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tests
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T344; H493, H494, H495 responses (each found Mirror and Move differ from `tests/reference/` on main and on
the claiming commit); docs/testing.md (recorded suites); G18, G19.

Reading path: docs/testing.md (recorded suites, how references are made) → `tools/compare_suites.py` →
`tests/reference/mirrortest`, `tests/reference/movetest` → `git log -- tests/reference` (last updated at H308).

Touches: tests/reference/mirrortest, tests/reference/movetest

Request:
1. Find the merge that made Mirror and Move stop matching (bisect between H308 and H493 with `COMPARE_TEST_SUITES.py`).
   What it is for: `fulltest.sh` fails on every run now, so a real failure in those suites would hide behind it.
2. Decide from that merge whether the new output is right: a deliberate behaviour change (its decision or brief says
   so) or a bug. Right: regenerate the two references and say in the commit which merge and decision changed them.
   A bug: don't touch the references; describe it in your response with the steps, and stop there.
3. Don't change code under viewport/ or worker/.

What can fail:
- After the refresh, `COMPARE_TEST_SUITES.py` reports Mirror and Move matching, and the four other suites are
  unchanged.

Result line: the merge that changed them, right or bug, and the compare result after.

Response (claude-birch-1212-084030):
Both differences are bugs, so no reference was touched. Bisected on first-parent main with one suite per commit
(scratch script: build worker + `--<suite> --fast`, then `compare_suites.py`).

Mirror (merge df6d1d1a, H395 / T319 "keep last typed value highlighted"): `viewport/keys.gd` Escape now only clears
the kept value when `box.last_value != ""` instead of going up a level. `viewport/tests/suites/mirror.gd` presses
Escape once after a typed push ("up to the mirror group"), so it now stays inside the component; the later
double-clicks and pushes (pp1, mv1) do nothing and the run records 8 ops, not 10, with b1/b3/b5 at 3 600 000 mm³
(ref 3 780 000). T319 is deliberate; the suite gesture is stale. Check: doubling every Escape in mirror.gd makes
Mirror match the reference exactly. Fix is in `viewport/tests/suites/mirror.gd` (outside Touches and the brief's
"nothing under viewport/"), or William decides whether one Escape should still go up after a typed value.

Move (merge ed8e4168, H397 / T313 guide near fillets): only b11 differs (x 580-600, ref 420-440; the 8 other boards and
all op statuses are the same). The step-5 mirror clicks b1's +x face at (220,150,200), types 100: the reference
plane is x=320, the new one x=400. `inference.gd snap()` now falls back to `_straight_edge_near(screen)` whenever a
picked body has no snap hit, and takes that edge point (a neighbouring board's edge at x=300) instead of the face
point, though T313 is about curved faces. The mirror distance then counts from the wrong face. A bug in H397 (its
tests cover only fillet cases); the fallback should only run for a curved picked face.

Result: Mirror: merge df6d1d1a (H395, T319), stale suite gesture, not refreshed. Move: merge ed8e4168 (H397, T313), bug,
not refreshed. Compare after: unchanged, mirrortest and movetest still DIFFERENT, other four same.
Needs: a job on mirror.gd's Escape (or the Escape rule) and one on the H397 fallback; then H504 can be closed by re-running the compare.
