### H527 — A FreeCAD left behind crashes in the background and shows a macOS crash report

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: small

Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's bundle `2026-12-12 140026` ("this showed up in the background; I don't know what it's from"): its
note is a macOS crash report, FreeCAD [19505], "Parent Process: Exited process [19453]", SIGABRT from an uncaught C++
exception (`__cxa_throw` → `std::terminate`) on the main thread; P107, G09.

Touches: worker/serve.py, worker/save_check.py, worker/drawing.py, viewport/worker_process.gd, viewport/render_export.gd,
viewport/menus.gd, tools/render.py, viewport/test_render_export.gd, worker/test_drawing.py, worker/test_link_composite.py

Request:
1. Find which FreeCAD Napkin starts can outlive its parent (the worker, the save check's own freecadcmd, the drawing's
   python, an export) and what throws when it does: the full report is in the bundle's note.txt; worker.log and
   godot.log beside it show what ran at that time.
2. Children stop cleanly with their parent: no FreeCAD left running, and none that ends in a crash report the user
   sees. A child that fails says so in the worker log.
3. A check that starts the child, kills its parent, and finds it gone without a crash.

Result line: which process it was, why it crashed, and the fix.

Response:
It wasn't the worker. The report's call stack is the full FreeCAD GUI (`Gui::MainWindow::delayedStartup` → `quit`),
and only `tools/freecad_probe.py --gui` starts that. Its probe quit through `app.quit`, and FreeCAD's Qt/PySide
teardown then throws (`recursive_mutex::lock` in Shiboken during static destruction, `std::terminate`, SIGABRT),
which macOS shows as a crash report; the probe's Python parent had already exited, so it showed up "in the
background". Fix: the probe leaves with `os._exit` once its answer is written (no teardown), and its wrapper, like the
save check's freecadcmd (`save_check.exit_with_parent`), exits when its parent changes. The worker, drawing python and
exports don't start FreeCAD GUIs; the worker already stops its check on exit. A failed check now logs its exit code.
`worker/test_orphans.py` starts a probe, kills its parent hard, and finds FreeCAD gone (fails without the watchdog).
Quick test: viewport 1286 green; the inventory test needed the new test registered (done).

Result: tools/freecad_probe.py --gui, quitting through Qt teardown (a PySide mutex throws at exit) → now exits directly and with its parent; same watchdog in the save check.
