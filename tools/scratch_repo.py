#!/usr/bin/env python3
# runner: none
"""One scratch git repo for the tools tests (H422): a temporary folder with the given files, a first commit on main,
and core.hooksPath set to .githooks afterwards (so the first commit runs no hook; with no .githooks folder, none run).
Used by test_integrate.py and test_handoff.py."""
import os
import shutil
import subprocess
import tempfile

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def make(files, prefix="scratch-", hooks=False, copy=(), dirs=()):
    """A new repo: `files` {relative path: text}, `copy` {relative path: source file}, empty `dirs`; with `hooks`,
    the code base's .githooks. Returns its path."""
    root = tempfile.mkdtemp(prefix=prefix)
    for rel in dirs:
        os.makedirs(os.path.join(root, rel), exist_ok=True)
    if hooks:
        shutil.copytree(os.path.join(TOP, ".githooks"), os.path.join(root, ".githooks"))
    for rel, src in dict(copy).items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        shutil.copy(src, os.path.join(root, rel))
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "w") as f:
            f.write(text)
    sh(root, "git", "init", "-q", "-b", "main")
    sh(root, "git", "config", "user.email", "t@example.invalid")
    sh(root, "git", "config", "user.name", "t")
    sh(root, "git", "add", "-A")
    sh(root, "git", "commit", "-q", "-m", "base")
    sh(root, "git", "config", "core.hooksPath", ".githooks")
    return root
