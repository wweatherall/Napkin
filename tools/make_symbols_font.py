"""viewport/fonts/symbols.ttf: the signs Napkin's texts use (✓ ⌥ ●) cut out of DejaVu Sans, for a page, which can't borrow
the system's fonts. Run it with FreeCAD's python (it has fonttools) when a text gains a new sign:
    <FreeCAD>/Resources/bin/python tools/make_symbols_font.py"""
import glob
import os

import matplotlib
from fontTools import subset
from fontTools.ttLib import TTFont

here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
source = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data/fonts/ttf/DejaVuSans.ttf")
texts = glob.glob(here + "/viewport/*.gd") + glob.glob(here + "/viewport/tools/*.gd") + glob.glob(here + "/worker/*.py")
signs = {c for path in texts if not os.path.basename(path).startswith("test_") for c in open(path, encoding="utf-8").read() if ord(c) > 126}
missing = sorted(c for c in signs if ord(c) not in TTFont(source).getBestCmap())
subset.main([source, "--text=" + "".join(sorted(signs)), "--output-file=" + here + "/viewport/fonts/symbols.ttf", "--layout-features="])
print(len(signs), "signs; not in DejaVu Sans:", " ".join(missing) or "none")
