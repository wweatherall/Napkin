#!/usr/bin/env python3
"""A probe (T197): list near-identical runs of code in the app, in worker/*.py and viewport/**/*.gd.

Lines are compared as tokens: whitespace and comments dropped, names, strings and numbers each collapsed
to one mark, so a copy with renamed variables still matches. `same` in the output is the share of lines
that still match with the names kept: high means a plain copy, low often means only the shape is alike.

Usage: python3 tools/find_duplicates.py [--min N] [--by lines|same] [--top N]
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEFT_OUT = ("worker/scenario/", "viewport/tests/", "viewport/demos/")
KEYWORDS = set(
    "and as assert async await break class class_name const continue def del elif else enum except "
    "extends false False finally for from func global if import in is lambda match None nonlocal not "
    "null or pass preload raise return self signal static super try true True var void while with "
    "yield".split())
TOKEN = re.compile(
    r'(?P<comment>#[^\n]*)'
    r'|(?P<string>[rbfRBF&^]{0,2}(?:"""(?:\\.|[^\\])*?"""|\'\'\'(?:\\.|[^\\])*?\'\'\''
    r'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'))'
    r'|(?P<name>[A-Za-z_]\w*)'
    r'|(?P<number>\d[\w.]*)'
    r'|(?P<newline>\n)'
    r'|(?P<space>[ \t\r\\]+)'
    r'|(?P<other>->|:=|==|!=|<=|>=|\+=|-=|\*=|/=|\*\*|//|.)')


def app_files():
    found = list(ROOT.glob("worker/*.py")) + list(ROOT.glob("viewport/**/*.gd"))
    for path in sorted(found):
        name = path.relative_to(ROOT).as_posix()
        if name.startswith(LEFT_OUT) or path.name.startswith("test_") or name == "viewport/tests.gd":
            continue
        yield name, path


def normalised(text):
    """[(line number, collapsed, names kept)] for every line that holds code."""
    lines = defaultdict(lambda: ([], []))
    number = 1
    for match in TOKEN.finditer(text):
        kind, value = match.lastgroup, match.group()
        if kind in ("name", "number", "string", "other"):
            collapsed, kept = lines[number]
            kept.append(value)
            if kind == "name" and value not in KEYWORDS:
                collapsed.append("I")
            else:
                collapsed.append({"string": "S", "number": "N"}.get(kind, value))
        number += value.count("\n")
    # A line that is only a string is a docstring or a long literal, not code.
    return [(n, " ".join(c), " ".join(k)) for n, (c, k) in sorted(lines.items()) if c != ["S"]]


def find_runs(files, least):
    """{collapsed run: {(file, first index)}} for each longest run that two places share."""
    windows = defaultdict(list)
    for name, lines in files.items():
        for i in range(len(lines) - least + 1):
            windows[tuple(line[1] for line in lines[i:i + least])].append((name, i))
    runs = defaultdict(set)
    for places in windows.values():
        for x, (a, i) in enumerate(places):
            for b, j in places[x + 1:]:
                one, two = files[a], files[b]
                if i and j and one[i - 1][1] == two[j - 1][1]:
                    continue  # the run starts earlier; found from there
                size = least
                while i + size < len(one) and j + size < len(two) and one[i + size][1] == two[j + size][1]:
                    size += 1
                if a == b:
                    size = min(size, abs(j - i))  # a run must not overlap its own copy
                run = tuple(line[1] for line in one[i:i + size])
                # Tables and declaration blocks repeat one or two shapes: not code to share.
                if size >= least and len(set(run)) >= 3:
                    runs[run].update({(a, i), (b, j)})
    return runs


def classes(files, runs):
    """Longest first; drop a run whose every place sits inside an already kept run."""
    kept, spans = [], []
    for run, places in sorted(runs.items(), key=lambda r: (-len(r[0]), -len(r[1]), sorted(r[1]))):
        size = len(run)
        distinct = []
        for name, i in sorted(places):
            if not distinct or distinct[-1][0] != name or i >= distinct[-1][1] + size:
                distinct.append((name, i))
        covered = any(all(any(n == m and j <= i and i + size <= j + other for m, j in span)
                          for n, i in distinct)
                      for other, span in spans)
        if len(distinct) < 2 or covered:
            continue
        spans.append((size, distinct))
        first = [files[distinct[0][0]][distinct[0][1] + k][2] for k in range(size)]
        same = min(sum(files[n][i + k][2] == first[k] for k in range(size)) for n, i in distinct[1:])
        kept.append((size, same / size, distinct))
    return kept


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--min", type=int, default=6, help="shortest run, in code lines (default 6)")
    parser.add_argument("--by", choices=("lines", "same"), default="lines",
                        help="order: lines that would go if shared, or likeness with names kept")
    parser.add_argument("--top", type=int, default=0, help="print only the first N runs")
    args = parser.parse_args()
    files = {name: normalised(path.read_text()) for name, path in app_files()}
    found = classes(files, find_runs(files, args.min))
    removable = lambda c: c[0] * (len(c[2]) - 1)
    if args.by == "same":
        found.sort(key=lambda c: (-c[1], -removable(c)))
    else:
        found.sort(key=lambda c: (-removable(c), -c[1]))
    duplicated = set()
    for size, _, places in found:
        for name, i in places:
            duplicated.update((name, files[name][i + k][0]) for k in range(size))
    for number, (size, same, places) in enumerate(found[:args.top or None], 1):
        print(f"{number}. {size} lines x {len(places)}, same {same:.0%}")
        for name, i in places:
            print(f"     {name}:{files[name][i][0]}-{files[name][i + size - 1][0]}")
    total = sum(len(lines) for lines in files.values())
    print(f"{len(found)} runs; {len(duplicated)} of {total} code lines are in one "
          f"({len(duplicated) / total:.1%}); {len(files)} files")


if __name__ == "__main__":
    main()
