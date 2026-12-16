#!/usr/bin/env python3
"""Build a brief's Touches line from dependency_map, test_scope, test_coverage.json, and pin lists."""
import argparse
import json
import re
from pathlib import Path
import sys

import dependency_map
import test_scope

COVERAGE_PATH = "tests/test_coverage.json"
GENERATED_MAPS = {"docs/dependency-map.md", "docs/protocol.md", "BOARD.md"}

PINS = {
    "contract": [
        ("worker/op_contracts.py", None, "collects worker CONTRACT declarations"),
        ("tests/op_creations.json", None, "op contract creations"),
    ],
    "new_op": [
        ("tests/op_creations.json", None, "op contract creations"),
        ("viewport/document.gd", None, "op prefix counters entry"),
        ("viewport/main.gd", "redo", "pins op redo dispatch"),
        ("worker/scenario/99_op_registry.py", None, "pins the op registry"),
        ("worker/scenario/context.py", "named_boards", "tracks named boards for section face refs"),
        ("worker/session.py", "creations", "tracks created body names for undo/redo"),
        ("worker/test_op_contracts.py", None, "pins op list in sample"),
    ],
    "new_tool": [
        ("viewport/keys.gd", None, "pins tool hotkeys"),
        ("viewport/main.gd", "redo", "pins tool dispatch and redo"),
        ("viewport/model_files.gd", None, "clears per-model tool state on model switch"),
        ("viewport/tool_context.gd", None, "pins tool context"),
        ("viewport/test_tool_context.gd", None, "pins tool context"),
        ("viewport/test_tools.gd", None, "pins tools"),
        ("viewport/tools/push_tool.gd", None, "pins tool pattern"),
        ("viewport/tools/tool.gd", None, "the base every tool extends, H410"),
        ("viewport/tools/CLAUDE.md", None, "tool guide"),
    ],
    "protocol": [
        ("worker/serve.py", "PROTOCOL_VERSION", "PROTOCOL_VERSION"),
        ("worker/test_link_composite.py", None, "pins PROTOCOL_VERSION"),
        ("tools/protocol_map.py", None, "parses serve.py's HANDLERS and ladder; the commit hook runs it (H433)"),
    ],
    "preference": [
        ("worker/serve.py", None, "preference tunable or bodies.json field"),
        ("viewport/preferences.gd", None, "pins preferences"),
        ("viewport/live_preferences.gd", None, "pins live preference apply"),
    ],
    "new_drawing": [
        ("worker/model.py", "_add_face_wires_to_sketch", "copies drawn edges into a pushed face's sketch (H363)"),
        ("worker/object_properties.py", None, "names each drawing kind (H363)"),
        ("viewport/inference.gd", None, "snaps to drawings by kind (H363)"),
        ("viewport/document.gd", None, "allocates drawing ids (H363)"),
    ],
    "export": [
        ("worker/serve.py", None, "dispatches export command"),
        ("worker/export.py", None, "implements export command"),
        ("worker/session.py", None, "writes views.json / part_views.json and prepares plans (H574)"),
    ],
}


def _load_coverage(root: Path) -> list[dict]:
    path = root / COVERAGE_PATH
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("files", [])


def _func_matches(cov_entry: str, target_file: str, func_name: str | None) -> bool:
    mod, sep, fn = cov_entry.partition(":")
    if not sep or mod != target_file:
        return False
    if func_name is None:
        return True
    return fn == func_name or fn.split(".")[-1] == func_name


def _covering_tests(
    root: Path,
    cov_files: list[dict],
    target_file: str,
    func_name: str | None,
) -> list[str]:
    """Return test files covering target_file (and optional func_name)."""
    if dependency_map.is_test_file(target_file) or target_file in GENERATED_MAPS:
        return []

    found: list[str] = []
    p = Path(target_file)

    if target_file.startswith("tools/") and test_scope.is_tools_file(target_file):
        for entry in cov_files:
            if entry.get("suite") == "tools" and any(
                _func_matches(fn, target_file, func_name) for fn in entry.get("functions", [])
            ):
                found.append(entry["file"])
        direct = Path("tools") / f"test_{p.stem}.py"
        if p.suffix == ".py" and (root / direct).is_file():
            found.append(direct.as_posix())
    elif target_file.startswith("worker/"):
        for entry in cov_files:
            if entry.get("suite") == "worker" and any(
                _func_matches(fn, target_file, func_name) for fn in entry.get("functions", [])
            ):
                found.append(entry["file"])
        direct = Path("worker") / f"test_{p.stem}.py"
        if p.suffix == ".py" and (root / direct).is_file():
            found.append(direct.as_posix())
    elif target_file.startswith("viewport/"):
        if target_file.startswith("viewport/tools/") or target_file == "viewport/tool_registry.gd":
            if (root / "viewport/test_tools.gd").is_file():
                found.append("viewport/test_tools.gd")
        elif p.suffix == ".gd":
            direct = Path("viewport") / f"test_{p.stem}.gd"
            if (root / direct).is_file():
                found.append(direct.as_posix())

    return sorted(set(found) - {target_file} - GENERATED_MAPS)


