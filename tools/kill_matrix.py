#!/usr/bin/env python3
"""Analyze the worker mutation matrix and draft a hierarchy of test files."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
MATRIX = Path("tests/kill_matrix.json")
TREE = Path("tests/dense_tree_draft.json")
BRANCH_WIDTH = 5


@dataclass(frozen=True)
class TestFile:
    file: str
    seconds: float
    kills: frozenset[str]


def test_files(matrix):
    kills = [set() for _ in matrix["tests"]]
    for mutant in matrix["mutants"]:
        for index in mutant["killed"]:
            kills[index].add(mutant["id"])
    return sorted(
        (TestFile(test["file"], test["seconds"], frozenset(found))
         for test, found in zip(matrix["tests"], kills)),
        key=lambda test: test.file,
    )


def subsumptions(tests):
    return [(a.file, b.file) for a in tests for b in tests
            if a != b and b.kills and b.kills <= a.kills]


def front_line(tests):
    """Greedy weighted set cover, preferring more new kills on a cost tie."""
    remaining = set().union(*(test.kills for test in tests))
    chosen = []
    while remaining:
        gains = [(test, len(test.kills & remaining)) for test in tests]
        test, _ = min(((test, gain) for test, gain in gains if gain),
                      key=lambda pair: (pair[0].seconds / pair[1], -pair[1], pair[0].file))
        chosen.append(test)
        remaining.difference_update(test.kills)
    return chosen


def print_report(matrix, tests):
    scores = defaultdict(Counter)
    gaps = defaultdict(list)
    for mutant in matrix["mutants"]:
        file, site = mutant["id"].split(":", 1)
        status = mutant["status"]
        scores[file][status] += 1
        if status != "killed":
            gaps[(file, mutant["function"], status)].append(site)

    total = sum(scores.values(), Counter())
    covered = total["killed"] + total["survived"]
    timeouts = sum(len(mutant["timeouts"]) for mutant in matrix["mutants"])
    timeout_only = sum(bool(mutant["timeouts"]) and set(mutant["timeouts"]) == set(mutant["killed"])
                       for mutant in matrix["mutants"])
    print(f'Mutation score: {total["killed"]}/{covered} covered mutants killed. '
          f'{total["survived"]} survived and {total["no coverage"]} were uncovered.')
    print(f"Test timeouts: {timeouts}. Mutants killed only by timeouts: {timeout_only}.")
    print("\nWorker file                             Killed / covered    Score   Uncovered")
    for file, counts in sorted(scores.items()):
        killed = counts["killed"]
        covered = killed + counts["survived"]
        score = f"{killed / covered:.1%}" if covered else "n/a"
        print(f'{file:38} {killed:6}/{covered:<10} {score:>7} {counts["no coverage"]:11}')

    print("\nSurviving and uncovered mutants by function (line:column:operator)")
    for (file, function, status), sites in sorted(gaps.items()):
        print(f"  {file} {function} [{status}, {len(sites)}]: {', '.join(sites)}")
    if not gaps:
        print("  (none)")

    kill_counts = Counter(mutant for test in tests for mutant in test.kills)
    unique = {test.file: sum(kill_counts[mutant] == 1 for mutant in test.kills) for test in tests}
    print("\nTest file                                  Kills   Unique    Seconds")
    for test in tests:
        print(f"{test.file:42} {len(test.kills):5} {unique[test.file]:8} {test.seconds:10.3f}")

    pairs = subsumptions(tests)
    print(f"\nSubsumption ({len(pairs)} pairs; covering test -> covered test)")
    for a, b in pairs:
        print(f"  {a} -> {b}")
    if not pairs:
        print("  (none)")
    exercised = {matrix["tests"][index]["file"]
                 for mutant in matrix["mutants"]
                 for index in mutant["killed"] + mutant["survived"]}
    for title, candidates in (
        ("Tests with no observed kills", [test.file for test in tests if not test.kills]),
        ("Tests with no unique kills (includes zero-kill files)",
         [test.file for test in tests if not unique[test.file]]),
    ):
        print(f"\n{title} ({len(candidates)})")
        for file in candidates:
            note = "" if file in exercised else " (no mutant runs)"
            print(f"  {file}{note}")
        if not candidates:
            print("  (none)")

    chosen = front_line(tests)
    seconds = math.fsum(test.seconds for test in chosen)
    total_seconds = math.fsum(test.seconds for test in tests)
    share = f" ({seconds / total_seconds:.1%})" if total_seconds else ""
    print(f"\nGreedy front line: {len(chosen)}/{len(tests)} files, "
          f"{seconds:.3f}/{total_seconds:.3f} summed seconds{share}, {len(kill_counts)} mutants.")
    remaining = set(kill_counts)
    for test in chosen:
        print(f"  {test.file} +{len(test.kills & remaining)} kills {test.seconds:.3f} s")
        remaining.difference_update(test.kills)
    selected_files = {test.file for test in chosen}
    selected = {index for index, test in enumerate(matrix["tests"]) if test["file"] in selected_files}
    timeout_dependent = sum(bool(selected.intersection(mutant["killed"]))
                            and not selected.intersection(set(mutant["killed"]) - set(mutant["timeouts"]))
                            for mutant in matrix["mutants"])
    print(f"Front-line kills that rely on a timeout: {timeout_dependent}.")


@dataclass(frozen=True)
class Node:
    children: tuple["Node", ...] = ()
    test: TestFile | None = None
    label: str = ""

    @cached_property
    def tests(self):
        if self.test is not None:
            return frozenset({self.test})
        return frozenset().union(*(child.tests for child in self.children))

    @cached_property
    def kills(self):
        return frozenset().union(*(test.kills for test in self.tests))

    @cached_property
    def seconds(self):
        return math.fsum(test.seconds for test in sorted(self.tests, key=lambda test: test.file))


def jaccard(a, b):
    union = a | b
    return len(a & b) / len(union) if union else 0


def cluster_layer(nodes, width, stop_at=1):
    """Merge the most similar pair whose combined children fit on this layer."""
    groups = [Node(children=(node,)) for node in nodes]
    while len(groups) > stop_at:
        pairs = ((jaccard(a.kills, b.kills), -size, i, j)
                 for (i, a), (j, b) in combinations(enumerate(groups), 2)
                 if (size := len(a.children) + len(b.children)) <= width)
        best = max(pairs, key=lambda pair: (pair[0], pair[1], -pair[2], -pair[3]), default=None)
        if best is None:
            break
        _, _, i, j = best
        groups[i] = Node(children=groups[i].children + groups[j].children)
        del groups[j]
    return groups


def link_shared_tests(groups):
    """Give a test a second parent when it fits both groups on different kills.

    Compare against primary members only so adding a link cannot create another.
    """
    candidates = []
    for primary in groups:
        for leaf in primary.children:
            peers = Node(children=tuple(child for child in primary.children if child != leaf))
            own_kills = leaf.kills & peers.kills
            for index, other in enumerate(groups):
                other_kills = leaf.kills & other.kills
                if not (own_kills - other_kills and other_kills - own_kills):
                    continue
                affinity = jaccard(leaf.kills, other.kills)
                if affinity >= jaccard(leaf.kills, peers.kills):
                    candidates.append((affinity, leaf, index))

    linked = set()
    children = [list(group.children) for group in groups]
    for _, leaf, index in sorted(candidates, key=lambda pair: (-pair[0], pair[1].test.file, pair[2])):
        if leaf.test not in linked and len(children[index]) < BRANCH_WIDTH:
            children[index].append(leaf)
            linked.add(leaf.test)
    return [Node(children=tuple(branch)) for branch in children]


def collapse(groups):
    return [group.children[0] if len(group.children) == 1 else group for group in groups]


def upper_layers(nodes, top_width):
    while len(nodes) > top_width:
        nodes = collapse(cluster_layer(nodes, BRANCH_WIDTH, stop_at=top_width))
    return nodes


def draft_tree(tests):
    with_kills = [Node(test=test) for test in tests if test.kills]
    without_kills = [Node(test=test) for test in tests if not test.kills]
    top_width = BRANCH_WIDTH - bool(without_kills)
    if len(with_kills) > top_width:
        groups = cluster_layer(with_kills, BRANCH_WIDTH - 1)
        with_kills = upper_layers(collapse(link_shared_tests(groups)), top_width)
    if without_kills:
        without_kills = [Node(children=tuple(upper_layers(without_kills, BRANCH_WIDTH)),
                              label="No observed kills")]
    return Node(children=tuple(with_kills + without_kills), label="Worker mutation matrix")


def tree_data(node, name="Group"):
    return {
        "name": node.test.file if node.test is not None else node.label or name,
        "kills": sorted(node.kills),
        "seconds": round(node.seconds, 3),
        "children": [tree_data(child, f"Group {index}") for index, child in enumerate(node.children, 1)],
    }


def print_tree(node, depth=0):
    print(f'{"  " * depth}{node["name"]}: {len(node["kills"])} kills, {node["seconds"]:.3f} s')
    for child in node["children"]:
        print_tree(child, depth + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="print scores, gaps and test overlap")
    parser.add_argument("--tree", action="store_true", help=f"write and print {TREE}")
    args = parser.parse_args(argv)
    if not (args.report or args.tree):
        parser.error("specify --report or --tree")
    matrix = json.loads((ROOT / MATRIX).read_text(encoding="utf-8"))
    if matrix.get("version") != 1:
        parser.error(f"unsupported matrix version in {MATRIX}")
    tests = test_files(matrix)
    if args.report:
        print_report(matrix, tests)
    if args.tree:
        data = tree_data(draft_tree(tests))
        draft = {"version": 1, "source": MATRIX.as_posix(), "tree": data}
        (ROOT / TREE).write_text(json.dumps(draft, indent=2) + "\n", encoding="utf-8")
        print_tree(data)


if __name__ == "__main__":
    main()
