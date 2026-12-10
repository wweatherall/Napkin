### H418 — Merges settle the probe index and the dependency map by themselves; saved patches keep their bytes

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: small

Kind: tools
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: William, 2026-12-10: "make jobs to fix the tooling"; the integrator's memory rule, fix in the tool, not
the agents (C08, C05). The integrator's follow-up of 2026-12-10 on the FreeCAD patches (cleared with this brief).

Today (seen 2026-12-10, merging H414–H416):
- `probes/README.md` is a table every probe job adds one row to, in the same place. H415 and H416 each conflicted
  with H414's row, and H416 again with H415's: three hand settlements in one batch, each "keep both rows".
  `.gitattributes` already settles `docs/worker-feedback.md` that way (`merge=union`).
- `docs/dependency-map.md` is generated (`tools/dependency_map.py`; its header says don't edit by hand). H415
  conflicted in it; the integrator settled it by rebuilding. `integrate.py` already settles `BOARD.md`'s generated job
  table by rebuilding it (`settle_board`, H073), but not this file.
- `.gitattributes` `* text=auto` stored `probes/H349-freecad-undo/undo-stack-size.patch` and
  `undo-preference-only.patch` with LF endings; FreeCAD's `src/App/Document.cpp`, `src/Gui/Document.cpp` and
  `src/Mod/Test/TestDocument.py` are CRLF, so the patches no longer apply as saved (`git apply --check` fails). The
  integrator applied them on 2026-12-10 after adding `\r` back to every body line (lines starting " ", "+", "-",
  not the `--- `/`+++ ` headers).

Touches: .gitattributes, tools/integrate.py, tools/test_integrate.py, probes/H349-freecad-undo/undo-stack-size.patch,
probes/H349-freecad-undo/undo-preference-only.patch, docs/integrator.md

Request:
1. `probes/README.md`: settled by keeping both sides (`merge=union` in `.gitattributes`, with a comment saying why,
   as worker-feedback's has). Check that a union merge of two rows added at the same spot gives a table that still
   renders (no blank line or marker between rows).
2. `docs/dependency-map.md`: a conflict in it is settled by rebuilding it with `tools/dependency_map.py` after the
   rest of the merge, the way `BOARD.md`'s job table is; if that is the only conflict, the merge goes on without
   stopping. Why: a generated file has one right answer, and it's the generator's.
3. `*.patch -text` in `.gitattributes` (comment: a patch must keep the line endings of the files it changes), and
   re-save the two H349 patches with CRLF body lines as above. Check each with `git apply --check` against FreeCAD
   main in `/Users/Will/fc-scratch/src` (outside this repository; read-only: don't apply, switch branches, stash or
   build there: William's PR branch `headless-undo-preference` is checked out and in use). If `--check` there reports
   the change is already applied (the PR branch has the smaller patch), check against `git show origin/main:<file>`
   copies in a scratch folder instead.
4. `docs/integrator.md`'s Traps: one line saying which shared files now settle themselves.

Checks: `tools/test_integrate.py`: two branches that each add a probe row and each change the dependency map merge
one after the other without stopping, and the map equals a fresh build; plant the fault (no union, no rebuild) first
and see them stop. `python3 tools/job.py test`.

Response — sonnet-coder (Claude, claude-cedar-1210-124414), 2026-12-10:
Branch claude/h418-merge-settles-indexes, commit 6fdc11fe. `.gitattributes`: `probes/README.md merge=union` and
`*.patch -text`, each with a comment. `integrate.py settle_conflicts`: a conflict in `docs/dependency-map.md` is
rebuilt with `dependency_map.render_map` after every other conflict is settled (and only if none is left), then the
merge goes on; module docstring says so. Patches: re-saved with CRLF body lines per file, by the endings of FreeCAD
main's own copy; `git apply --check` against `/Users/Will/fc-scratch/src` failed in TestDocument.py (the PR branch
already holds the change), so I checked against `git show origin/main:<file>` copies in a scratch folder: both
apply, and the old LF copies fail there. `docs/integrator.md` Traps: one line naming the shared files that settle
themselves. Verified: tools/test_integrate.py 6c: two branches each adding a probe row and a tools/ file (so each
changes the map) merge one after the other with no stop, rows adjacent with no blank line or marker, map equal to a
fresh build, nothing left staged; with the old integrate.py planted back those 3 checks fail; two further checks keep
the faults planted (no union line, no rebuild) and see the merge stop. INTEGRATE TESTS 129 passed; quick test passed.
Changed from the brief: it said add `\r` to every body line, as the integrator did; I added it only for files that
are CRLF on FreeCAD main; `src/App/Document.pyi` (in undo-stack-size.patch) is LF there, so its hunk with `\r`
would not apply.
Result: 6fdc11fe; INTEGRATE TESTS 129 passed, quick test passed; probe table settles by union, dependency map by rebuild, the H349 patches apply to FreeCAD main again.
