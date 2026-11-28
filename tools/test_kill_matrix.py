#!/usr/bin/env python3
"""Check the report and draft tree against hand-calculated mutation matrices."""

from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import math
import sys

from kill_matrix import (
    BRANCH_WIDTH, TestFile, draft_tree, front_line, print_report, print_tree, subsumptions,
    test_files, tree_data,
)


RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, condition):
    RESULTS.append(bool(condition))
    if VERBOSE or not condition:
        print(("PASS " if condition else "FAIL ") + name)


def mutant(line, killed=(), survived=(), status="killed", timeouts=()):
    return {"id": f"worker/sample.py:{line}:0:flip-bool", "function": "sample",
            "killed": list(killed), "survived": list(survived), "status": status, "timeouts": list(timeouts)}


matrix = {
    "tests": [{"file": file, "seconds": seconds} for file, seconds in
              [("c.py", 2), ("d.py", 4), ("a.py", 6), ("e.py", 1), ("b.py", 1)]],
    "mutants": [
        mutant(1, (2, 4)),
        mutant(2, (0, 2, 4), timeouts=(2,)),
        mutant(3, (2, 3)),
        mutant(4, (0,), timeouts=(0,)),
        mutant(5, survived=(0,), status="survived"),
        mutant(6, status="no coverage"),
    ],
}
tests = test_files(matrix)
ids = [row["id"] for row in matrix["mutants"]]
check("kill sets use the matrix's original test indices",
      [(test.file, test.kills) for test in tests] == [
          ("a.py", frozenset(ids[:3])), ("b.py", frozenset(ids[:2])),
          ("c.py", frozenset((ids[1], ids[3]))), ("d.py", frozenset()),
          ("e.py", frozenset((ids[2],))),
      ])
check("subsumption includes strict supersets and excludes empty right-hand sides",
      subsumptions(tests) == [("a.py", "b.py"), ("a.py", "e.py")])
check("equal nonempty sets subsume each other",
      subsumptions([tests[0], TestFile("twin.py", 2, tests[0].kills)]) ==
      [("a.py", "twin.py"), ("twin.py", "a.py")])
check("greedy cover chooses the cheapest new kills and reprices remaining ones",
      [test.file for test in front_line(tests)] == ["b.py", "e.py", "c.py"])
check("an empty kill universe produces an empty front line",
      front_line(tests[3:4]) == [] and front_line([]) == [])
check("greedy ties choose more kills then the first file name",
      [test.file for test in front_line([
          TestFile("z.py", 2, frozenset("ab")), TestFile("y.py", 2, frozenset("ab")),
          TestFile("x.py", 1, frozenset("a")),
      ])] == ["y.py"])

report = StringIO()
with redirect_stdout(report):
    print_report(matrix, tests)
lines = report.getvalue().splitlines()
check("score excludes the uncovered mutant and shows surviving mutants",
      lines[0] == "Mutation score: 4/5 covered mutants killed. 1 survived and 1 were uncovered."
      and "  worker/sample.py sample [survived, 1]: 5:0:flip-bool" in lines
      and "  worker/sample.py sample [no coverage, 1]: 6:0:flip-bool" in lines)
check("timeout-only kills are visible and still count in the sampled result",
      lines[1] == "Test timeouts: 2. Mutants killed only by timeouts: 1.")
rows = {parts[0]: parts[1:] for line in lines if len(parts := line.split()) == 4
        and parts[0].endswith(".py") and parts[1].isdigit()}
check("only c.py has a unique kill and each row includes its timing",
      rows == {"a.py": ["3", "0", "6.000"], "b.py": ["2", "0", "1.000"],
               "c.py": ["2", "1", "2.000"], "d.py": ["0", "0", "4.000"],
               "e.py": ["1", "0", "1.000"]})
check("zero-kill and zero-unique files are listed",
      "Tests with no observed kills (1)\n  d.py (no mutant runs)\n" in report.getvalue()
      and "Tests with no unique kills (includes zero-kill files) (4)\n"
          "  a.py\n  b.py\n  d.py (no mutant runs)\n  e.py\n" in report.getvalue())
check("front-line time is compared with the sum for all tests",
      "Greedy front line: 3/5 files, 4.000/14.000 summed seconds (28.6%), 4 mutants." in lines
      and "Front-line kills that rely on a timeout: 1." in lines)

# Each family shares three kills. The bridge can catch one member of either family's kill set.
fixtures = [TestFile(file + ".py", 1, frozenset(kills))
            for file, kills in [
                ("a", "123"), ("b", "123"), ("c", "123"),
                ("d", "456"), ("e", "456"), ("f", "456"),
                ("g", "14"), ("h", ""),
            ]]
tree = tree_data(draft_tree(fixtures))
branches = tree["children"]
check("Jaccard clusters the two families and links the bridge under both",
      [[child["name"] for child in branch["children"]] for branch in branches] ==
      [["a.py", "b.py", "c.py", "g.py"], ["d.py", "e.py", "f.py", "g.py"], ["h.py"]])
check("the bridge adds kills and time to each branch but is counted once overall",
      [branch["kills"] for branch in branches] == [list("1234"), list("1456"), []]
      and [branch["seconds"] for branch in branches] == [4, 4, 1]
      and tree["kills"] == list("123456") and tree["seconds"] == 8)
check("zero-kill tests retain their measurement in a separate branch",
      branches[2]["name"] == "No observed kills" and branches[2]["seconds"] == 1)
printed = StringIO()
with redirect_stdout(printed):
    print_tree(tree)
check("printed tree shows indentation, kills, seconds and both links",
      printed.getvalue().splitlines()[:2] ==
      ["Worker mutation matrix: 6 kills, 8.000 s", "  Group 1: 4 kills, 4.000 s"]
      and printed.getvalue().count("    g.py: 2 kills, 1.000 s\n") == 2)

# Enough disjoint tests to exercise another clustering layer with zero pair similarity.
large = [TestFile(f"test_{i}.py", 0.1, frozenset({str(i)})) for i in range(70)]
large_tree = tree_data(draft_tree(large))
by_file = {test.file: test for test in large}


def check_node(node):
    children = node["children"]
    if not children:
        return Counter({node["name"]: 1})
    assert len(children) <= BRANCH_WIDTH
    descendants = sum((check_node(child) for child in children), Counter())
    assert node["kills"] == sorted(set().union(*(by_file[name].kills for name in descendants)))
    assert node["seconds"] == round(math.fsum(by_file[name].seconds for name in descendants), 3)
    return descendants


check("multiple layers preserve every test, keep branch width bounded and total their unions",
      check_node(large_tree) == Counter(by_file.keys())
      and large_tree == tree_data(draft_tree(large)))
check("an empty matrix yields a zero-second root",
      tree_data(draft_tree([])) ==
      {"name": "Worker mutation matrix", "kills": [], "seconds": 0.0, "children": []})

failed = RESULTS.count(False)
print(f"KILL MATRIX TESTS: {len(RESULTS) - failed} passed, {failed} failed")
sys.exit(bool(failed))
