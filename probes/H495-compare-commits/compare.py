#!/usr/bin/env python3
"""Does a refactor leave the same FreeCAD document? Runs tests on two commits and compares every object property
after every call of the methods you name, and the CASE lines a script prints.

    compare.py <old> <new> --methods deletion.DeleteActions.op_delete[,...] [--out <dir>] <script> [<script> ...]

A script is a path in the repo (worker/test_draft_arrays.py), or one on disk such as delete_cases.py, with its
arguments after it in the same quoted word: "worker/test_scenario.py --deep". Both commits are unpacked with
`git archive`, so nothing is checked out. The methods must take (self, op). Exit 1 on any difference."""
import argparse
import collections
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from itertools import zip_longest

FC = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
HERE = os.path.dirname(os.path.abspath(__file__))
SUMMARY = re.compile(r"^[A-Z][A-Z -]* TESTS: .*", re.M)


def start(root, out, words, methods):
    script = os.path.join(root, words[0]) if os.path.exists(os.path.join(root, words[0])) else os.path.abspath(words[0])
    os.makedirs(out + ".tmp")
    env = dict(os.environ, COMPARE_ROOT=root, COMPARE_OUT=out + ".jsonl", COMPARE_METHODS=methods,
               COMPARE_SCRIPT=script, COMPARE_ARGS=json.dumps(words[1:]), TMPDIR=out + ".tmp", TESTDIR=out + ".tmp")
    log = open(out + ".log", "w")
    return subprocess.Popen([FC, "-u", out + ".user.cfg", "-s", out + ".system.cfg", os.path.join(HERE, "dump.py")],
                            cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)


def records(out):
    """Every call's record, with that run's own temporary paths taken out."""
    if not os.path.exists(out + ".jsonl"):
        return []
    return [json.loads(line.replace(out + ".tmp", "TMP")) for line in open(out + ".jsonl")]


def normal(v):
    """A temporary folder's random name differs between any two runs."""
    return re.sub(r"TMP/[^/\"' ]*", "TMP", json.dumps(v))


def differences(old, new):
    found = collections.Counter()
    for a, b in zip(old, new):
        for key in ("method", "op", "result", "raised"):
            if normal(a.get(key)) != normal(b.get(key)):
                found[f"call {key}"] += 1
        if set(a["objects"]) != set(b["objects"]):
            found["object names"] += 1
        for name in set(a["objects"]) & set(b["objects"]):
            p, q = a["objects"][name], b["objects"][name]
            for key in set(p) | set(q):
                if normal(p.get(key)) != normal(q.get(key)):
                    found[f"{p['TypeId']}.{key}"] += 1
    return found


def printed(out):
    """What the script printed about its cases, for answers no method's document shows (H497: names, panel values)."""
    with open(out + ".log", errors="replace") as f:
        return [normal(m[0].replace(out + ".tmp", "TMP")) for line in f if (m := re.search("CASE .*", line))]   # after FreeCAD's progress


def reordered(old, new):
    """Calls after which the same objects are listed in another order. Two runs of one commit do this too (H495: 7 of
    the scenarios' 81 deletes), so it is a note, not a difference."""
    return sum(list(a["objects"]) != list(b["objects"]) and set(a["objects"]) == set(b["objects"])
               for a, b in zip(old, new))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--methods", required=True)
    ap.add_argument("--out")
    ap.add_argument("scripts", nargs="+")
    args = ap.parse_args()
    if args.out is not None:
        os.makedirs(args.out, exist_ok=True)
    base = os.path.realpath(tempfile.mkdtemp(prefix="compare-", dir=args.out))
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    for side in ("old", "new"):
        os.makedirs(f"{base}/{side}")
        tar = subprocess.run(["git", "-C", top, "archive", getattr(args, side)], capture_output=True, check=True).stdout
        subprocess.run(["tar", "x", "-C", f"{base}/{side}"], input=tar, check=True)
    bad = False
    for i, text in enumerate(args.scripts):
        words = shlex.split(text)
        outs = {side: f"{base}/{side}-{i}" for side in ("old", "new")}
        runs = [start(f"{base}/{side}", outs[side], words, args.methods) for side in outs]
        exits = [r.wait() for r in runs]
        old, new = (records(outs[side]) for side in outs)
        found = differences(old, new)
        lines = [printed(outs[side]) for side in outs]
        case_changes = [(n, a, b) for n, (a, b) in enumerate(zip_longest(*lines), 1) if a != b]
        if case_changes:
            found["printed CASE lines"] = len(case_changes)
        summaries = [SUMMARY.findall(open(outs[side] + ".log", errors="replace").read()) for side in outs]
        same = not found and len(old) == len(new) and exits[0] == exits[1] and summaries[0] == summaries[1]
        bad |= not same or not old
        print(f"{'SAME' if same else 'DIFFERENT'}  {text}: {len(old)} and {len(new)} calls, {len(lines[0])} CASE lines, "
              f"{sum(len(r['objects']) for r in old)} objects, {sum('raised' in r for r in old)} raised, exits {exits}, "
              f"{summaries[0]} {summaries[1]}" + ("" if old else "  (the methods were never called)"), flush=True)
        if n := reordered(old, new):
            print(f"    note: {n} calls list the same objects in another order; compare <old> with itself to see if that's noise")
        for what, n in found.most_common(20):
            print(f"    {n:5d}  {what}")
        for n, old_line, new_line in case_changes[:20]:
            before = json.loads(old_line) if old_line is not None else "<missing>"
            after = json.loads(new_line) if new_line is not None else "<missing>"
            print(f"    CASE line {n}\n      old: {before}\n      new: {after}")
        if len(case_changes) > 20:
            print(f"    {len(case_changes) - 20} more CASE differences in the logs")
    print(f"logs and dumps: {base}")
    sys.exit(bad)


if __name__ == "__main__":
    main()
