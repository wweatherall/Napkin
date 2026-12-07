#!/usr/bin/env python3
"""Run a FreeCAD probe script with isolated -u/-s config and plain traceback reporting.

Usage:
    python3 tools/freecad_probe.py <script.py> [-- <script-args>...]
    python3 tools/freecad_probe.py --gui <image.png> <script.py> [-- <script-args>...]
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FREECAD_CMD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
FREECAD_GUI = "/Applications/FreeCAD.app/Contents/Resources/bin/freecad"


def extract_first_traceback(text):
    """Return the first Python traceback block from combined FreeCAD output, or None."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("Traceback (most recent call last):"):
            end = i + 1
            while end < len(lines):
                cur = lines[end]
                if not cur:
                    break
                if cur.startswith((" ", "\t", "  File ", "During handling of", "The above exception")):
                    end += 1
                    continue
                # Exception line: e.g. "ValueError: ..." or "<class 'NameError'>: ..."
                if re.match(r"^(?:[A-Za-z_][A-Za-z0-9_.]*|<class '[^']+'>)(?::.*)?$", cur):
                    end += 1
                    # Could be chained exception immediately after
                    if end < len(lines) and lines[end].startswith(("During handling of", "The above exception")):
                        end += 1
                        continue
                    break
                break
            return "\n".join(lines[i:end])
    return None


def _build_wrapper(script_path, script_args, gui_image, width, height, status_file):
    return f"""import os, runpy, sys, traceback

_SCRIPT = {str(script_path)!r}
_ARGS = {list(script_args)!r}
_GUI_IMAGE = {str(gui_image) if gui_image else None!r}
_WIDTH = {int(width)!r}
_HEIGHT = {int(height)!r}
_STATUS = {str(status_file)!r}


def _write_status(code):
    try:
        with open(_STATUS, "w", encoding="utf-8") as fh:
            fh.write(str(code))
    except OSError:
        pass


def _quit_gui(code):
    try:
        from PySide6 import QtCore, QtWidgets
        app = QtWidgets.QApplication.instance()
        if app is not None:
            QtCore.QTimer.singleShot(50, app.quit)
            return
    except Exception:
        pass
    os._exit(code)


def _run_probe():
    sys.argv = [_SCRIPT, *_ARGS]
    script_dir = os.path.dirname(_SCRIPT)
    if script_dir and script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    rc = 0
    try:
        runpy.run_path(_SCRIPT, run_name="__main__")
    except SystemExit as exc:
        if isinstance(exc.code, int):
            rc = exc.code
        elif exc.code is not None:
            print(exc.code, file=sys.stderr)
            rc = 1
    except BaseException:
        traceback.print_exc()
        rc = 1

    if _GUI_IMAGE and rc == 0:
        try:
            import FreeCADGui
            doc = FreeCADGui.activeDocument()
            if doc is None:
                raise RuntimeError("no active FreeCADGui document for --gui saveImage")
            view = doc.activeView()
            if view is None:
                raise RuntimeError("no activeView() on active FreeCADGui document")
            os.makedirs(os.path.dirname(os.path.abspath(_GUI_IMAGE)), exist_ok=True)
            view.saveImage(_GUI_IMAGE, _WIDTH, _HEIGHT, "Current")
        except BaseException:
            traceback.print_exc()
            rc = 1

    _write_status(rc)
    if _GUI_IMAGE:
        _quit_gui(rc)
    elif rc != 0:
        sys.exit(rc)


if _GUI_IMAGE:
    try:
        import builtins
        import FreeCAD
        import FreeCADGui
        builtins.App = FreeCAD
        builtins.Gui = FreeCADGui
        from PySide6 import QtCore
        QtCore.QTimer.singleShot(100, _run_probe)
    except Exception:
        _run_probe()
else:
    _run_probe()
"""


def run_probe(script, script_args=(), gui_image=None, width=1280, height=800, timeout=120):
    """Run a probe script in freecadcmd (or freecad --gui) with isolated -u/-s config."""
    script_path = Path(script).resolve()
    if not script_path.is_file():
        print(f"freecad_probe: script not found: {script}", file=sys.stderr)
        return 2

    binary = FREECAD_GUI if gui_image else FREECAD_CMD
    if not Path(binary).is_file():
        print(f"freecad_probe: FreeCAD binary not found: {binary}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="freecad-probe-") as tmpdir:
        tmp = Path(tmpdir)
        user_cfg = tmp / "user.cfg"
        sys_cfg = tmp / "system.cfg"
        status_file = tmp / "status.txt"
        wrapper = tmp / "probe_wrapper.py"
        wrapper.write_text(
            _build_wrapper(script_path, script_args, gui_image, width, height, status_file),
            encoding="utf-8",
        )
        cmd = [binary, "-u", str(user_cfg), "-s", str(sys_cfg), str(wrapper)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            out = "".join(
                x.decode("utf-8", "replace") if isinstance(x, bytes) else (x or "")
                for x in (exc.stdout, exc.stderr)
            )
            if out:
                print(out, end="" if out.endswith("\n") else "\n")
            print(f"freecad_probe: timed out after {timeout} s", file=sys.stderr)
            return 124

        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        tb = extract_first_traceback(combined)
        rc = proc.returncode
        if status_file.is_file():
            try:
                rc = int(status_file.read_text(encoding="utf-8").strip())
            except ValueError:
                pass
        if tb:
            # Print non-traceback stdout lines if any, then print the first traceback plainly.
            if proc.stdout:
                print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
            print(tb, file=sys.stderr)
            return rc if rc != 0 else 1

        if proc.stdout:
            print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
        if proc.stderr:
            print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n", file=sys.stderr)
        return rc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("script", help="Path to the Python probe script")
    parser.add_argument("script_args", nargs=argparse.REMAINDER,
                        help="Optional arguments passed to the probe script")
    parser.add_argument("--gui", metavar="IMAGE_PATH",
                        help="Open FreeCAD GUI, run script, save activeView().saveImage to IMAGE_PATH, and quit")
    parser.add_argument("--width", type=int, default=1280, help="Image width for --gui (default: 1280)")
    parser.add_argument("--height", type=int, default=800, help="Image height for --gui (default: 800)")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout in seconds (default: 120)")
    args = parser.parse_args(argv)
    extra = list(args.script_args)
    if extra and extra[0] == "--":
        extra = extra[1:]
    return run_probe(args.script, extra, gui_image=args.gui, width=args.width, height=args.height,
                     timeout=args.timeout)


if __name__ == "__main__":
    sys.exit(main())
