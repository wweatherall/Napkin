"""Compare viewport suite results with the reference runs or another run directory.
Each suite's final boards must match (volume within 0.1 mm³, world box within 0.001 mm, hole list) and so must
every op's status. With --fused, compare fused geometry (summed volume, union world_bbox, cuts) per component
instead of per-board IDs, for split/fuse suites. Exit 1 if any differ."""
import argparse, json, os, re, sys
from pathlib import Path

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "reference")


def identity(value):
    return re.sub(r"^([a-z]+[0-9]+)_[0-9a-f]{32}$", r"\1", value)


def _cuts(body):
    return sorted((identity(c["op"]), tuple(round(v, 3) for v in c["lo"])) for c in body.get("cuts", []))


def _fuse_by_component(bodies):
    groups = {}
    for body in bodies:
        comp = identity(body["component"]) if body.get("component") else "(unassigned)"
        entry = groups.setdefault(comp, {"volume_mm3": 0.0, "world_bbox": None, "cuts": []})
        entry["volume_mm3"] += body["volume_mm3"]
        bbox = body["world_bbox"]
        if entry["world_bbox"] is None:
            entry["world_bbox"] = list(bbox)
        else:
            cur = entry["world_bbox"]
            entry["world_bbox"] = [
                min(cur[0], bbox[0]), min(cur[1], bbox[1]), min(cur[2], bbox[2]),
                max(cur[3], bbox[3]), max(cur[4], bbox[4]), max(cur[5], bbox[5]),
            ]
        entry["cuts"].extend(_cuts(body))
    for entry in groups.values():
        entry["cuts"].sort()
    return groups


def _items_differ(a, b, *, fused=False):
    get_cuts = (lambda x: x["cuts"]) if fused else _cuts
    return [
        k for k in sorted(set(a) | set(b))
        if k not in a or k not in b
        or abs(a[k]["volume_mm3"] - b[k]["volume_mm3"]) > 0.1
        or any(abs(x - y) > 1e-3 for x, y in zip(a[k]["world_bbox"], b[k]["world_bbox"]))
        or get_cuts(a[k]) != get_cuts(b[k])
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fused", action="store_true",
                        help="compare fused geometry (volume, union world_bbox, cuts) per component")
    parser.add_argument("--against", type=Path, metavar="RUNS_DIR",
                        help="use another runs directory as the baseline instead of tests/reference")
    parser.add_argument("runs", help="directory containing suite runs")
    parser.add_argument("suites", nargs="*", help="suite names (default: all reference suites or suites in either run)")
    args = parser.parse_args(argv)
    suites = args.suites
    if args.against is not None:
        roots = (args.against, Path(args.runs))
        for root in roots:
            if not root.is_dir():
                parser.error(f"runs directory does not exist: {root}")
        suites = suites or sorted({
            path.name for root in roots for path in root.iterdir() if (path / "out").is_dir()
        })
        if not suites:
            parser.error("neither runs directory contains a suite output")
    else:
        suites = suites or sorted(os.listdir(REF))
    bad_any = False
    for suite in suites:
        pa = os.path.join(args.against, suite, "out") if args.against is not None else os.path.join(REF, suite)
        pb = os.path.join(args.runs, suite, "out")
        try:
            ba = json.load(open(os.path.join(pa, "bodies.json")))
            bb = json.load(open(os.path.join(pb, "bodies.json")))
            sa = [(identity(o["id"]), o["status"]) for o in json.load(open(os.path.join(pa, "status.json")))["ops"]]
            sb = [(identity(o["id"]), o["status"]) for o in json.load(open(os.path.join(pb, "status.json")))["ops"]]
        except OSError as e:
            print(f"{suite:11s} MISSING {e}"); bad_any = True; continue
        if args.fused:
            a, b = _fuse_by_component(ba), _fuse_by_component(bb)
            bad = _items_differ(a, b, fused=True)
            label = "components"
        else:
            a = {identity(x["id"]): x for x in ba}
            b = {identity(x["id"]): x for x in bb}
            bad = _items_differ(a, b, fused=False)
            label = "boards"
        same = not bad and sa == sb
        bad_any |= not same
        print(f"{suite:11s} {'same' if same else 'DIFFERENT'} | {len(bb)} boards, {len(sb)} ops"
              + ("" if same else f" | {label} differing: {bad} | op statuses same: {sa == sb}"))
    return 1 if bad_any else 0


if __name__ == "__main__":
    sys.exit(main())
