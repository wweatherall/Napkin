# runner: python3
"""The merge numbers the protocol version (H643): two branches changing it merge in turn with distinct numbers."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import number_protocol as np_

fails = []
passed = [0]


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {detail}"))
    if ok:
        passed[0] += 1
    else:
        fails.append(name)


def git(root, *a):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                          capture_output=True, text=True)


with tempfile.TemporaryDirectory(prefix="napkin-numproto-") as tmp:
    root = Path(tmp)
    (root / "worker").mkdir(); (root / "docs/protocol-pending").mkdir(parents=True)
    (root / "worker/serve.py").write_text("x = 1\nPROTOCOL_BASE = 88\ny = 2\n")
    (root / "docs/protocol-pending/.keep").write_text("")
    (root / "docs/protocol-archive.md").write_text("# archive\n\n## Version history, from protocol 89\n\nOne line per version.\n\n")
    git(root, "init", "-q", "-b", "main"); git(root, "add", "-A"); git(root, "commit", "-qm", "base")
    for job, note in (("H1", "T1: a new field"), ("H2", "T2: another field")):
        git(root, "checkout", "-q", "-b", job, "main")
        (root / f"docs/protocol-pending/{job}.md").write_text(note + "\n")
        git(root, "add", "-A"); git(root, "commit", "-qm", job)
    git(root, "checkout", "-q", "H1")
    check("a branch's version is main's plus its pending file", np_.base(root) + len(np_.pending(root)) == 89)
    git(root, "checkout", "-q", "main")
    check("main without pending files: apply changes nothing", np_.apply(root) == [] and np_.base(root) == 88)
    for job, want in (("H1", 89), ("H2", 90)):
        r = git(root, "merge", "--no-ff", "-qm", f"merge {job}", job)
        check(f"{job} merges with no conflict", r.returncode == 0, r.stdout + r.stderr)
        done = np_.apply(root)
        check(f"{job} is numbered {want}", [d[0] for d in done] == [want] and np_.base(root) == want, done)
        git(root, "add", "-A"); git(root, "commit", "-qm", f"number {job}")
    arc = (root / "docs/protocol-archive.md").read_text()
    check("history has one line per version", "- 89 (H1): T1: a new field\n- 90 (H2): T2: another field\n" in arc, arc)
    check("no pending file is left", np_.pending(root) == [])

# the real tree: hello's number is what the tool says
import re
src = (HERE / "serve.py").read_text()
check("serve.py has one PROTOCOL_BASE line the tool can rewrite", len(re.findall(r"^PROTOCOL_BASE = \d+$", src, re.M)) == 1)

print(f"NUMBER PROTOCOL TESTS: {passed[0]} passed, {len(fails)} failed", flush=True)
sys.exit(1 if fails else 0)