def build_touches(
    root: Path,
    specs: list[str],
    *,
    contract: bool = False,
    new_op: bool = False,
    new_tool: bool = False,
    protocol: bool = False,
    preference: bool = False,
    new_drawing: bool = False,
    export: bool = False,
) -> dict:
    """Collect Touches entries, reasons, unresolved calls, and notes."""
    entries: dict[str, dict] = {}
    notes: list[str] = []
    unres_lines: dict[str, dict[str, list[int]]] = {}

    def add_entry(path: str, qual: str | None, reason: str) -> None:
        item = entries.setdefault(path, {"funcs": set(), "whole": False, "reasons": []})
        if qual is None:
            item["whole"] = True
        else:
            item["funcs"].add(qual)
        if reason not in item["reasons"]:
            item["reasons"].append(reason)

    cov_files = _load_coverage(root)

    for raw in specs:
        spec = raw.lstrip("./")
        if ":" in spec:
            target_file, func_name = dependency_map._parse_spec(spec)
            spec_label = f"{target_file}:{func_name}"
        else:
            target_file, func_name = spec, None
            spec_label = target_file

        add_entry(target_file, None, "named")

        if func_name is not None:
            code_funcs, test_funcs, spec_unres, spec_notes = dependency_map.collect_touches(root, [spec_label])
            for note in spec_notes:
                if note not in notes:
                    notes.append(note)
            for bucket in (code_funcs, test_funcs):
                for rel, funcs in bucket.items():
                    if rel == target_file or rel in GENERATED_MAPS:
                        continue
                    for fn in funcs:
                        add_entry(rel, None, f"caller of {target_file}:{fn}")
            for rel, fn_map in spec_unres.items():
                if rel in GENERATED_MAPS:
                    continue
                for fn, nums in fn_map.items():
                    unres_lines.setdefault(rel, {}).setdefault(fn, []).extend(nums)

        for test_file in _covering_tests(root, cov_files, target_file, func_name):
            add_entry(test_file, None, f"test covering {spec_label}")

        if target_file == "worker/op_contracts.py" or (
            target_file == "viewport/document.gd" and func_name in ("_op_makes", "_op_refs")
        ):
            contract = True
        elif target_file == "tools/test_scope.py" and func_name in (
            None, "needs_deep_scenario", "is_tools_file", "changed_files"
        ):
            add_entry("tools/gate.sh", "resolve_gate_plan", "calls test_scope for gate plan")
        elif target_file.startswith("viewport/tools/") and target_file.endswith("_tool.gd"):
            tool_key = Path(target_file).stem.removesuffix("_tool")
            model_files = root / "viewport/model_files.gd"
            if model_files.is_file() and f'm.tools["{tool_key}"]' in model_files.read_text(encoding="utf-8"):
                add_entry("viewport/model_files.gd", None, "clears per-model tool state on model switch")

    for flag, key in ((contract, "contract"), (new_op, "new_op"), (new_tool, "new_tool"), (protocol, "protocol"), (preference, "preference"), (new_drawing, "new_drawing"), (export, "export")):
        if not flag:
            continue
        for rel, qual, reason in PINS[key]:
            add_entry(rel, qual, reason)

    return {
        "entries": entries,
        "notes": notes,
        "unresolved": unres_lines,
    }


# A brief that renames, moves or splits something: its callers change too (H466). "Move" alone is the Move tool.
MOVES = re.compile(
    r"\b(?:renam\w*|split\w*(?! (?:second|view|pane))|extract\w*|carv\w* out|(?:mov(?:e|es|ed|ing)|pull\w*|lift\w*) "
    r"(?:(?!tool\b)[`\w/.()-]+ ){0,4}(?:out of|into|to (?:its own|a new|`?[\w/]+\.(?:gd|py)))|(?:its|their) own "
    r"(?:file|module|script))", re.I)
