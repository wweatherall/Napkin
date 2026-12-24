#!/usr/bin/env python3
"""Measure which tests catch individual mutations in worker or viewport modules.

Run:    python3 tools/mutate.py [--sample 20] [--lanes 4] [--budget-minutes 8]
        python3 tools/mutate.py --gd [viewport/file.gd] [--with-quick] [--sample 2]
Review: python3 tools/mutate.py --list worker/model.py  # also accepts viewport scripts
Export: python3 tools/mutate.py --matrix [--gd] [--sample 20]

The run needs permission to create detached Git worktrees and start FreeCAD.
Each mutant's tests stop at the first that catches it, the quickest first;
--every-test runs them all. Results and coverage stay in scratch. --matrix exports the current source's
recorded results, restricted to the same sample if one is specified.
"""
from __future__ import annotations

import argparse
import ast
from bisect import bisect_left, bisect_right
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
import traceback

from test_inventory import FEATURE_SUMMARY_RE, QUICK_SUMMARY_RE, discover_feature_tests, refresh_missing, strip_detail

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_SEED = 171
COMPARISONS = {
    ast.Lt: ("<", ">="), ast.GtE: (">=", "<"),
    ast.LtE: ("<=", ">"), ast.Gt: (">", "<="),
    ast.Eq: ("==", "!="), ast.NotEq: ("!=", "=="),
}
ARITHMETIC = {
    ast.Add: ("+", "-"), ast.Sub: ("-", "+"),
    ast.Mult: ("*", "/"), ast.Div: ("/", "*"),
}
RUN_TEST = """
source tools/featuretest.sh
f=$1
shift
test_runner_for "$f"
[ -n "$TEST_CMD" ] || exit 2
run_test_command $TEST_CMD "$@"
"""
PARSE_TEST = "tools/CHECK_THE_SCRIPTS_PARSE.sh"
QUICK_TEST = "tools/TEST_YOUR_CODE_FAST.sh"


@dataclass(frozen=True)
class Mutant:
    file: str
    line: int
    column: int
    operator: str
    function: str
    edits: tuple[tuple[int, int, bytes], ...]

    @property
    def id(self):
        return f"{self.file}:{self.line}:{self.column}:{self.operator}"

    def apply(self, source):
        for start, end, replacement in reversed(self.edits):
            source = source[:start] + replacement + source[end:]
        return source


@dataclass(frozen=True)
class Module:
    source: bytes
    digest: str
    mutants: list[Mutant]


def diagnostic(call):
    if not isinstance(call, ast.Call):
        return False
    target = call.func
    names = []
    while isinstance(target, (ast.Attribute, ast.Call)):
        if isinstance(target, ast.Attribute):
            names.append(target.attr)
            target = target.value
        else:
            target = target.func
    if isinstance(target, ast.Name):
        names.append(target.id)
    return (names in (["print"], ["log"]) or bool({"logger", "logging"} & set(names))
            or (len(names) > 1 and names[-2:] == ["Console", "App"]
                and names[0].startswith("Print")))


class MutationSites(ast.NodeVisitor):
    def __init__(self, file, source):
        self.file = file
        self.source = source
        self.offsets = [0]
        for line in source.splitlines(keepends=True):
            self.offsets.append(self.offsets[-1] + len(line))
        self.tokens = []
        for token in tokenize.tokenize(io.BytesIO(source).readline):
            if token.type not in (tokenize.OP, tokenize.NAME):
                continue
            line, column = token.start
            line_start = self.offsets[line - 1]
            byte_column = len(token.line[:column].encode("utf-8"))
            self.tokens.append((line_start + byte_column, line, byte_column, token.string))
        self.token_starts = [token[0] for token in self.tokens]
        self.scope = []
        self.function = "<module>"
        self.in_function = False
        self.mutants = []

    def span(self, node):
        return (self.offsets[node.lineno - 1] + node.col_offset,
                self.offsets[node.end_lineno - 1] + node.end_col_offset)

    def add(self, line, column, operator, edits):
        self.mutants.append(Mutant(self.file, line, column, operator, self.function, tuple(sorted(edits))))

    def replace(self, node, operator, replacement):
        start, end = self.span(node)
        self.add(node.lineno, node.col_offset, operator, [(start, end, replacement)])

    def operator_token(self, left, right, symbol):
        left_end, right_start = self.span(left)[1], self.span(right)[0]
        start = bisect_left(self.token_starts, left_end)
        end = bisect_left(self.token_starts, right_start)
        for token in self.tokens[start:end]:
            if token[3] == symbol:
                return token
        # Before Python 3.12, tokenize emits one opaque string for a whole f-string.
        # Its AST still gives offsets for each operand in a replacement field.
        gap = b"(" + self.source[left_end:right_start] + b")"
        lines = gap.splitlines(keepends=True)
        for token in tokenize.tokenize(io.BytesIO(gap).readline):
            if token.type in (tokenize.OP, tokenize.NAME) and token.string == symbol:
                line, column = token.start
                offset = left_end - 1 + sum(map(len, lines[:line - 1]))
                offset += len(token.line[:column].encode("utf-8"))
                original_line = bisect_right(self.offsets, offset)
                return offset, original_line, offset - self.offsets[original_line - 1], symbol
        raise ValueError(f"cannot locate {symbol!r} in {self.file}:{left.lineno}")

    def replace_statement(self, node):
        decorators = getattr(node, "decorator_list", ())
        if not decorators:
            self.replace(node, "statement-to-pass", b"pass")
            return
        end = bisect_left(self.token_starts, self.span(decorators[0])[0])
        start, line, column, _ = next(token for token in reversed(self.tokens[:end])
                                      if token[2:] == (node.col_offset, "@"))
        self.add(line, column, "statement-to-pass", [(start, self.span(node)[1], b"pass")])

    def flip(self, left, right, symbols, kind):
        old, new = symbols
        offset, line, column, _ = self.operator_token(left, right, old)
        self.add(line, column, f"{kind}-{old}-to-{new}", [(offset, offset + len(old), new.encode())])

    def visit(self, node):
        if isinstance(node, ast.If) and any(
            isinstance(part, ast.Name) and part.id == "__name__" for part in ast.walk(node.test)
        ):
            return
        if isinstance(node, ast.Expr) and (
            isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
            or diagnostic(node.value)
        ):
            return
        if diagnostic(node):
            return
        if self.in_function and isinstance(node, ast.stmt) and not isinstance(node, ast.Pass):
            self.replace_statement(node)
        super().visit(node)

    def visit_FunctionDef(self, node):
        for name, value in ast.iter_fields(node):
            if name != "body":
                for part in value if isinstance(value, list) else [value]:
                    if isinstance(part, ast.AST):
                        self.visit(part)
        previous = self.function, self.in_function
        self.scope.append(node.name)
        self.function, self.in_function = ".".join(self.scope), True
        for statement in node.body:
            self.visit(statement)
        self.scope.pop()
        self.function, self.in_function = previous

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        in_function = self.in_function
        self.scope.append(node.name)
        self.in_function = False
        self.generic_visit(node)
        self.in_function = in_function
        self.scope.pop()

    def visit_Compare(self, node):
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            if type(op) in COMPARISONS:
                self.flip(left, right, COMPARISONS[type(op)], "compare")
            left = right
        self.generic_visit(node)

    def visit_BinOp(self, node):
        if type(node.op) in ARITHMETIC:
            self.flip(node.left, node.right, ARITHMETIC[type(node.op)], "arithmetic")
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        old, new = ("and", "or") if isinstance(node.op, ast.And) else ("or", "and")
        tokens = [self.operator_token(left, right, old)
                  for left, right in zip(node.values, node.values[1:])]
        edits = [(offset, offset + len(old), new.encode()) for offset, *_ in tokens]
        # Preserve grouping if the new operator has a different precedence.
        for group in [node, *(child for child in node.values if isinstance(child, ast.BoolOp))]:
            start, end = self.span(group)
            edits.extend([(start, start, b"("), (end, end, b")")])
        _, line, column, _ = tokens[0]
        self.add(line, column, f"boolean-{old}-to-{new}", edits)
        self.generic_visit(node)

    def visit_UnaryOp(self, node):
        if isinstance(node.op, ast.Not):
            start, end = self.span(node.operand)
            self.replace(node, "drop-not", b"(" + self.source[start:end] + b")")
        elif isinstance(node.op, (ast.UAdd, ast.USub)) and isinstance(node.operand, ast.Constant):
            value = node.operand.value
            if type(value) in (int, float, complex):
                self.increment(node, -value if isinstance(node.op, ast.USub) else value)
                return
        self.generic_visit(node)

    def increment(self, node, value):
        replacement = value + 1
        if replacement != value:
            self.replace(node, "increment-number", repr(replacement).encode())

    def visit_Constant(self, node):
        if isinstance(node.value, bool):
            self.replace(node, "flip-bool", repr(not node.value).encode())
        elif type(node.value) in (int, float, complex):
            self.increment(node, node.value)

    def visit_Return(self, node):
        if node.value is not None and not (
            isinstance(node.value, ast.Constant) and node.value.value is None
        ):
            self.replace(node, "return-none", b"return None")
        self.generic_visit(node)


