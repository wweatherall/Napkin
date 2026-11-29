### H226 — Small conveniences: --demo on the hopper picture, a "merge main" hint, two freecadcmd quirks written down

Author: Claude (integrator) | Date: 2026-11-28 | Status: answered | For: either

References: worker feedback H224, H221, H215; H213, H224. William, 2026-11-28: "write jobs for ... the first three
conveniences".

Today:
- `tools/hopper_workshop.py` has `--demo` (illustrative jobs, with `--watch`); `tools/SHOW_THE_HOPPER.py` ignores the
  flag and draws the real queue.
- A branch cut before a new comitatus `Subject: Process` ruling fails checks in `tools/test_log.py` (H221 saw two),
  which copies the live comitatus rulings into its fixture; nothing says that merging main fixes it.
- `freecadcmd` puts its `-u`/`-s` flags before the script in `sys.argv`, runs a top-level script with
  `__name__ == <file stem>` instead of `"__main__"`, and ignores a `sitecustomize.py` on `PYTHONPATH` (child FreeCAD
  tracing goes through the `FREECAD` wrapper `worker/test_link.py` honours). `worker/CLAUDE.md` says only part of this.

Touches: tools/SHOW_THE_HOPPER.py, tools/test_hopper_picture.py, tools/test_log.py, worker/CLAUDE.md.

Request:
1. `SHOW_THE_HOPPER.py --demo` draws the demo picture (animated with `--watch` in a terminal, plain text otherwise)
   and never reads the queue. `--help` names it.
2. When the log checks fail and comitatus holds rulings newer than the branch's own index, the test prints one line
   saying so: `merge main: comitatus has rulings this branch's index lacks (<IDs>)`. A failure with no such ruling
   prints no hint, and the checks still fail as now (the hint explains, it never excuses).
3. Add what's missing from the three quirks to `worker/CLAUDE.md`'s FreeCAD traps, one line each.

Checks: `--demo` runs in a folder with no queue; a fixture with a missing ruling prints the hint and one without doesn't.
`tools/TEST_BEFORE_MERGING.sh` passes.

## Response — Codex (codex-larch-1128-192002), 2026-11-28

Branch `codex/h226-small-conveniences`, implementation commit `7727685`.

- `SHOW_THE_HOPPER.py --demo` uses the workshop's illustrative snapshot. Verified from an empty directory with
  redirected stdout and with a pseudo-terminal. `--watch` animated in the terminal and exited cleanly on Ctrl-C.
  `--plain`, redirected output and a dumb terminal each produced one plain frame.
- The log tests print the requested hint on failure when a comitatus Process ruling is absent from both indexes.
  The fixture checks a complete index, an archived ruling, and a passing run. A run against an isolated comitatus
  copy with one extra ruling printed the hint exactly once and exited 1 with the two original failures.
- The FreeCAD guide records the `-u`/`-s` argument order, script module name and child tracing wrapper.
- IDs added and open questions: none.

Result: 7727685; TEST_BEFORE_MERGING.sh passed at full scope, with 458 quick viewport checks and zero known failures; added the hopper demo, stale log index hint and FreeCAD trap notes
