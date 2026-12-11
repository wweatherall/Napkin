"""Run the H261 undo sequence on two worker revisions with the same fixture."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = (("old", 0), ("current", 0), ("current", 570), ("current", 600))
# H468: before (main at its claim) and after; "saved" rebuilds from the checkpoint the reopened file carries.
H468_CASES = (("old", 0), ("current", 0), ("current", "saved"))


PASSES = ("hold_rolled_back_dressups", "reseat_through_holes", "sync_draft_visibility", "_refresh_pd_cut_stops")


def prepare(rev, dest):
    paths = ["worker", "materials", "tests/scenario_fixture.json"]
    facts = subprocess.run(["git", "cat-file", "-e", f"{rev}:shared_facts.json"],
                           cwd=ROOT, stderr=subprocess.DEVNULL)
    if facts.returncode == 0:
        paths.append("shared_facts.json")
    archive = subprocess.check_output(["git", "archive", rev, *paths], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-", "-C", dest], input=archive, check=True)
    for path in (dest / "worker").glob("*.py"):
        lines = path.read_text().splitlines(keepends=True)
        for i, line in enumerate(lines):
            # Time the native method itself. The scratch copy keeps original line numbers.
            lines[i] = re.sub(r"\b((?:\w+\.)*\w+)\.recompute\(\)",
                              rf'_probe_recompute(\1, "{path.name}:{i + 1}")', line)
        path.write_text("".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", default="c6bea585")
    parser.add_argument("--current", default="f217921f")
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--h468", action="store_true", help="H468's cases: old empty, current empty and saved")
    parser.add_argument("--freecad", default=os.environ.get("FREECAD",
                        "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"))
    args = parser.parse_args()
    scratch = ROOT / "scratch"
    scratch.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="H465-", dir=scratch))
    print(f"Logs and fixture copies: {work}", flush=True)
    generator = ROOT / "probes/H254-snapshot-probe/probe.py"
    env = dict(os.environ, H465_GENERATOR=str(generator), TMPDIR=str(work))
    workers = {"old": args.old, "current": args.current}
    fixtures = []
    for name, rev in workers.items():
        dest = work / name
        dest.mkdir()
        prepare(rev, dest)
        fixtures.append(json.loads((dest / "tests/scenario_fixture.json").read_text())["ops"])
    assert fixtures[0] == fixtures[1], "the two revisions have different fixture ops"

    def freecad(name, case, snapshot=None):
        dest = work / name
        folder = dest / case
        folder.mkdir()
        settings = dict(env, H465_WORKER=str(dest), H465_CASE=str(folder),
                        H465_SNAPSHOT="" if snapshot is None else str(snapshot))
        with (folder / "freecad.log").open("wb") as log:
            subprocess.run([args.freecad, "-u", str(folder / "user.cfg"), "-s", str(folder / "system.cfg"),
                            str(HERE / "measure.py")], env=settings, stdout=log, stderr=subprocess.STDOUT,
                           check=True)
        if not (folder / "result.json").is_file():
            raise RuntimeError(f"No result. See {folder / 'freecad.log'}")
        return json.loads((folder / "result.json").read_text())

    for name in workers:
        fixture = freecad(name, "build")
        print(name, "fixture:", fixture, flush=True)

    expected = {}
    for index in range(1, args.rounds + 1):
        results = []
        for name, snapshot in (H468_CASES if args.h468 else CASES):
            result = freecad(name, f"run-{index}-from-{snapshot}", snapshot)
            signature = result.pop("geometry")
            assert signature == expected.setdefault(name, signature), (name, snapshot, "board geometry changed")
            results.append(dict(worker=name, rev=workers[name], **result))
        path = work / f"round-{index}.json"
        path.write_text(json.dumps(results, indent=2) + "\n")
        print(path, flush=True)
        for r in results:
            ms = r["ms"]
            print(f"{r['worker']:7} {str(r['case']):5} from {r['base']:3} replay {r['replayed']:3}: "
                  f"{ms['sync']:8.1f} sync + {ms['export']:6.1f} export (ms), "
                  f"{ms.get('recompute', 0):7.1f} native recompute, "
                  + ", ".join(f"{k} {ms.get(k, 0):.0f}" for k in PASSES) + ", "
                  f"load {r['load'][0]:.1f}–{r['load'][1]:.1f}", flush=True)


if __name__ == "__main__":
    main()