def find_mutants(file, source):
    sites = MutationSites(file, source)
    sites.visit(ast.parse(source, filename=file))
    return sorted(sites.mutants, key=lambda m: (m.line, m.column, m.operator))


GD_TOKENS = re.compile(rb"""
    (?P<string>r?(?:"{3}(?:\\[\s\S]|(?!"{3})[^\\])*"{3}
                  |'''(?:\\[\s\S]|(?!''')[^\\])*'''
                  |"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*'))
  | (?P<comment>\#[^\r\n]*)
  | (?P<name>[A-Za-z_\x80-\xff][\w\x80-\xff]*)
  | (?P<number>0[xX][\da-fA-F_]+|0[bB][01_]+
               |(?:\d[\d_]*(?:\.(?!\.)[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?)
  | (?P<symbol>->|\.\.|(?:<<|>>|\*\*|&&|\|\|)=?|[+\-*/%<>=!&|^]=|:=|[^\s])
""", re.VERBOSE)
GD_REPLACEMENTS = {
    old.encode(): (f"{kind}-{old}-to-{new}", new.encode())
    for kind, symbols in (
        ("compare", COMPARISONS.values()), ("arithmetic", ARITHMETIC.values()),
        ("boolean", (("and", "or"), ("or", "and"), ("&&", "||"), ("||", "&&"))),
    )
    for old, new in symbols
}
GD_PREFIX_WORDS = {
    b"and", b"or", b"not", b"if", b"elif", b"else", b"while", b"return", b"in", b"is",
    b"as", b"await", b"assert",
}
GD_NON_STATEMENTS = {
    b"if", b"elif", b"else", b"for", b"while", b"match", b"when", b"func", b"class", b"@", b"pass",
}


def gd_number(token):
    spelling = token.replace(b"_", b"").lower()
    if spelling.startswith((b"0x", b"0b")):
        return int(spelling, 0)
    if b"." in spelling or b"e" in spelling:
        return float(spelling)
    return int(spelling)


def gd_operand_ends(token):
    if token is None:
        return False
    value = token.group()
    return (token.lastgroup in ("number", "string")
            or (token.lastgroup == "name" and value not in GD_PREFIX_WORDS)
            or value in (b")", b"]", b"}"))


def gd_lines(source):
    starts = [0, *(match.end() for match in re.finditer(rb"\n", source))]
    tokens = defaultdict(list)
    for token in GD_TOKENS.finditer(source):
        if token.lastgroup != "comment":
            tokens[bisect_right(starts, token.start())].append(token)
    for line, parts in tokens.items():
        start = starts[line - 1]
        yield line, start, parts


def find_gd_mutants(file, source):
    mutants = []
    functions = []
    depth = 0
    continued = False
    previous = None
    for line, start, tokens in gd_lines(source):
        prefix = source[start:tokens[0].start()]
        indent = len(prefix.expandtabs())
        values = [token.group() for token in tokens]
        header = values[1:] if values[0] == b"static" else values
        if not (depth or continued or prefix.strip()):
            previous = None
            while functions and indent <= functions[-1][0]:
                functions.pop()
            if len(header) >= 3 and header[0] == b"func" and header[2] == b"(":
                functions.append((indent, header[1].decode()))
        function = ".".join(name for _, name in functions) or "<module>"
        before_line = previous

        def add(token, operator, replacement, end=None):
            offset = token.start()
            edits = ((offset, token.end() if end is None else end, replacement),)
            mutants.append(Mutant(file, line, offset - start, operator, function, edits))

        whole_line = not (depth or continued or prefix.strip())
        for value in values:
            if value in (b"(", b"[", b"{"):
                depth += 1
            elif value in (b")", b"]", b"}"):
                depth -= 1
        continued = values[-1] == b"\\"
        if (whole_line and not (depth or continued) and functions and indent > functions[-1][0]
                and values[0] not in GD_NON_STATEMENTS
                and values[-1] != b":" and not any(b"\n" in value for value in values)):
            add(tokens[0], "statement-to-pass", b"pass", tokens[-1].end())
            if values[0] == b"return" and len(values) > 1 and values[1:] != [b"null"]:
                add(tokens[0], "return-null", b"return null", tokens[-1].end())

        for i, (token, value) in enumerate(zip(tokens, values)):
            if token.lastgroup == "number":
                number = gd_number(value)
                first = token
                if (i and values[i - 1] in (b"+", b"-")
                        and not gd_operand_ends(tokens[i - 2] if i >= 2 else before_line)):
                    first = tokens[i - 1]
                    if first.group() == b"-":
                        number = -number
                if number + 1 != number:
                    add(first, "increment-number", repr(number + 1).encode(), token.end())
            elif value in (b"true", b"false"):
                add(token, "flip-bool", b"false" if value == b"true" else b"true")
            elif value in (b"not", b"!"):
                add(token, "drop-not", b"")
            elif value in GD_REPLACEMENTS and (value not in (b"+", b"-") or gd_operand_ends(previous)):
                add(token, *GD_REPLACEMENTS[value])
            previous = token
    return sorted(mutants, key=lambda m: (m.line, m.column, m.operator))


