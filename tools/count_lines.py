#!/usr/bin/env python3
"""Count meaningful lines (no blanks, comments, docstrings) in .py, .gd and shader files: main vs branch (H706)."""
import argparse
import ast
import io
import re
import subprocess
import sys
import tokenize

EXTENSIONS = (".py", ".gd", ".gdshader", ".gdshaderinc")
IGNORED_TOKENS = {
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.COMMENT,
    tokenize.ENCODING,
    tokenize.ENDMARKER,
}


def _py_docstring_lines(text: str) -> set[int]:
    lines: set[int] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return lines
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.body:
                continue
            first = node.body[0]
            if (isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                start = first.lineno
                end = getattr(first, "end_lineno", start) or start
                lines.update(range(start, end + 1))
    return lines


def count_py_lines(text: str) -> int:
    if not text:
        return 0
    doc_lines = _py_docstring_lines(text)
    code_lines: set[int] = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in IGNORED_TOKENS:
                continue
            for line in range(tok.start[0], tok.end[0] + 1):
                if line not in doc_lines:
                    code_lines.add(line)
    except tokenize.TokenError:
        return count_gd_lines(text)
    return len(code_lines)


def count_gd_lines(text: str) -> int:
    if not text:
        return 0
    count = 0
    in_doc: str | None = None
    for raw in text.splitlines():
        s = raw.strip()
        if in_doc is not None:
            if in_doc in s:
                in_doc = None
            continue
        if not s or s.startswith("#"):
            continue
        for quote in ('"""', "'''"):
            if s.startswith(quote):
                rest = s[3:]
                if quote not in rest:
                    in_doc = quote
                s = ""
                break
        if s:
            count += 1
    return count


def count_shader_lines(text: str) -> int:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    return sum(1 for line in text.splitlines() if line.split("//", 1)[0].strip())


def count_lines(path: str, text: str) -> int:
    if path.endswith(".py"):
        return count_py_lines(text)
    if path.endswith(".gd"):
        return count_gd_lines(text)
    if path.endswith((".gdshader", ".gdshaderinc")):
        return count_shader_lines(text)
    return 0


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check)


def _file_at(ref: str, path: str) -> str:
    res = _git("show", f"{ref}:{path}", check=False)
    return res.stdout if res.returncode == 0 else ""


def compare_branch(branch: str, paths: list[str], base: str = "main") -> tuple[str, list[tuple[str, int, int, int]]]:
    mb = _git("merge-base", base, branch, check=False)
    base_ref = mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else base
    diff_args = ["diff", "--name-only", f"{base_ref}..{branch}"]
    if paths:
        diff_args.extend(["--", *paths])
    changed = [
        line.strip()
        for line in _git(*diff_args).stdout.splitlines()
        if line.strip().endswith(EXTENSIONS)
    ]
    rows: list[tuple[str, int, int, int]] = []
    for path in changed:
        before = count_lines(path, _file_at(base_ref, path))
        after = count_lines(path, _file_at(branch, path))
        rows.append((path, before, after, after - before))
    return base_ref, rows


def main() -> int:
    ap = argparse.ArgumentParser(description="Count meaningful .py, .gd and shader lines on a branch vs main.")
    ap.add_argument("branch", help="Branch or commit to compare against --base")
    ap.add_argument("paths", nargs="*", help="Optional path filters")
    ap.add_argument("--base", default="main", help="Base ref (default: main)")
    args = ap.parse_args()

    try:
        base_ref, rows = compare_branch(args.branch, args.paths, args.base)
    except subprocess.CalledProcessError as exc:
        print((exc.stderr or exc.stdout or str(exc)).strip(), file=sys.stderr)
        return 1

    if not rows:
        print(f"No .py, .gd or shader changes between {base_ref[:8]} and {args.branch}.")
        return 0

    width = max(len("TOTAL"), max(len(r[0]) for r in rows))
    base_label = args.base if len(args.base) <= 10 else args.base[:8]
    print(f"{'file':<{width}}  {base_label:>6}  {'branch':>6}  {'delta':>6}")
    total_before = 0
    total_after = 0
    for path, before, after, delta in rows:
        total_before += before
        total_after += after
        print(f"{path:<{width}}  {before:>6}  {after:>6}  {delta:>+6}")
    print(f"{'TOTAL':<{width}}  {total_before:>6}  {total_after:>6}  {total_after - total_before:>+6}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
