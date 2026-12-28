"""Early coverage check for the worker's actions and questions, without starting FreeCAD."""
import ast
from pathlib import Path
import re
import sys

import protocol_map


def keys(path, declaration):
    """Read the top-level keys of a GDScript dictionary, ignoring nested sample fields."""
    source = path.read_text()
    if declaration not in source:
        return set()
    start = source.index(declaration)
    if declaration.startswith("func "):
        start = source.index("\n\treturn {", start)
    start = source.index("{", start)
    depth = 0
    names = set()
    for token in re.finditer(r'"(?:\\.|[^"\\])*"|#[^\n]*|[{}]', source[start:]):
        value = token.group()
        if value == "{":
            depth += 1
        elif value == "}":
            depth -= 1
            if not depth:
                return names
        elif depth == 1 and value.startswith('"') and source[start + token.end():].lstrip().startswith(":"):
            names.add(value[1:-1])
    raise ValueError(f"{path}: unfinished {declaration}")


def recipes(path):
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "RECIPES" for t in node.targets):
            return {entry.elts[0].value for entry in node.value.elts}
    return set()


def missing(root):
    contracts = protocol_map._load_op_contracts(root)
    problems = protocol_map._check_op_contracts(root, (root / protocol_map.PROTOCOL_DOC).read_text(), contracts)
    checks = [
        ("viewport/model_history_panel.gd", "const ACTIONS", "history label"),
        ("viewport/document.gd", "const OP_PREFIXES", "action ID prefix"),
        ("viewport/tests/quick/after_refusal.gd", "func _samples(", "sample"),
        ("worker/test_actions_on_awkward_models.py", "RECIPES", "recipe"),
    ]
    for path, declaration, label in checks:
        try:
            found = recipes(root / path) if label == "recipe" else keys(root / path, declaration)
        except (OSError, ValueError, SyntaxError) as error:
            problems.append(f"{path}: could not read {declaration}: {error}")
            continue
        if label == "history label" and "solid" in contracts:
            # The history panel chooses the verb by kind for this one action.
            kinds = contracts["solid"]["fields"]["kind"]["choices"]
            if all("solid_" + kind in found for kind in kinds):
                found.add("solid")
        for name in sorted(contracts.keys() - found):
            problems.append(f"{name}: missing {label} in {path} ({declaration})")
    asks = protocol_map.load_message_spec(root).MESSAGES["requests"]
    questions = {name for name, fields in asks.items() if "request_id" in fields}
    for name in sorted(questions - keys(root / "viewport/requests.gd", "const ABOUT_THE_MODEL")):
        problems.append(f"{name}: missing ask in viewport/requests.gd (ABOUT_THE_MODEL)")
    return problems


if __name__ == "__main__":
    errors = missing(Path("."))
    for problem in errors:
        print("ACTION", problem)
    sys.exit(bool(errors))
