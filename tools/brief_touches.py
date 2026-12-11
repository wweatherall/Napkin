#!/usr/bin/env python3
"""Build a brief's Touches line from dependency_map, test_scope, test_coverage.json, and pin lists."""
import argparse
import json
from pathlib import Path
import sys

import dependency_map
import test_scope

COVERAGE_PATH = "tests/test_coverage.json"
GENERATED_MAPS = {"docs/dependency-map.md", "docs/protocol.md", "BOARD.md"}

PINS = {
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
    new_op: bool = False,
    new_tool: bool = False,
    protocol: bool = False,
    preference: bool = False,
    new_drawing: bool = False,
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

        if target_file == "worker/op_contracts.py":
            add_entry("tests/op_creations.json", None, "op contract creations")
        elif target_file == "tools/test_scope.py" and func_name in (
            None, "needs_deep_scenario", "is_tools_file", "changed_files"
        ):
            add_entry("tools/gate.sh", "resolve_gate_plan", "calls test_scope for gate plan")
        elif target_file.startswith("viewport/tools/") and target_file.endswith("_tool.gd"):
            tool_key = Path(target_file).stem.removesuffix("_tool")
            model_files = root / "viewport/model_files.gd"
            if model_files.is_file() and f'm.tools["{tool_key}"]' in model_files.read_text(encoding="utf-8"):
                add_entry("viewport/model_files.gd", None, "clears per-model tool state on model switch")

    for flag, key in ((new_op, "new_op"), (new_tool, "new_tool"), (protocol, "protocol"), (preference, "preference"), (new_drawing, "new_drawing")):
        if not flag:
            continue
        for rel, qual, reason in PINS[key]:
            add_entry(rel, qual, reason)

    return {
        "entries": entries,
        "notes": notes,
        "unresolved": unres_lines,
    }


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
    parser.add_argument("--new-op", action="store_true", help="Include places that pin a new op")
    parser.add_argument("--new-tool", action="store_true", help="Include places that pin a new tool")
    parser.add_argument("--protocol", action="store_true", help="Include PROTOCOL_VERSION sites and worker/test_link_composite.py")
    parser.add_argument("--preference", action="store_true", help="Include worker/serve.py, viewport/preferences.gd, and viewport/live_preferences.gd")
    parser.add_argument("--new-drawing", action="store_true", help="Include places that pin a new drawing kind (sketch copy, snapping, ids)")
    args = parser.parse_args(argv)

    if not args.specs and not (args.new_op or args.new_tool or args.protocol or args.preference or args.new_drawing):
        parser.print_usage(sys.stderr)
        return 2

    root = Path.cwd()
    try:
        result = build_touches(
            root,
            args.specs,
            new_op=args.new_op,
            new_tool=args.new_tool,
            protocol=args.protocol,
            preference=args.preference,
            new_drawing=args.new_drawing,
        )
    except (ValueError, FileNotFoundError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    print(format_touches(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
