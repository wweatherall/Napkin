#!/usr/bin/env python3
"""Find the quick-test section a name belongs to (H866), for tools/quicktest.sh --section and --lane-of.

  python3 tools/quick_section.py [--lane] <name>[:<func>]

<name> is a section file in viewport/tests/quick/, one of its functions, or the [name] a failed check prints (the
_fresh model it ran on). Prints <section>, or <section>:<func> when the name is a function that can run alone.
--lane prints the section only: a lane runs whole."""
import difflib
from pathlib import Path
import re
import sys

QUICK = Path(__file__).resolve().parent.parent / "viewport/tests/quick"


def find(want):
    """(section, function or None) for a name, or None."""
    want, _, func = want.partition(":")
    if want and (QUICK / f"{want}.gd").is_file():
        return want, func or None
    if not want or func:
        return None
    for path in sorted(QUICK.glob("*.gd")):
        text = path.read_text(encoding="utf-8")
        for chunk in re.split(r"^(?=func )", text, flags=re.M):
            head = re.match(r"func (\w+)\((.*?)\)", chunk)
            if not head:
                continue
            if head[1] in (want, "_" + want) or f'_fresh("{want}"' in chunk:
                alone = not head[2] and head[1] != "run" and ("_fresh(" in chunk or "_start(" in chunk)
                return path.stem, head[1] if alone else None
        if f'"{want}"' in text:
            return path.stem, None
    return None


def main(argv):
    lane = argv[:1] == ["--lane"]
    want = (argv[lane:] or [""])[0]
    found = find(want)
    if found:
        print(found[0] if lane or not found[1] else ":".join(found))
        return 0
    want = want.split(":")[0]
    names = sorted(p.stem for p in QUICK.glob("*.gd"))
    close = difflib.get_close_matches(want, names, n=5, cutoff=0.4)
    print(f"quicktest: no such section '{want}'; " + (f"close names: {', '.join(close)}" if close
          else f"sections: {', '.join(names)}"), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
