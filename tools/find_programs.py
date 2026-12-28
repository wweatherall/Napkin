"""The one place that knows where FreeCAD and Godot are, on a Mac and on Linux.

  from find_programs import freecad, godot      Python tools and tests
  . tools/find_programs.sh                      shell scripts: sets FC and GD
  python3 tools/find_programs.py                prints both, for the shell

NAPKIN_FREECAD and NAPKIN_GODOT name a program outright. Otherwise the first that exists: the Mac's apps, a copy unpacked in
~/dev (freecad-<version>/usr/bin/freecadcmd, godot-<version>/godot; the newest version), then the system's own.
With none installed the answer is the Mac's path, so the error names a program. viewport/worker_process.gd
(find_freecad) looks in the same places for the app.
"""
import os
from pathlib import Path
import re
import shutil

MAC_FREECAD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
MAC_GODOT = "/Applications/Godot.app/Contents/MacOS/Godot"


def _newest_first(paths):
    return sorted(paths, key=lambda path: [int(n) for n in re.findall(r"\d+", str(path))], reverse=True)


def _find(variable, mac, unpacked, names):
    if os.environ.get(variable):
        return os.environ[variable]
    places = [mac, *map(str, _newest_first((Path.home() / "dev").glob(unpacked)))]
    places += [found for found in map(shutil.which, names) if found]
    return next((place for place in places if os.access(place, os.X_OK)), mac)


def freecad():
    """FreeCAD's command-line program; `python` and the windowed `freecad` are beside it."""
    return _find("NAPKIN_FREECAD", MAC_FREECAD, "freecad-*/usr/bin/freecadcmd", ("freecadcmd", "FreeCADCmd"))


def godot():
    return _find("NAPKIN_GODOT", MAC_GODOT, "godot-*/godot", ("godot",))


if __name__ == "__main__":
    print(freecad())
    print(godot())
