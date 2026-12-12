#!/usr/bin/env python3
"""Queue a job with its draft in one step (C13: draft before it goes on the board). Integrator, on main.

  python3 tools/QUEUE_A_JOB.py "what the job does" --covers "files" --slug short-name
        [--follow-up ANCHOR]... [--after "the 2026-11-29 mutation run"] [--trailer "Co-Authored-By: ..."]... [--no-push]

Adds the Work list item (RECORD_A_DECISION.py), writes docs/proposals/<ID>-<slug>.md as a stub to fill in (kept if
it exists), and commits both, then pushes."""
import argparse
import os
import re
import subprocess
import sys

import follow_ups
from staged_text import read_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def item_id(output):
    """The new item's ID from log.py's printed row ("| T187 | ... |")."""
    m = re.search(r"\|\s*(T\d+)\s*\|", output)
    return m.group(1) if m else None


def stub(tid, text, after):
    first = text.split(";")[0].strip()
    return (f"# {tid}: {first} (draft)\n\n{text}\n\n"
            "## What changes\n\n## Examples\n\n## Checks\n\n"
            + (f"Queued after {after}.\n" if after else ""))


def message(tid, slug, trailers):
    lines = [f"{tid}: queue {slug.replace('-', ' ')}, with its draft"]
    return "\n".join(lines + ([""] + trailers if trailers else [])) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("text")
    ap.add_argument("--covers", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--follow-up", action="append", default=[], help="close this open follow-up anchor")
    ap.add_argument("--after", default="")
    ap.add_argument("--trailer", action="append", default=[])
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args(argv)
    git = lambda *x: subprocess.run(["git", "-C", ROOT, *x], capture_output=True, text=True)
    if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
        print("QUEUE_A_JOB: run it on main (IDs are numbered there)"); return 1
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0:
        # Its commit would take the open merge with it, unchecked and pushed (H509, 2026-12-12).
        print("QUEUE_A_JOB: a merge is open on main (a failed gate leaves one): finish or abort it first"); return 1
    anchors = {name.removeprefix("^") for name in a.follow_up}
    if anchors:
        _, found = follow_ups.close(read_index(ROOT, follow_ups.FILE), anchors)
        if missing := anchors - found:
            print(f"QUEUE_A_JOB: no open follow-up for {', '.join(sorted(missing))}"); return 1
    draft = f"docs/proposals/{{ID}}-{a.slug}.md"
    result = f"queued{': after ' + a.after if a.after else ''}; draft {draft}"
    if anchors:
        result += "; closes follow-up " + ", ".join(sorted(anchors))
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "RECORD_A_DECISION.py"), "T", a.text,
                          "--covers", a.covers, "--result", result], capture_output=True, text=True, cwd=ROOT)
    tid = item_id(out.stdout)
    if out.returncode or not tid:
        print(out.stdout + out.stderr); return 1
    work = os.path.join(ROOT, "03_Past_Decisions", "work", f"{tid}.md")
    with open(work) as f:
        body = f.read()
    with open(work, "w") as f:
        f.write(body.replace("{ID}", tid))
    path = os.path.join(ROOT, draft.replace("{ID}", tid))
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(stub(tid, a.text, a.after))
    staged = git("add", "03_Past_Decisions", path)
    if staged.returncode:
        print(staged.stderr); return 1
    follow_ups.close_staged(ROOT, anchors)
    c = subprocess.run(["git", "-C", ROOT, "-c", "core.hooksPath=.githooks", "commit", "-q", "-F", "-"],
                       input=message(tid, a.slug, a.trailer), capture_output=True, text=True)
    if c.returncode:
        print(c.stdout + c.stderr); return 1
    if not a.no_push and git("push", "-q").returncode:
        print(f"{tid} committed but not pushed"); return 1
    print(f"{tid} queued: {os.path.relpath(path, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
