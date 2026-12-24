H804: does a model saved before H804 change on open, and does its leftover triangle still show?

Saved with main (fb0dbe1a) from William's bundle 2026-12-24 005056, then opened with H804's code:
- FreeCAD (`open_old.py`): opens unchanged: Lines r5, r6, r7 and the r7 outline face are still in the file. Undoing back
  to before the pull keeps them; redoing the pull (now H804's code) removes them: `lines []`.
- Window (`open_old.gd`, `branch-old-model.png`): the triangle no longer shows (`loose_lines=[]`), since the window works
  its drawings out from the ops. So until that pull is undone and redone, FreeCAD holds three loose lines the window
  doesn't show.

Rerun (OUT a scratch path, BUNDLE the 005056 folder, MAIN a checkout of main):

    ROOT="$MAIN" H804_OUT="$OUT" H804_BUNDLE="$BUNDLE" python3 tools/freecad_probe.py probes/H804-old-model/save_old.py
    ROOT="$PWD" H804_OUT="$OUT" python3 tools/freecad_probe.py probes/H804-old-model/open_old.py
    cp probes/H804-old-model/open_old.gd viewport/tests/quick/h804_old.gd
    H804_OLD="$OUT" H804_BUNDLE="$BUNDLE" H804_TAG=branch tools/quicktest.sh --section h804_old --shots="$PWD/probes/H804-old-model"
    rm -f viewport/tests/quick/h804_old.gd viewport/tests/quick/h804_old.gd.uid
