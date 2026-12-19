#!/usr/bin/env python3
"""List sentences written in two or more of the guides (H423; C06: one spot per idea).

Each guide is split into sentences: fenced code is dropped, wrapped lines are joined, and a heading, bullet, table
row or blank line ends a paragraph. A sentence is compared as its words, lowercased with punctuation dropped; one
shorter than --min-words words (default 6) is left out. Two sentences in different guides match when their words are
the same, or when difflib's ratio over the two word lists is at least --ratio (default 0.8: about four words in five
shared, in the same order). Each match prints both places as file:line.

It also reports numeric values written next to a tunable name. The report is advisory.

Usage: python3 tools/check_guide_overlap.py [--ratio R] [--min-words N] [guide ...]
"""
import argparse
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ("AGENTS.md", "BOARD.md", "docs/testing.md", "worker/CLAUDE.md",
          "viewport/CLAUDE.md", "viewport/tools/CLAUDE.md", "docs/protocol.md", "tools/README.md")
BREAK = re.compile(r"^\s*(#|[-*+] |\d+[.)] |\||>|$)")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
WORD = re.compile(r"[a-z0-9_]+")


def sentences(text):
    """(line, sentence) for each sentence of a guide's text, line counted from 1."""
    found, para, start, fenced = [], [], 0, False

    def flush():
        if para:
            joined = " ".join(para)
            for piece in SENTENCE_END.split(joined):
                if piece.strip():
                    found.append((start, piece.strip()))
            para.clear()

    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            flush()
            fenced = not fenced
            continue
        if fenced:
            continue
        if BREAK.match(line):
            flush()
            line = re.sub(r"^\s*(#+|[-*+]|\d+[.)]|>)\s*", "", line)
            if not line.strip():
                continue
        if not para:
            start = n
        para.append(line.strip())
    flush()
    return found


def words(sentence):
    return tuple(WORD.findall(sentence.lower()))


def overlaps(guides, ratio=0.8, min_words=6):
    """[(score, (file, line, sentence), (file, line, sentence))] for sentences matched across guides."""
    items = []
    for name in guides:
        path = ROOT / name
        if not path.exists():
            continue
        for line, s in sentences(path.read_text()):
            w = words(s)
            if len(w) >= min_words:
                items.append((name, line, s, w, Counter(w)))
    found = []
    for i, (fa, la, sa, wa, seta) in enumerate(items):
        for fb, lb, sb, wb, setb in items[i + 1:]:
            if fa == fb:
                continue
            if wa == wb:
                found.append((1.0, (fa, la, sa), (fb, lb, sb)))
                continue
            # ratio <= 2*min/(la+lb) and <= 2*|common words, counted with repeats|/(la+lb): cheap bounds before difflib.
            if 2 * min(len(wa), len(wb)) < ratio * (len(wa) + len(wb)):
                continue
            if 2 * sum((seta & setb).values()) < ratio * (len(wa) + len(wb)):
                continue
            r = SequenceMatcher(None, wa, wb, autojunk=False).ratio()
            if r >= ratio:
                found.append((r, (fa, la, sa), (fb, lb, sb)))
    found.sort(key=lambda m: (-m[0], m[1][0], m[1][1]))
    return found


class Tunable:
    def __init__(self, name, file):
        self.name, self.file = name, file


def tunable_rows(root=ROOT):
    """The tunables named in the decision log's generated Tunables table (its Setting and File columns)."""
    log = root / "03_Past_Decisions" / "decision-log.md"
    rows, inside = [], False
    for line in (log.read_text().splitlines() if log.is_file() else ()):
        if line.startswith("## "):
            inside = line.strip() == "## Tunables"
        elif inside and line.startswith("| ") and not line.startswith(("| Setting ", "|---")):
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
            if len(cells) >= 4:
                rows.append(Tunable(cells[0], cells[3]))
    return rows


def copied_values(guides, rows):
    """Find likely numeric copies next to known names, including stale numbers."""
    number = r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?\b"
    unit = r"(?:ms|seconds?|secs?|s|minutes?|mins?|mm|px|pixels?|lanes?|degrees?|jobs?)\b|%"
    patterns = []
    for row in rows:
        setting = rf"(?<![\w.])`?{re.escape(row.name)}`?(?![\w.])"
        after = rf"{setting}\s*(?:[(=:,]|(?:is|defaults? to|to|at)\s+)\s*`?{number}"
        before = rf"{number}\s*(?:{unit})?\s*\((?:tunable\s+)?{setting}"
        patterns.append((row, re.compile(rf"{after}|{before}", re.IGNORECASE)))
    for name in guides:
        path = ROOT / name
        if not path.is_file():
            continue
        fenced = False
        for line, text in enumerate(path.read_text().splitlines(), 1):
            if text.lstrip().startswith("```"):
                fenced = not fenced
            elif not fenced:
                for row, pattern in patterns:
                    if pattern.search(text):
                        yield name, line, row


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--ratio", type=float, default=0.8, help="near-match threshold, 0-1 (default 0.8)")
    ap.add_argument("--min-words", type=int, default=6, help="shortest sentence compared (default 6)")
    ap.add_argument("guides", nargs="*", help=f"guides to compare (default: {', '.join(GUIDES)})")
    args = ap.parse_args(argv)
    guides = args.guides or GUIDES
    found = overlaps(guides, args.ratio, args.min_words)
    for r, (fa, la, sa), (fb, lb, sb) in found:
        print(f"{'same' if r == 1.0 else f'{r:.2f}'}  {fa}:{la}  {fb}:{lb}")
        print(f"    {sa}")
        if sb != sa:
            print(f"    {sb}")
    print(f"{len(found)} sentence(s) found in two guides (ratio >= {args.ratio}, {args.min_words}+ words);"
          " advice only: move each to one spot and point to it.")
    for file, line, row in copied_values(guides, tunable_rows()):
        print(f"{file}:{line}: cite {row.name} by name. Its definition is in {row.file}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
