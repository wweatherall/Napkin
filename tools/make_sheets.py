#!/usr/bin/env python3
"""Draw a model's sheets as PNGs to a folder, the way File > Drawing does (H792).

  python3 tools/make_sheets.py <model.FCStd> <folder> [--paper letter]

The model is copied first, so the file you name is never written. The code drawn with is this checkout's.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parent.parent
FREECAD_CMD = os.environ.get("FREECAD", "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")
INSIDE = "NAPKIN_SHEETS_IN"          # set for the copy of this script freecadcmd runs: {"tmp", "model"}


def _inside_freecad(cfg):
    """In FreeCAD: write what drawing.py reads (the boards, meshes and views) beside the copied model."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(REPO / "worker"))
    from session import Session

    with closing(Session(cfg["model"])) as s:
        s.export(cfg["tmp"])
        s.write_views(cfg["tmp"])
    Path(cfg["tmp"], "views.done").touch()      # freecadcmd can exit 0 after an exception


def make_sheets(model, out, paper="letter"):
    """Draw `model` into `out`; returns the sheets' paths."""
    with tempfile.TemporaryDirectory(prefix="napkin-sheets-") as tmp:
        copy = os.path.join(tmp, os.path.basename(model))
        shutil.copy2(model, copy)
        run = subprocess.run([FREECAD_CMD, "-u", os.path.join(tmp, "user.cfg"), "-s", os.path.join(tmp, "system.cfg"),
                              os.path.abspath(__file__)], capture_output=True, text=True,
                             env={**os.environ, INSIDE: json.dumps({"tmp": tmp, "model": copy})})
        if not os.path.exists(os.path.join(tmp, "views.done")):
            raise RuntimeError(f"FreeCAD couldn't read the model (exit {run.returncode}):\n{run.stdout}{run.stderr}")
        python = os.path.join(os.path.dirname(FREECAD_CMD), "python")
        drawn = os.path.join(tmp, "sheets")
        run = subprocess.run([python, str(REPO / "worker" / "drawing.py"), tmp, copy, f"--paper={paper}",
                              f"--sheets-dir={drawn}"], capture_output=True, text=True)
        sheets = sorted(Path(drawn).glob("*.png"))
        if run.returncode or not sheets:
            raise RuntimeError(f"drawing.py failed (exit {run.returncode}):\n{run.stdout}{run.stderr}")
        os.makedirs(out, exist_ok=True)
        return [shutil.copy2(sheet, out) for sheet in sheets]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", help="a Napkin .FCStd file")
    ap.add_argument("out", help="folder for sheet_NN.png (made if missing)")
    ap.add_argument("--paper", default="letter", help="as drawing.py's --paper (default: letter)")
    args = ap.parse_args()
    if not os.path.isfile(args.model):
        ap.error(f"no such model: {args.model}")
    try:
        print("\n".join(map(str, make_sheets(args.model, args.out, args.paper))))
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if os.environ.get(INSIDE):
    _inside_freecad(json.loads(os.environ[INSIDE]))
elif __name__ == "__main__":
    raise SystemExit(main())
