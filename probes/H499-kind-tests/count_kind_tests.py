#!/usr/bin/env python3
# runner: none
"""Kind tests per worker file (H499; the grep is docs/proposals/worker-kinds.md's, H492).

    probes/H499-kind-tests/count_kind_tests.py [<commit>]

Counts, over the non-test worker/*.py files, the lines that settle "which kind is this?" themselves: `SSRole ==`,
`getattr(.., "SSRole")`, `.TypeId`, `row_kind(`, `is_native_row(`, `SSArrayKind`, `SSKind`; comment-only lines are left out.
With no argument it counts HEAD. With a commit it prints that commit (before) beside HEAD (after) and the change,
so a column job's Result line is this command's output."""
import re
import subprocess
import sys

KIND = re.compile(r"SSRole\s*==|getattr\([^)]*SSRole|\.TypeId|row_kind\(|is_native_row\(|SSArrayKind|SSKind")


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def counts(commit):
    out = {}
    for path in git("ls-tree", "-r", "--name-only", commit, "worker/").split():
        name = path.rsplit("/", 1)[-1]
        if "/" in path[len("worker/"):] or not path.endswith(".py") or name.startswith("test_"):
            continue
        n = sum(1 for line in git("show", f"{commit}:{path}").splitlines()
                if not line.lstrip().startswith("#") and KIND.search(line))
        if n:
            out[path] = n
    return out


def main(argv):
    if len(argv) > 2 or argv[1:] in (["-h"], ["--help"]):
        sys.exit(__doc__)
    after = counts("HEAD")
    if len(argv) == 1:
        for path, n in sorted(after.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"{n:4d}  {path}")
        print(f"{sum(after.values()):4d}  total in {len(after)} files (HEAD)")
        return
    before = counts(argv[1])
    print(f"{'before':>6} {'after':>6}  file  (before = {argv[1]}, after = HEAD)")
    for path in sorted(set(before) | set(after), key=lambda p: (-max(before.get(p, 0), after.get(p, 0)), p)):
        b, a = before.get(path, 0), after.get(path, 0)
        print(f"{b:6d} {a:6d}  {path}" + (f"  ({a - b:+d})" if a != b else ""))
    tb, ta = sum(before.values()), sum(after.values())
    print(f"{tb:6d} {ta:6d}  total ({ta - tb:+d})")


if __name__ == "__main__":
    main(sys.argv)