# Where a brief stops and its worker's response starts (an archived brief carries both).
RESPONSE = re.compile(r"(?m)^(?:#+ Response|Response:|Changed from the brief:|Behaviour choices:|Result:)")
NAMED = re.compile(r"[\w./-]+\.(?:gd|py)\b")
CODE_WORDS = re.compile(r"`[A-Za-z_][\w.]*(?:\(\))?`|\b(?:files?|functions?|class(?:es)?|signals?|modules?|scripts?)\b")
MANY_USERS = 8      # more files than this use a moved file: one line pointing at the used-by list, not each of them


def renamed_files(root: Path, text: str, paths: list[str]) -> list[str]:
    """The code files a brief renames, moves or splits (H466): each sentence of the brief (not its response) with a
    rename or move word gives the .gd and .py files it names (path or file name, as they are now), or, naming none,
    the code files in Touches if it talks about code (a file, function, class, signal or `name`), as "Rename" may
    be Napkin's own Rename op."""
    text = RESPONSE.split(text, 1)[0]
    by_name: dict[str, list[str]] = {}
    for rel in dependency_map.code_files(root):
        by_name.setdefault(Path(rel).name, []).append(rel)
    listed = [p for p in paths if Path(p).suffix in (".gd", ".py") and not dependency_map.is_test_file(p)
              and (root / p).is_file()]
    out: list[str] = []
    for sentence in re.split(r"(?<=[.;:])\s+|\n\s*\n", text):
        if not MOVES.search(sentence):
            continue
        named = []
        for word in NAMED.findall(sentence):
            word = word.strip("./")
            named.extend([word] if (root / word).is_file() else by_name.get(Path(word).name, []))
        for rel in named or (listed if CODE_WORDS.search(sentence) else []):
            if rel not in out and not dependency_map.is_test_file(rel):
                out.append(rel)
    return out


def _tests_by_name(root: Path, target_file: str) -> list[str]:
    """Tests named after a code file: viewport/tests/quick/<stem>.gd (a tool's without _tool), test_<stem>."""
    p = Path(target_file)
    found = []
    if target_file.startswith("viewport/") and p.suffix == ".gd":
        for stem in {p.stem, p.stem.removesuffix("_tool")}:
            for cand in (f"viewport/tests/quick/{stem}.gd", f"viewport/test_{stem}.gd"):
                if (root / cand).is_file():
                    found.append(cand)
    return found


def _closest_covering(cov_files: list[dict], target_file: str) -> list[str]:
    """The coverage map's tests that run the most of a file's functions (ties all): every worker test runs
    serve.py, so 'covers it at all' named half the suite."""
    counts = {}
    for entry in cov_files:
        n = sum(fn.partition(":")[0] == target_file for fn in entry.get("functions", []))
        if n and entry.get("file") != target_file:
            counts[entry["file"]] = n
    top = max(counts.values(), default=0)
    return sorted(f for f, n in counts.items() if n == top)


def _tests_referencing(root: Path, target_file: str) -> list[str]:
    """Test files that load a code file by path (res://...) or import it by module name."""
    p = Path(target_file)
    if p.suffix == ".gd" and target_file.startswith("viewport/"):
        word = re.compile(re.escape("res://" + target_file.removeprefix("viewport/")) + r"\b")
    elif p.suffix == ".py":
        word = re.compile(rf"^\s*(?:import|from)\s+(?:[\w.]+\.)?{re.escape(p.stem)}\b", re.M)
    else:
        return []
    out = []
    for rel in dependency_map.repo_code_and_test_files(root):
        if rel != target_file and dependency_map.is_test_file(rel) and rel.endswith((".gd", ".py")):
            if word.search((root / rel).read_text(encoding="utf-8", errors="replace")):
                out.append(rel)
    return out


