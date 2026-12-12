"""Read a staged UTF-8 file and update it without staging any unrelated working-tree edits."""
import difflib
import subprocess


def read_index(root, path):
    result = subprocess.run(("git", "show", f":{path}"), cwd=root, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def stage_text(root, path, before, after):
    patch = "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                         f"a/{path}", f"b/{path}"))
    subprocess.run(("git", "apply", "--cached", "--whitespace=nowarn"), cwd=root, input=patch, text=True, check=True)