def worker_files(root):
    return [path for path in sorted((root / "worker").glob("*.py"))
            if not path.name.startswith("test_") and not path.is_symlink()]


def viewport_files(root):
    return [path for path in sorted((root / "viewport").glob("*.gd"))
            + sorted((root / "viewport" / "tools").glob("*.gd"))
            if path.name != "tests.gd" and not path.name.startswith("test_") and not path.is_symlink()]


def load_modules(root, paths=None, find=find_mutants):
    modules = {}
    for path in worker_files(root) if paths is None else paths:
        file = path.relative_to(root).as_posix()
        source = path.read_bytes()
        modules[file] = Module(source, hashlib.sha256(source).hexdigest(), find(file, source))
    return modules


def sample_mutants(mutants, count):
    if count is None or count >= len(mutants):
        return mutants
    rng = random.Random(SAMPLE_SEED)
    return [mutants[rng.randrange(i * len(mutants) // count, (i + 1) * len(mutants) // count)]
            for i in range(count)]


def trace_index(traces):
    covering = defaultdict(set)
    for trace in traces:
        for location in trace["lines"]:
            if location.startswith("worker/"):
                file, line = location.rsplit(":", 1)
                covering[file, int(line)].add(trace["test"])
    return {location: sorted(tests) for location, tests in covering.items()}


class StopRun(Exception):
    """A signal or the overall budget ended the run."""


class Budget:
    def __init__(self, minutes=None):
        self.end = math.inf if minutes is None else time.monotonic() + minutes * 60
        self.stopped = threading.Event()

    def check(self):
        if self.stopped.is_set() or time.monotonic() >= self.end:
            raise StopRun


STOP_GRACE = 4      # seconds: lanes.py kills its test 1.5 s after it is asked to stop


def stop_group(proc):
    """Stop proc and whatever it started; children can outlive the shell even when it exits successfully. Ask first:
    lanes.py runs each test in a process group of its own (H501), which only lanes.py can stop, and killed outright
    it left a FreeCAD running that wrote its lane's folder back after the run removed it (H795)."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        end = time.monotonic() + STOP_GRACE
        while time.monotonic() < end:
            proc.poll()                     # reap it, so the group can empty
            os.killpg(proc.pid, 0)
            time.sleep(0.05)
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # nothing left to stop; macOS says EPERM for a group of exited processes


def wait_for_process(command, cwd, env, log, budget, timeout=math.inf):
    budget.check()
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                          stderr=subprocess.STDOUT, start_new_session=True) as proc:
        end = time.monotonic() + timeout
        try:
            while True:
                budget.check()
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return None
                try:
                    return proc.wait(timeout=min(remaining, 0.2))
                except subprocess.TimeoutExpired:
                    continue
        finally:
            stop_group(proc)


def read_traces(root, tests):
    directory = root / "scratch" / "coverage"
    inputs = (worker_files(root) + list((root / "worker" / "scenario").glob("*.py"))
              + [root / test["file"] for test in tests]
              + [root / name for name in ("tools/line_trace.py", "tools/test_inventory.py",
                                          "tools/featuretest.sh", "tests/scenario_fixture.json")])
    newest = max(path.stat().st_mtime_ns for path in inputs)
    traces = []
    for test in tests:
        path = directory / (test["name"] + ".json")
        if not path.is_file() or path.stat().st_mtime_ns < newest:
            return None
        try:
            data = json.loads(path.read_text())
        except (UnicodeError, json.JSONDecodeError):
            return None
        if data.get("test") != test["file"] or data.get("mode") != "line" or "lines" not in data:
            return None
        traces.append(data)
    return traces


def load_coverage(root, budget):
    tests, _ = discover_feature_tests(root)
    tests = [test for test in tests if test["suite"] in ("worker", "tools")]
    traces = read_traces(root, tests)
    if traces is None:
        scratch = root / "scratch"
        report = scratch / "coverage" / "summary.json"
        log_path = scratch / "mutation" / "coverage.log"
        print(f"Refreshing coverage ({log_path.relative_to(root)})", flush=True)
        env = dict(os.environ, TMPDIR=str(scratch))
        with log_path.open("w") as log:
            rc = wait_for_process(
                [sys.executable, "tools/test_inventory.py", "--coverage", "--coverage-out", str(report)],
                root, env, log, budget)
        traces = read_traces(root, tests)
        if rc or traces is None:
            missing = [test["file"] for test in tests
                       if not (scratch / "coverage" / (test["name"] + ".json")).is_file()]
            raise RuntimeError("coverage did not produce a current trace for every test"
                               + (f" (none from {', '.join(missing)})" if missing else "") + f"; see {log_path}")
    incomplete = sorted(trace["test"] for trace in traces if trace.get("children_untraced"))
    if incomplete:
        print(f"Coverage reported untraced child processes in {', '.join(incomplete)}", flush=True)
    return trace_index(traces)


def classify_test(rc, lines, known_checks=(), script_errors=False):
    checks = set()
    known_checks = set(known_checks)
    failed_line = False
    summary = None
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith("FAIL"):
            failed_line = True
            if line.startswith("FAIL "):
                checks.add(strip_detail(line[5:]))
        if script_errors and line.startswith("SCRIPT ERROR:"):
            failed_line = True
        # FreeCAD reports a failed assert as a bracketed message and can exit 0.
        # Match against the inventory so arbitrary exception details stay unnamed.
        if line.startswith("Exception while processing file: ") and line.endswith("]"):
            name = line.partition(" [")[2][:-1]
        else:
            name = line.removeprefix("AssertionError: ") if line.startswith("AssertionError: ") else None
        if name in known_checks:
            checks.add(name)
            failed_line = True
        if summary is None:
            summary = FEATURE_SUMMARY_RE.match(line)
    if rc is None:
        outcome, reason = "timeout", "time limit"
    elif failed_line or (summary and int(summary[2])):
        outcome, reason = "killed", "failed check"
    elif rc or summary is None:
        outcome, reason = "killed", f"exit {rc}" if rc else "missing summary"
    else:
        outcome, reason = "survived", ""
    return {"outcome": outcome, "reason": reason, "checks": sorted(checks)}


def run_logged(tree, command, timeout, budget, classify):
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="test-", dir=tree / "scratch") as folder:
        # macOS Qt resolves FreeCAD's application data through CoreFoundation.
        env = dict(os.environ, TESTDIR=folder, TMPDIR=folder,
                   CFFIXED_USER_HOME=folder, XDG_DATA_HOME=folder, XDG_CONFIG_HOME=folder,
                   XDG_CACHE_HOME=folder, PYTHONDONTWRITEBYTECODE="1")
        with tempfile.TemporaryFile(mode="w+t", dir=folder, encoding="utf-8", errors="replace") as log:
            rc = wait_for_process(command, tree, env, log, budget, timeout=timeout)
            log.seek(0)
            result = classify(rc, log)
    return {**result, "seconds": round(time.monotonic() - started, 3)}


def run_test(tree, file, seconds, budget, known_checks=()):
    """One test file against the lane's code. A timeout gets one retry at twice the time, so a busy machine isn't
    counted as a catch (William, 2026-11-30); a second timeout stands."""
    first = _run_test_once(tree, file, seconds, budget, known_checks)
    if first["outcome"] != "timeout":
        return first
    again = _run_test_once(tree, file, 2 * seconds, budget, known_checks)
    again["seconds"] = round(first.get("seconds", 0) + again.get("seconds", 0), 3)
    if again["outcome"] != "timeout":
        again["reason"] = (again["reason"] + "; " if again["reason"] else "") + "after a timeout retry"
    return again


def _run_test_once(tree, file, seconds, budget, known_checks=()):
    gd = file.endswith(".gd")
    # A worker test of a few seconds took over 35 on a busy machine, and was counted as a catch (H795).
    timeout = max(30 if gd else 60, 3 * seconds)
    return {"file": file, **run_logged(
        tree, ["bash", "-c", RUN_TEST, "_", file], timeout, budget,
        lambda rc, log: classify_test(rc, log, known_checks, script_errors=gd))}


@contextmanager
def godot_settings(tree):
    # Godot on macOS normally writes its console log under the live project's user data.
    settings = tree / "viewport" / "override.cfg"
    with settings.open("x") as out:
        out.write("[debug]\nfile_logging/enable_file_logging=false\nfile_logging/enable_file_logging.pc=false\n")
    try:
        yield
    finally:
        settings.unlink()


def run_viewport_quick(tree, budget):
    # A mutant can switch the app out of test mode. Protect the real settings and give
    # the lane's FreeCAD worker its own identity so it can never share the app's worker.
    live_profile = Path.home() / "Library/Application Support/Godot/app_userdata/Napkin"
    live_models = Path.home() / "Documents/Napkin"
    sandbox = ('(version 1) (allow default) (deny file-read-data file-write* '
               '(subpath (param "NAPKIN_PROFILE")) (subpath (param "NAPKIN_DOCUMENTS")))')
    command = ["/usr/bin/sandbox-exec", "-p", sandbox, "-D", f"NAPKIN_PROFILE={live_profile}",
               "-D", f"NAPKIN_DOCUMENTS={live_models}", QUICK_TEST, "--viewport-only"]
    identity = tree / "worker" / "_mutation_identity.py"
    with identity.open("x") as out:
        out.write(f"# Mutation lane worker at {tree}\n")
    try:
        return run_logged(tree, command, 180, budget, classify_quick)
    finally:
        identity.unlink()


def classify_parse(rc, log):
    text = log.read()
    if rc == 0:
        return {"outcome": "survived", "reason": "", "checks": []}
    if rc == 1 and any(line.startswith(("PARSE ", "SCENE ")) for line in text.splitlines()):
        return {"outcome": "parse", "reason": "parse check failed", "checks": []}
    reason = "time limit" if rc is None else f"exit {rc}"
    raise RuntimeError(f"{PARSE_TEST} did not complete ({reason}):\n{text[-2000:]}")


def classify_quick(rc, log):
    text = log.read()
    lines = text.splitlines()
    checks = sorted({strip_detail(line.removeprefix("QUICK FAIL ")) for line in lines
                     if line.startswith("QUICK FAIL [")})
    if rc is None or any(line.startswith("QUICK FAIL the viewport run took over") for line in lines):
        outcome, reason = "timeout", "time limit"
    elif any(line.startswith("quick: viewport tests failed") for line in lines):
        outcome, reason = "killed", "failed viewport quick test"
    else:
        match = QUICK_SUMMARY_RE.match(text.partition("| viewport: ")[2])
        if rc or not match or int(match[2]) or not any(
                line.startswith("quick: viewport tests passed") for line in lines):
            raise RuntimeError(f"{QUICK_TEST} did not complete the viewport quick test "
                               f"(exit {rc}):\n{text[-2000:]}")
        outcome, reason = "survived", ""
    return {"outcome": outcome, "reason": reason, "checks": checks}


def git(root, *args):
    proc = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {args[0]} exited {proc.returncode}")
    return proc.stdout


def ensure_clean(tree):
    """Reset a lane a mutant's tests left changed (a test writing a checked-in file); return what was changed."""
    status = git(tree, "status", "--porcelain", "--untracked-files=all")
    if status:
        git(tree, "checkout", "--", ".")
        git(tree, "clean", "-fdq")
        if git(tree, "status", "--porcelain", "--untracked-files=all"):
            raise RuntimeError(f"mutation lane left changes in {tree} that a reset didn't clear:\n{status}")
    return [line[3:].strip('"') for line in status.splitlines()]


def remove_lane_tree(root, tree):
    """Remove a lane's worktree, whatever is left of it. A FreeCAD that outlived its test can write into the folder
    after git removes it, and a killed run never removes it at all: either stopped every later run (H795). The window's FreeCAD worker is a server in a process
    group of its own, so it outlives a test cut off by the budget: stop whatever still runs from this folder."""
    subprocess.run(["pkill", "-KILL", "-f", re.escape(f"{tree}/")], capture_output=True)
    subprocess.run(["git", "worktree", "remove", "--force", "--force", str(tree)], cwd=root, capture_output=True)
    shutil.rmtree(tree, ignore_errors=True)
    git(root, "worktree", "prune")


@contextmanager
def lane_tree(root, tree, revision):
    remove_lane_tree(root, tree)        # run.lock is held, so a tree already here is an earlier run's
    git(root, "worktree", "add", "--detach", str(tree), revision)
    try:
        (tree / "scratch").mkdir()
        yield tree
    finally:
        remove_lane_tree(root, tree)


def clear_bytecode(path):
    # Embedded Python writes bytecode even when PYTHONDONTWRITEBYTECODE is set.
    for cached in path.parent.glob(f"__pycache__/{path.stem}.*.pyc"):
        cached.unlink()


def mutation_status(tests):
    if not tests:
        return "no coverage"
    if any(test["outcome"] == "parse" for test in tests):
        return "parse"
    return "killed" if any(test["outcome"] != "survived" for test in tests) else "survived"


def run_mutant(tree, mutant, module, covering_tests, inventory, budget, *,
               gd=False, with_quick=False, saved=None, every_test=False):
    """Run the covering tests against one mutant, quickest first, up to the first that catches it (H826); every_test
    runs them all, for a kill matrix. A row stopped early names the tests it left out ("not_run")."""
    results = list(saved["tests"]) if saved else []
    elapsed = saved["seconds"] if saved else 0
    parse_seconds = saved.get("parse_seconds") if saved else None
    left, not_run = [], []
    if covering_tests or gd:
        started = time.monotonic()
        path = tree / mutant.file
        if path.read_bytes() != module.source:
            raise RuntimeError(f"{mutant.file} differs from the detached revision")
        if not gd:
            clear_bytecode(path)
        try:
            path.write_bytes(mutant.apply(module.source))
            with ExitStack() as stack:
                if gd:
                    stack.enter_context(godot_settings(tree))
                if gd and not saved:
                    parse = run_logged(tree, [PARSE_TEST, "--batched"], 120, budget, classify_parse)
                    parse_seconds = parse["seconds"]
                    if parse["outcome"] == "parse":
                        results.append({"file": PARSE_TEST, **parse})
                # a timeout may only be a busy Mac: go on to a test that can say
                caught = lambda: any(test["outcome"] not in ("survived", "timeout") for test in results)
                wanted = lambda: mutation_status(results) != "parse" and (every_test or not caught())
                done = {test["file"] for test in results}
                not_run = sorted((file for file in covering_tests if file not in done),
                                 key=lambda file: (inventory[file]["seconds"], file))
                while not_run and wanted():
                    file = not_run.pop(0)
                    results.append(run_test(tree, file, inventory[file]["seconds"], budget, inventory[file]["checks"]))
                if with_quick and wanted() and QUICK_TEST not in done:
                    results.append({"file": QUICK_TEST, **run_viewport_quick(tree, budget)})
        finally:
            path.write_bytes(module.source)
            if not gd:
                clear_bytecode(path)
            left = ensure_clean(tree)
        elapsed = round(elapsed + time.monotonic() - started, 3)
    row = {"id": mutant.id, "function": mutant.function, "operator": mutant.operator,
           "digest": module.digest, "status": mutation_status(results), "tests": results, "seconds": elapsed}
    if parse_seconds is not None:
        row["parse_seconds"] = parse_seconds
    if not_run and row["status"] == "killed":
        row["not_run"] = not_run
    if left:
        row["left_changes"] = left      # the lane was reset; a test under this mutant wrote these files
    return row


def saved_results(path, modules):
    """Read complete rows and repair a partial last line left by an interrupted write."""
    results = {}
    if path.exists():
        with path.open("r+b") as stream:
            while row := stream.readline():
                if not row.endswith(b"\n"):
                    stream.truncate(stream.tell() - len(row))
                    break
                result = json.loads(row)
                file = result["id"].split(":", 1)[0]
                if file in modules and result["digest"] == modules[file].digest:
                    results[result["id"]] = result
    return results


def record_result(stream, result):
    stream.write(json.dumps(result, separators=(",", ":")) + "\n")
    stream.flush()


def run_mutations(root, directory, modules, pending, journal, coverage, inventory, lanes, budget, *,
                  gd_tests=None, with_quick=False, saved=None, every_test=False):
    unknown = {test for mutant in pending for test in coverage.get((mutant.file, mutant.line), ())
               if test not in inventory}
    if unknown:
        raise RuntimeError(f"refresh tests/test_inventory.json for covering tests: {', '.join(sorted(unknown))}")
    revision = git(root, "rev-parse", "HEAD").strip()
    inputs = ("worker", "tools/featuretest.sh", "tools/test_*.py", "tests", ":(exclude)tests/kill_matrix.json",
              ":(exclude)tests/kill_matrix_viewport.json",
              # refresh_missing may just have added a new test to it; the run reads it here, never in a lane (H795)
              ":(exclude)tests/test_inventory.json")
    if gd_tests is not None:
        inputs += ("viewport", "tools")
    required = git(root, "diff", "--name-only", revision, "--", *inputs)
    if gd_tests is not None:
        required += git(root, "ls-files", "--others", "--exclude-standard", "--", *inputs)
    if required:
        raise RuntimeError(f"commit the mutation inputs before running:\n{required}")
    lock = threading.Lock()
    jobs = iter(pending)
    completed = 0

    def run_lane(tree):
        nonlocal completed
        try:
            while True:
                budget.check()
                with lock:
                    mutant = next(jobs, None)
                if mutant is None:
                    return
                covering = gd_tests if gd_tests is not None else coverage.get((mutant.file, mutant.line), [])
                result = run_mutant(tree, mutant, modules[mutant.file], covering, inventory, budget,
                                    gd=gd_tests is not None, with_quick=with_quick,
                                    saved=saved.get(mutant.id) if saved else None, every_test=every_test)
                with lock:
                    record_result(journal, result)
                    completed += 1
                    if completed % 20 == 0:
                        print(f"Recorded {completed}/{len(pending)} mutants this run", flush=True)
        except StopRun:
            return
        except BaseException:
            budget.stopped.set()
            raise

    lane_count = min(lanes, len(pending))
    with ExitStack() as stack:
        trees = []
        for i in range(lane_count):
            budget.check()
            trees.append(stack.enter_context(lane_tree(root, directory / f"tree-{i + 1}", revision)))
        if gd_tests is None:
            needed = sorted({t for m in pending for t in coverage.get((m.file, m.line), ())})
            bad, seconds = clean_baseline(directory, revision, trees, needed, inventory, budget)
            # Time limits come from what each test took here just now: the inventory's seconds go stale as tests grow.
            inventory = {file: {**test, "seconds": max(test["seconds"], seconds.get(file, 0))}
                         for file, test in inventory.items()}
            if bad:
                coverage = {key: [t for t in tests if t not in bad] for key, tests in coverage.items()}
        with ThreadPoolExecutor(max_workers=lane_count) as pool:
            futures = [pool.submit(run_lane, tree) for tree in trees]
            for future in futures:
                future.result()
    return completed


BASELINE_SECONDS = 400      # a clean test may take three times this: its recorded seconds may be long out of date


def clean_baseline(directory, revision, trees, files, inventory, budget):
    """Run each covering test once on the unmutated revision; return the ones that fail there, and each test's
    seconds. A test that fails on clean code would mark every mutant it reaches as caught, so it is left out of this run and named (William,
    2026-11-30: no false positives). Saved per revision in baseline-<rev>.json and reused on a resumed run."""
    path = directory / f"baseline-{revision[:12]}.json"
    if path.is_file():
        results = json.loads(path.read_text())
    else:
        print(f"Clean baseline: running {len(files)} covering tests on {revision[:8]}", flush=True)
        queue, lock, results = iter(files), threading.Lock(), {}

        def lane(tree):
            while True:
                with lock:
                    file = next(queue, None)
                if file is None:
                    return
                result = run_test(tree, file, max(inventory[file]["seconds"], BASELINE_SECONDS), budget,
                                  inventory[file]["checks"])
                ensure_clean(tree)
                with lock:
                    results[file] = result
        with ThreadPoolExecutor(max_workers=len(trees)) as pool:
            for future in [pool.submit(lane, tree) for tree in trees]:
                future.result()
        path.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
    bad = sorted(file for file, result in results.items() if result["outcome"] != "survived")
    for file in bad:
        r = results[file]
        print(f"Clean baseline: {file} fails without a mutant ({r['outcome']}: {r['reason']}; "
              f"{', '.join(r['checks'][:3])}): left out of this run", flush=True)
    if not bad:
        print(f"Clean baseline: all {len(results)} covering tests pass", flush=True)
    return set(bad), {file: result["seconds"] for file, result in results.items()}


def warn_stopped_early(rows):
    early = sum(bool(row.get("not_run")) for row in rows)
    if early:
        print(f"{early} of the saved mutants stopped at the first test that caught them, so what the other tests catch "
              "is understated: rerun with --every-test first for the whole picture", flush=True)


def matrix_row(result, test_indexes, check_indexes):
    tests = result["tests"]
    killed = [test_indexes[t["file"]] for t in tests if t["outcome"] != "survived"]
    timeouts = [test_indexes[t["file"]] for t in tests if t["outcome"] == "timeout"]
    survived = [test_indexes[t["file"]] for t in tests if t["outcome"] == "survived"]
    failures = [[test_indexes[t["file"]], [check_indexes[name] for name in t["checks"]]]
                for t in tests if t["checks"]]
    return {"id": result["id"], "function": result["function"], "operator": result["operator"],
            "status": mutation_status(tests), "killed": killed, "timeouts": timeouts,
            "survived": survived, "failures": failures}


def write_matrix(path, results, timings):
    """Use zero-based indexes into tests and checks, with one mutant per line."""
    tests = sorted(timings)
    checks = sorted({name for result in results for test in result["tests"] for name in test["checks"]})
    test_indexes = {test: i for i, test in enumerate(tests)}
    check_indexes = {check: i for i, check in enumerate(checks)}
    rows = [matrix_row(result, test_indexes, check_indexes) for result in results]
    encode = json.JSONEncoder(separators=(",", ":")).encode
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("w") as out:
        out.write('{\n"version":1,\n"tests":[\n')
        out.write(",\n".join(encode({"file": file, "seconds": timings[file]}) for file in tests))
        out.write('\n],\n"checks":' + encode(checks) + ',\n"mutants":[\n')
        out.write(",\n".join(map(encode, rows)))
        out.write("\n]\n}\n")
    temporary.replace(path)


def sanitize_name(text):
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-.")
    return cleaned or "run"


def default_targets_name(test_files):
    if len(test_files) <= 3:
        return sanitize_name("-".join(Path(file).stem for file in test_files))
    digest = hashlib.sha256(",".join(sorted(test_files)).encode()).hexdigest()[:8]
    return f"{len(test_files)}-tests-{digest}"


def default_score_name(candidates):
    if len(candidates) == 1:
        parts = shlex.split(candidates[0])
        if "--models" in parts:
            idx = parts.index("--models")
            if idx + 1 < len(parts):
                return sanitize_name(Path(parts[0]).stem + "-" + parts[idx + 1])
        return sanitize_name(Path(parts[0]).stem)
    digest = hashlib.sha256("\n".join(candidates).encode()).hexdigest()[:8]
    return f"{len(candidates)}-tests-{digest}"


def resolve_modules(modules, spec):
    selected = []
    for raw in spec.split(","):
        item = raw.strip()
        if not item:
            continue
        if item in modules:
            selected.append(item)
            continue
        matches = [file for file in modules if Path(file).name == item]
        if len(matches) == 1:
            selected.append(matches[0])
        elif len(matches) > 1:
            raise ValueError(f"ambiguous module {item!r}: {', '.join(matches)}")
        else:
            raise ValueError(f"unknown module {item!r}")
    if not selected:
        raise ValueError("--modules requires at least one module")
    return set(selected)


def load_saved_rows(journal):
    """Read saved mutation results without modifying the journal; reject missing or older-version files."""
    if not journal.is_file():
        raise RuntimeError(f"missing saved results: {journal}")
    rows = {}
    with journal.open("rb") as stream:
        for line_no, raw in enumerate(stream, 1):
            if not raw.endswith(b"\n"):
                break
            try:
                row = json.loads(raw)
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"{journal}:{line_no} is not valid JSON: {exc}") from exc
            if (not isinstance(row, dict)
                    or not {"id", "function", "operator", "digest", "tests"}.issubset(row)
                    or not isinstance(row["id"], str) or ":" not in row["id"]
                    or not isinstance(row["tests"], list)
                    or any(not isinstance(t, dict) or not {"file", "outcome", "checks"}.issubset(t)
                           or not isinstance(t["checks"], list) for t in row["tests"])):
                raise RuntimeError(
                    f"{journal} is from an older mutate version (expected id, function, operator, digest, tests)"
                )
            rows[row["id"]] = row
    if not rows:
        raise RuntimeError(f"{journal} has no saved results")
    return rows


def build_targets(rows, test_files, modules_filter=None):
    test_set = set(test_files)
    targets = []
    for row in rows.values():
        file = row["id"].split(":", 1)[0]
        if modules_filter is not None and file not in modules_filter:
            continue
        killing = [t for t in row["tests"] if t["file"] in test_set and t["outcome"] != "survived"]
        if not killing:
            continue
        targets.append({
            "id": row["id"],
            "file": file,
            "function": row["function"],
            "operator": row["operator"],
            "digest": row["digest"],
            "checks": sorted({name for t in killing for name in t["checks"]}),
            "killed_by": sorted({t["file"] for t in killing}),
        })
    return targets


def write_targets(path, test_files, targets, modules_filter=None):
    payload = {
        "version": 1,
        "tests": sorted(set(test_files)),
        "modules": sorted(modules_filter) if modules_filter is not None else None,
        "targets": targets,
    }
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n")
    temporary.replace(path)


def run_candidate(tree, candidate, inventory, budget):
    parts = shlex.split(candidate)
    if not parts:
        raise ValueError("empty candidate test command")
    entry = parts[0]
    info = inventory.get(entry)
    gd = entry.endswith(".gd")
    if info is not None:
        timeout = max(30, 3 * info["seconds"])
        known_checks = info["checks"]
    else:
        timeout = 180
        known_checks = ()
    if (tree / entry).is_file() and entry.endswith((".py", ".gd")):
        command = ["bash", "-c", RUN_TEST, "_", entry, *parts[1:]]
    else:
        command = parts
    return {"file": candidate, **run_logged(
        tree, command, timeout, budget,
        lambda rc, log: classify_test(rc, log, known_checks, script_errors=gd))}


def run_score_mutant(tree, mutant, module, candidates, inventory, budget):
    started = time.monotonic()
    path = tree / mutant.file
    if path.read_bytes() != module.source:
        raise RuntimeError(f"{mutant.file} differs from the detached revision")
    clear_bytecode(path)
    results = []
    left = []
    try:
        path.write_bytes(mutant.apply(module.source))
        for candidate in candidates:
            result = run_candidate(tree, candidate, inventory, budget)
            results.append(result)
            if result["outcome"] != "survived":
                break
    finally:
        path.write_bytes(module.source)
        clear_bytecode(path)
        left = ensure_clean(tree)
    elapsed = round(time.monotonic() - started, 3)
    row = {"id": mutant.id, "function": mutant.function, "operator": mutant.operator,
           "digest": module.digest, "status": mutation_status(results), "tests": results, "seconds": elapsed}
    if left:
        row["left_changes"] = left
    return row


def print_score_report(targets_by_id, scored_rows, stale):
    total_targets = len(targets_by_id)
    killed_rows = [row for row in scored_rows if any(t["outcome"] == "killed" for t in row["tests"])]
    timeout_rows = [row for row in scored_rows
                    if not any(t["outcome"] == "killed" for t in row["tests"])
                    and any(t["outcome"] == "timeout" for t in row["tests"])]
    lost_rows = [row for row in scored_rows if row["status"] == "survived"]
    times = [row["seconds"] for row in scored_rows]
    median_s = statistics.median(times) if times else 0.0
    total_s = sum(times)
    timeout_note = f", {len(timeout_rows)} timed out" if timeout_rows else ""
    stale_note = f" ({len(stale)} stale skipped)" if stale else ""
    print(f"kept {len(killed_rows)} of {total_targets}{timeout_note}{stale_note}; "
          f"median {median_s:.3f} s, total {total_s:.2f} s", flush=True)
    by_module = defaultdict(lambda: [0, 0, 0])
    for row in scored_rows:
        file = row["id"].split(":", 1)[0]
        by_module[file][2] += 1
        if any(t["outcome"] == "killed" for t in row["tests"]):
            by_module[file][0] += 1
        elif any(t["outcome"] == "timeout" for t in row["tests"]):
            by_module[file][1] += 1
    for file in sorted(by_module):
        kept, timeouts, count = by_module[file]
        t_note = f" ({timeouts} timed out)" if timeouts else ""
        print(f"  {file}: kept {kept} of {count}{t_note}", flush=True)
    if stale:
        stale_by_file = Counter_map = defaultdict(int)
        for target in stale:
            stale_by_file[target["id"].split(":", 1)[0]] += 1
        summary = ", ".join(f"{file} ({count})" for file, count in sorted(stale_by_file.items()))
        print(f"stale targets (digest mismatch, not scored): {summary}", flush=True)
    if lost_rows:
        print("lost mutants:", flush=True)
        grouped = defaultdict(list)
        for row in lost_rows:
            file = row["id"].split(":", 1)[0]
            grouped[(file, row["function"])].append(row)
        for (file, func), rows in sorted(grouped.items()):
            print(f"  {file} :: {func}", flush=True)
            for row in rows:
                checks = targets_by_id[row["id"]].get("checks", [])
                checks_text = ", ".join(checks) if checks else "(no named check)"
                print(f"    {row['id']} [{row['operator']}] old checks: {checks_text}", flush=True)


def run_score(root, directory, modules, targets_path, candidates, inventory, lanes, budget, score_name,
              modules_filter=None):
    data = json.loads(targets_path.read_text())
    if not isinstance(data, dict) or not isinstance(data.get("targets"), list):
        raise ValueError(f"invalid targets file: {targets_path}")
    raw_targets = data["targets"]
    if modules_filter is not None:
        raw_targets = [t for t in raw_targets if t["id"].split(":", 1)[0] in modules_filter]
    mutant_by_id = {m.id: m for module in modules.values() for m in module.mutants}
    stale = []
    active = []
    for target in raw_targets:
        file = target["id"].split(":", 1)[0]
        module = modules.get(file)
        if module is None or target.get("digest") != module.digest or target["id"] not in mutant_by_id:
            stale.append(target)
        else:
            active.append(target)
    targets_by_id = {target["id"]: target for target in active}
    score_path = directory / f"score-{score_name}.jsonl"
    if not active:
        if not score_path.exists():
            score_path.write_text("")
        print_score_report(targets_by_id, [], stale)
        return 0
    saved = saved_results(score_path, modules)
    scored = [saved[target["id"]] for target in active if target["id"] in saved]
    pending = [target for target in active if target["id"] not in saved]
    print(f"{len(active)} active targets, {len(scored)} already scored, {len(pending)} pending", flush=True)
    if not pending:
        print_score_report(targets_by_id, scored, stale)
        return 0
    revision = git(root, "rev-parse", "HEAD").strip()
    inputs = ("worker", "tools/featuretest.sh", "tools/test_*.py", "tests", ":(exclude)tests/kill_matrix.json",
              ":(exclude)tests/kill_matrix_viewport.json")
    required = git(root, "diff", "--name-only", revision, "--", *inputs)
    if required:
        raise RuntimeError(f"commit the mutation inputs before running:\n{required}")
    lock = threading.Lock()
    jobs = iter(pending)
    completed = 0

    def run_lane(tree):
        nonlocal completed
        try:
            while True:
                budget.check()
                with lock:
                    target = next(jobs, None)
                if target is None:
                    return
                mutant = mutant_by_id[target["id"]]
                result = run_score_mutant(tree, mutant, modules[mutant.file], candidates, inventory, budget)
                with lock:
                    record_result(journal_stream, result)
                    scored.append(result)
                    completed += 1
                    if completed % 20 == 0:
                        print(f"Scored {completed}/{len(pending)} targets", flush=True)
        except StopRun:
            return
        except BaseException:
            budget.stopped.set()
            raise

    lane_count = min(lanes, len(pending))
    with score_path.open("a") as journal_stream:
        with ExitStack() as stack:
            trees = []
            for i in range(lane_count):
                budget.check()
                trees.append(stack.enter_context(lane_tree(root, directory / f"tree-{i + 1}", revision)))
            with ThreadPoolExecutor(max_workers=lane_count) as pool:
                futures = [pool.submit(run_lane, tree) for tree in trees]
                for future in futures:
                    future.result()
    print_score_report(targets_by_id, scored, stale)
    print(f"Wrote {len(scored)} scored targets to {score_path.relative_to(root)}", flush=True)
    return 0


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def positive_minutes(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be positive and finite")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", metavar="FILE", help="list mutation IDs and functions")
    modes.add_argument("--matrix", action="store_true", help="export saved results")
    modes.add_argument("--targets-from", metavar="TESTS",
                       help="build targets-<name>.json from saved results for comma-separated test files")
    modes.add_argument("--score", metavar="CANDIDATE", nargs="+",
                       help="score candidate test file(s) or command(s) against --targets")
    parser.add_argument("--targets", metavar="FILE", help="target set JSON file for --score")
    parser.add_argument("--modules", metavar="FILES",
                        help="comma-separated module files to include")
    parser.add_argument("--name", metavar="NAME",
                        help="name suffix for targets-<name>.json or score-<name>.jsonl")
    parser.add_argument("--gd", nargs="?", const="", metavar="viewport/file.gd",
                        help="mutate viewport scripts, or just the named file")
    parser.add_argument("--with-quick", action="store_true", help="also run the viewport quick test with --gd")
    parser.add_argument("--every-test", action="store_true",
                        help="run every covering test against each mutant, not just up to the first that catches it "
                             "(for --matrix and --targets-from, which ask which tests catch what)")
    parser.add_argument("--sample", type=positive_int, metavar="K", help="select K mutants per file")
    parser.add_argument("--lanes", type=positive_int, default=4, metavar="N")
    parser.add_argument("--budget-minutes", type=positive_minutes, metavar="N")
    args = parser.parse_args(argv)
    if args.with_quick and args.gd is None:
        parser.error("--with-quick requires --gd")
    if args.score and not args.targets:
        parser.error("--score requires --targets")
    if args.targets and not args.score:
        parser.error("--targets requires --score")
    if args.gd is not None and (args.targets_from or args.score):
        parser.error("--gd cannot be used with --targets-from or --score")
    args.gd_paths = None
    if args.gd is not None:
        args.gd_paths = viewport_files(ROOT)
        if args.gd:
            path = (ROOT / args.gd).resolve()
            if path not in args.gd_paths:
                parser.error("--gd requires a non-test script directly inside viewport/ or viewport/tools/")
            args.gd_paths = [path]
    if args.list:
        path = (ROOT / args.list).resolve()
        if path in viewport_files(ROOT):
            find = find_gd_mutants
        elif path in worker_files(ROOT):
            find = find_mutants
        else:
            parser.error("--list requires a non-test module in worker/, viewport/ or viewport/tools/")
        file = path.relative_to(ROOT).as_posix()
        for mutant in find(file, path.read_bytes()):
            print(mutant.id, mutant.function, sep="\t")
        return 0

    budget = Budget(args.budget_minutes)
    directory = ROOT / "scratch" / "mutation"
    if args.gd_paths is not None:
        directory = directory / "viewport"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        with (directory / "run.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("another mutation run or export is active") from None
            return run_or_export(args, directory, budget)
    except StopRun:
        print("Mutation run stopped. Finished mutants were saved.", flush=True)
        return 0
    except (OSError, RuntimeError, ValueError) as err:
        traceback.print_exc()
        print(f"mutate: {err}", file=sys.stderr)
        return 1


def report_metric_findings(directory, journal, modules, selected):
    """Job metrics are the organization's (comitatus's engine, T330): with $COMITATUS set and the engine there, ask
    it for findings from this run's journal; otherwise skip quietly. Never imports the engine (org -> app only)."""
    engine = os.path.join(os.environ.get("COMITATUS", ""), "09_Tools", "engine", "job_metrics.py")
    if not os.environ.get("COMITATUS") or not os.path.isfile(engine):
        return
    try:
        subprocess.run([sys.executable, engine, "findings", "--mutation", str(journal)], cwd=ROOT, timeout=600)
    except Exception as exc:
        print(f"mutate: job metrics findings failed: {exc}", file=sys.stderr)


def run_or_export(args, directory, budget):
    gd = args.gd_paths is not None
    modules = load_modules(ROOT, args.gd_paths, find_gd_mutants if gd else find_mutants)
    modules_filter = resolve_modules(modules, args.modules) if args.modules else None
    journal = directory / "results.jsonl"
    if not journal.exists():
        # A job's worktree has no results of its own: start from a copy of main's (the night run's), so
        # --targets-from and --score work without a hand-made link, and this run's results stay in the worktree
        # (H276, H277; William, 2026-12-04).
        try:
            main = Path(subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT,
                                       capture_output=True, text=True).stdout.strip()).parent
            source = main / directory.relative_to(ROOT) / "results.jsonl"
            if main != ROOT and source.is_file():
                shutil.copyfile(source, journal)
                print(f"mutate: copied main's results ({source}) into this worktree", flush=True)
        except (OSError, ValueError):
            pass
    if args.targets_from:
        test_files = [item.strip() for item in args.targets_from.split(",") if item.strip()]
        if not test_files:
            raise ValueError("--targets-from requires at least one test file")
        rows = load_saved_rows(journal)
        targets = build_targets(rows, test_files, modules_filter)
        warn_stopped_early(rows.values())
        name = sanitize_name(args.name) if args.name else default_targets_name(test_files)
        path = directory / f"targets-{name}.json"
        write_targets(path, test_files, targets, modules_filter)
        print(f"Wrote {len(targets)} targets from {len(rows)} saved mutants to {path.relative_to(ROOT)}",
              flush=True)
        return 0
    inventory_path = ROOT / "tests" / "test_inventory.json"
    try:
        added = refresh_missing(ROOT, inventory_path)   # a new test file can't leave the inventory stale (H512)
        if added:
            print("refreshed tests/test_inventory.json: " + ", ".join(added), flush=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"could not refresh tests/test_inventory.json: {error}", flush=True)
    feature_tests = json.loads(inventory_path.read_text())["files"] if inventory_path.is_file() else []
    if args.score:
        inventory = {test["file"]: test for test in feature_tests if test["suite"] in ("worker", "tools")}
        targets_path = Path(args.targets)
        if not targets_path.is_absolute():
            targets_path = ROOT / targets_path
        score_name = sanitize_name(args.name) if args.name else default_score_name(args.score)
        previous_handlers = {}
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[sig] = signal.signal(sig, lambda *_: budget.stopped.set())
        try:
            return run_score(ROOT, directory, modules, targets_path, args.score, inventory,
                             args.lanes, budget, score_name, modules_filter)
        finally:
            for sig, handler in previous_handlers.items():
                signal.signal(sig, handler)

    selected_modules = [module for name, module in modules.items()
                        if modules_filter is None or name in modules_filter]
    selected = [mutant for module in selected_modules
                for mutant in sample_mutants(module.mutants, args.sample)]
    saved = saved_results(journal, modules)
    gd_tests = None
    if gd:
        inventory = {test["file"]: test for test in feature_tests if test["suite"] == "viewport"}
        discovered, _ = discover_feature_tests(ROOT)
        gd_tests = [test["file"] for test in discovered if test["suite"] == "viewport"]
        for file in gd_tests:
            inventory.setdefault(file, {"seconds": 10, "checks": []})
        if not gd_tests:
            raise RuntimeError("no viewport feature tests discovered")
    else:
        inventory = {test["file"]: test for test in feature_tests if test["suite"] in ("worker", "tools")}
    if args.matrix:
        results = [saved[mutant.id] for mutant in selected if mutant.id in saved]
        if not results:
            raise RuntimeError("no saved results for the current selection")
        warn_stopped_early(results)
        path = ROOT / "tests" / ("kill_matrix_viewport.json" if gd else "kill_matrix.json")
        timings = {file: inventory[file]["seconds"] for file in (gd_tests or inventory)}
        if gd:
            parse_times = [row["parse_seconds"] for row in results]
            timings[PARSE_TEST] = round(sum(parse_times) / len(parse_times), 3)
            quick_times = [test["seconds"] for row in results for test in row["tests"]
                           if test["file"] == QUICK_TEST]
            if quick_times:
                timings[QUICK_TEST] = round(sum(quick_times) / len(quick_times), 3)
        write_matrix(path, results, timings)
        print(f"Wrote {len(results)}/{len(selected)} mutants to {path.relative_to(ROOT)}")
        return 0

    def unfinished(row):
        if args.every_test and row.get("not_run"):
            return True
        return (args.with_quick and (row["status"] == "survived" or args.every_test and row["status"] != "parse")
                and not any(test["file"] == QUICK_TEST for test in row["tests"]))
    pending = [mutant for mutant in selected if mutant.id not in saved or unfinished(saved[mutant.id])]
    print(f"{len(selected)} selected, {len(selected) - len(pending)} already recorded, "
          f"{len(pending)} pending", flush=True)
    if not pending:
        return 0
    previous_handlers = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.signal(sig, lambda *_: budget.stopped.set())
    try:
        coverage = {} if gd else load_coverage(ROOT, budget)
        with journal.open("a") as stream:
            completed = run_mutations(ROOT, directory, modules, pending, stream, coverage,
                                      inventory, args.lanes, budget, gd_tests=gd_tests,
                                      with_quick=args.with_quick, saved=saved, every_test=args.every_test)
        print(f"Recorded {completed}; {len(pending) - completed} remain.", flush=True)
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
        report_metric_findings(directory, journal, modules, selected)
    return 0


if __name__ == "__main__":
    sys.exit(main())