def suggest_touches(root: Path, paths: list[str], text: str = "") -> dict[str, str]:
    """{path: reason} worth adding to a brief (its text) that lists these paths (H466): for each code file, the tests
    that cover it (test_<stem>, a quick test named after it, the coverage map's closest); for each file the brief
    renames or moves (renamed_files), the files that use it (dependency_map's used-by) and the tests that load it.
    Paths already listed are left out. A moved file with more than MANY_USERS users isn't listed out: the result's
    "many" key (when there is one) holds a line for each, pointing at function-level callers instead."""
    code = [p for p in paths if Path(p).suffix in (".gd", ".py") and not dependency_map.is_test_file(p)
            and (root / p).is_file()]
    moved = renamed_files(root, text, paths) if text else []
    if not code and not moved:
        return {}
    cov_files = _load_coverage(root)
    used_by = dependency_map.build_dependency_graph(root)[2] if moved else {}
    out: dict[str, str] = {}

    def add(rel: str, reason: str) -> None:
        if rel not in paths and rel not in GENERATED_MAPS:
            out.setdefault(rel, reason)

    for target in code:
        direct = [t for t in _covering_tests(root, [], target, None)]
        for test in direct + _tests_by_name(root, target) + _closest_covering(cov_files, target):
            add(test, f"test covering {target}")
    many = []
    for target in moved:
        users = sorted(used_by.get(target, ())) + _tests_referencing(root, target)
        if len([u for u in users if u not in paths]) > MANY_USERS:
            many.append(f"{target} ({len(users)} files use it: dependency_map.py callers {target}:<name>)")
            continue
        for user in users:
            add(user, f"{'loads' if dependency_map.is_test_file(user) else 'uses'} {target}, which the brief renames or moves")
    result = dict(sorted(out.items()))
    if many:
        result["many"] = many
    return result


def format_touches(result: dict) -> str:
    """Format build_touches output as a ready Touches line, reasons, and unresolved calls."""
    lines: list[str] = []
    for note in result["notes"]:
        lines.append(note)

    entries = result["entries"]
    ordered = sorted(entries)
    parts: list[str] = []
    for path in ordered:
        item = entries[path]
        if item["whole"] or not item["funcs"]:
            parts.append(path)
        else:
            fn_list = ", ".join(f"`{fn}`" for fn in sorted(item["funcs"]))
            parts.append(f"{path} ({fn_list})")

    lines.append("Touches: " + ", ".join(parts))
    for path in ordered:
        reasons = "; ".join(entries[path]["reasons"])
        lines.append(f"  {path}: {reasons}")

    unres = result["unresolved"]
    if unres:
        unres_parts = []
        for rel, fn_map in sorted(unres.items()):
            fn_strs = [f"`{fn}`:" + ",".join(str(n) for n in sorted(set(nums))) for fn, nums in sorted(fn_map.items())]
            unres_parts.append(f"{rel} ({', '.join(fn_strs)})")
        lines.append("Unresolved (check by hand): " + ", ".join(unres_parts))

    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="BUILD_THE_TOUCHES.py",
        description="Build a brief's Touches line from dependency_map, test_scope, test_coverage.json, and pin lists.",
    )
    parser.add_argument("specs", nargs="*", metavar="<file>[:<function>]", help="Files or file:function specs to include")
    parser.add_argument("--contract", action="store_true", help="Include the op contract collector and creations fixture")
    parser.add_argument("--new-op", action="store_true", help="Include places that pin a new op")
    parser.add_argument("--new-tool", action="store_true", help="Include places that pin a new tool")
    parser.add_argument("--protocol", action="store_true", help="Include PROTOCOL_VERSION sites and worker/test_link_composite.py")
    parser.add_argument("--preference", action="store_true", help="Include worker/serve.py, viewport/preferences.gd, and viewport/live_preferences.gd")
    parser.add_argument("--new-drawing", action="store_true", help="Include places that pin a new drawing kind (sketch copy, snapping, ids)")
    parser.add_argument("--export", action="store_true", help="Include worker/serve.py and worker/export.py for an export command")
    args = parser.parse_args(argv)

    if not args.specs and not (args.contract or args.new_op or args.new_tool or args.protocol or args.preference or args.new_drawing or args.export):
        parser.print_usage(sys.stderr)
        return 2

    root = Path.cwd()
    try:
        result = build_touches(
            root,
            args.specs,
            contract=args.contract,
            new_op=args.new_op,
            new_tool=args.new_tool,
            protocol=args.protocol,
            preference=args.preference,
            new_drawing=args.new_drawing,
            export=args.export,
        )
    except (ValueError, FileNotFoundError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    print(format_touches(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
