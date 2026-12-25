"""compare.py before.json after.json: every line that differs, once, with the modes it differs in."""
import json, sys
def flat(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, path + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from flat(v, path + (str(i),))
    else: yield path, x
a, b = ({m: dict(flat(v)) for m, v in json.load(open(p)).items()} for p in sys.argv[1:3])
seen = {}
for mode in a:
    for path in sorted(set(a[mode]) | set(b[mode])):
        was, now = a[mode].get(path), b[mode].get(path)
        if was != now:
            where = path[1] if path[0] in ("nothing selected", "one board", "two boards", "a group", "all hidden") else " ".join(path[:2])
            seen.setdefault((where, was, now), set()).add(mode)
for (where, was, now), modes in seen.items(): print(f"[{', '.join(sorted(modes))}] {where}\n   was {was}\n   now {now}")
print(sum(len(v) for v in a.values()), "lines compared;", len(seen), "different")
