#!/bin/bash
# A test fails: was it failing before your job, or did your job do it? Runs it on the commit your branch started from
# (in a throwaway worktree) and on your checkout as it is now, side by side so both meet the same load, and says
# which for every failing check (H866).
#   tools/ALREADY_THERE_OR_YOURS.sh <section | check | test file> [--alone] [--times N] [--base <commit>]
#     a quick section, one of its functions or a failed check's [name]: runs the whole lane it is in, in order;
#       --alone runs only the section (or the function)
#     a file (worker/test_x.py, worker/scenario/20_push.py, tools/test_x.py): runs that file
#     --times N   N rounds, for a check that fails only sometimes (default 1)
#     --base      compare with this commit instead of where the branch left main
# Exit status: 0 = nothing of yours fails, 1 = yours, 2 = couldn't compare. Logs stay in scratch/.
usage() { sed -n '2,/^# Exit status/p' "$0" | sed 's/^# \{0,1\}//'; }
cd "$(dirname "$0")/.." || exit 2
WANT="" ALONE=0 TIMES=1 BASE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --alone) ALONE=1 ;;
    --times) shift; TIMES=${1:-} ;;
    --base) shift; BASE=${1:-} ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "unknown option $1"; usage; exit 2 ;;
    *) WANT=$1 ;;
  esac
  shift
done
[ -n "$WANT" ] && [ "$TIMES" -ge 1 ] 2>/dev/null || { usage; exit 2; }
if [ -f "$WANT" ] && [[ "$WANT" != viewport/tests/quick/* ]]; then
  FILE=$WANT; CMD=(tools/RUN_ONE_TEST.sh "$FILE")
else
  WANT=$(basename "$WANT" .gd)
  if [ "$ALONE" -eq 1 ]; then
    NAME=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/quick_section.py "$WANT") || exit 2
    CMD=(tools/quicktest.sh "--section=$NAME")
  else
    NAME=$(PYTHONDONTWRITEBYTECODE=1 python3 tools/quick_section.py --lane "$WANT") || exit 2
    CMD=(tools/quicktest.sh "--lane-of=$NAME")
  fi
  FILE=viewport/tests/quick/${NAME%%:*}.gd
fi
BASE=$(git rev-parse --verify -q "${BASE:-$(git merge-base HEAD main)}^{commit}") || { echo "no such base commit"; exit 2; }
if ! git cat-file -e "$BASE:$FILE" 2>/dev/null; then
  echo "yours: $FILE isn't on $(git rev-parse --short "$BASE"), where your branch started"; exit 1
fi
mkdir -p scratch
OUT=$(mktemp -d "$PWD/scratch/already-there.XXXXXX") || exit 2
trap 'git worktree remove --force "$OUT/base" 2>/dev/null' EXIT
trap 'exit 130' INT TERM HUP
git worktree add -q --detach "$OUT/base" "$BASE" || exit 2
mkdir -p "$OUT/base/scratch"
echo "base $(git rev-parse --short "$BASE") and your checkout $(git rev-parse --short HEAD)$([ -z "$(git status --porcelain)" ] || echo " with uncommitted changes"): ${CMD[*]}, $TIMES time(s)"
for ((n = 1; n <= TIMES; n++)); do
  (cd "$OUT/base" && TMPDIR="$OUT/base/scratch" "${CMD[@]}" > "$OUT/base-$n.log" 2>&1; echo $? > "$OUT/base-$n.rc") &
  ("${CMD[@]}" > "$OUT/yours-$n.log" 2>&1; echo $? > "$OUT/yours-$n.rc") &
  wait
done
python3 - "$OUT" "$TIMES" <<'PY'
import collections, pathlib, re, sys

out, times = pathlib.Path(sys.argv[1]), int(sys.argv[2])
fails = {"base": collections.Counter(), "yours": collections.Counter()}
for side in fails:
    for n in range(1, times + 1):
        text = (out / f"{side}-{n}.log").read_text(errors="replace")
        names = {re.split(r"  |[<{]", m)[0].strip()[:160]
                 for m in re.findall(r"^(?:QUICK FAIL|\[[\w-]+\] FAIL) (.*)", text, re.M)}
        if not names and (out / f"{side}-{n}.rc").read_text().strip() != "0":
            last = [line for line in text.splitlines() if line.strip() and line not in ("PASSED", "FAILED")]
            names = {f"the run itself ({last[-1][:160] if last else 'no output'})"}
        fails[side].update(names)
mine = 0
for name in sorted(fails["base"] | fails["yours"]):
    b, y = fails["base"][name], fails["yours"][name]
    word = "already there" if b and y else "yours" if y else "only on the base"
    mine += word == "yours"
    print(f"{word}: {name}  (failed {b} of {times} on the base, {y} of {times} on yours)")
if not fails["base"] and not fails["yours"]:
    print("neither fails now: it may come and go, or need the load it failed under; try --times 5" if times == 1 else f"neither failed in {times} rounds")
elif mine and times == 1:
    print("one round each: if it might come and go, --times 5 before you believe it")
print(f"logs: {out}")
sys.exit(1 if mine else 0)
PY
