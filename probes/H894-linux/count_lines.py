"""H894: the app's lines whose words (string literals, not comments or docstrings) name a Mac's key, Finder or the Mac.

  python3 probes/H894-linux/count_lines.py [checkout]     prints each line, then the count; comments are counted apart
"""
import re
import sys
from pathlib import Path

NAMES = re.compile(r"Option\b(?!Button|Strip)|⌥|⌘|\bCmd\b|Finder|\bMac\b|Applications folder")
STRINGS = re.compile(r'"""|"(?:\\.|[^"\\])*"')
root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[2]) / "viewport"
said, noted = [], 0
for path in sorted(root.rglob("*.gd")):
    name = path.relative_to(root).as_posix()
    if name.startswith(("tests", "test_")):
        continue
    in_doc = False
    for number, line in enumerate(path.read_text().splitlines(), 1):
        was_doc, quotes = in_doc, line.count('"""')
        in_doc = in_doc ^ (quotes % 2 == 1)
        words = "" if was_doc or quotes else " ".join(STRINGS.findall(re.sub(r"(?<!\")#[^\"]*$", "", line)))
        if NAMES.search(words):
            said.append(f"viewport/{name}:{number}: {line.strip()[:150]}")
        elif NAMES.search(line):
            noted += 1
print("\n".join(said))
print(f"{len(said)} lines say one to the person; {noted} more are comments or docstrings; {len({s.split(':')[0] for s in said})} files say one")
