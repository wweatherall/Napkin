#!/usr/bin/env python3
"""Number the window <-> worker protocol at merge time (H643, T422).

A job that changes a message adds docs/protocol-pending/<job>.md (one line: what changed) and never touches the number.
  python3 tools/number_protocol.py            print the version (base + pending files)
  python3 tools/number_protocol.py --apply    the merge tool runs this after merging a branch: each pending file becomes
                                              the next version (in file-name order), a line in docs/protocol-archive.md's
                                              history, and serve.py's PROTOCOL_BASE goes up by the same count
  --root DIR  work on another checkout (tests)
"""
import argparse
import re
import sys
from pathlib import Path

SERVE = "worker/serve.py"
PENDING = "docs/protocol-pending"
ARCHIVE = "docs/protocol-archive.md"
HISTORY = "## Version history, from protocol 89"  # the archive already holds this heading
BASE = re.compile(r"^PROTOCOL_BASE = (\d+)$", re.M)


def base(root):
    return int(BASE.search((Path(root) / SERVE).read_text()).group(1))


def pending(root):
    return sorted((Path(root) / PENDING).glob("*.md")) if (Path(root) / PENDING).is_dir() else []


def apply(root):
    """Number the pending files; returns [(version, job, note)] (empty when none, and nothing changes)."""
    root = Path(root)
    files = pending(root)
    if not files:
        return []
    n = base(root)
    done = []
    for f in files:
        n += 1
        done.append((n, f.stem, " ".join(f.read_text().split())))
    serve = root / SERVE
    serve.write_text(BASE.sub(f"PROTOCOL_BASE = {n}", serve.read_text(), count=1))
    arc = root / ARCHIVE
    text = arc.read_text()
    if HISTORY not in text:
        text = text.rstrip("\n") + f"\n\n{HISTORY}\n\nOne line per version, written by tools/number_protocol.py at merge (H643).\n\n"
    text = text.rstrip("\n") + "\n" + "".join(f"- {v} ({job}): {note}\n" for v, job, note in done)
    arc.write_text(text)
    for f in files:
        f.unlink()
    return done


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args(argv)
    if a.apply:
        for v, job, note in apply(a.root):
            print(f"protocol {v} ({job}): {note}")
        return 0
    print(base(a.root) + len(pending(a.root)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
