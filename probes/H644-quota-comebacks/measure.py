"""H644: when each coder's quota really came back, against the reset time its provider listed.

Reads the usage monitors' history (codex-usage, claude-usage, agy-usage-monitor: 30 s / poll / 15 s, 7 days kept)
and Codex's session rollouts (~/.codex/sessions, every rate_limits line, back to the first session). A comeback is a
reading that jumps up by >= JUMP from the one before. Each is sorted into:
  on time      - at or after the listed reset (seen within GAP of the low reading: the time is exact)
  after (gap)  - after the listed reset, but no reading in between (rollouts only appear when Codex runs)
  early, new   - before the listed reset, and the provider now lists a later reset: a new window began
  glitch       - before the listed reset with the same reset listed: one odd reading (it falls back)
Run: python3 measure.py [--json out.json]
"""
import datetime as dt
import glob
import json
import os
import sys

JUMP, GAP, SLACK = 0.15, 600, 120
WHEN = lambda t: dt.datetime.fromtimestamp(t).strftime("%a %d %b %H:%M") if t else "-"


def _monitor(path, keep):
    rows = []
    try:
        for line in open(path):
            r = json.loads(line)
            b = {k: float(v) for k, v in r["buckets"].items() if k in keep}
            rows.append((r["ts"] / 1000, b, {k: v / 1000 for k, v in (r.get("resets") or {}).items()}))
    except OSError:
        pass
    return rows


def codex_rows():
    rows = _monitor(os.environ.get("CODEX_USAGE_DIR", "/Users/Will/Sites/codex-usage") + "/history.jsonl",
                    ("codex-5h", "codex-weekly"))
    base = os.environ.get("CODEX_SESSIONS_DIR", os.path.expanduser("~/.codex/sessions"))
    for f in glob.glob(os.path.join(base, "*", "*", "*", "rollout-*.jsonl")):
        for line in open(f, errors="replace"):
            if '"rate_limits"' not in line:
                continue
            try:
                r = json.loads(line)
                lim = r["payload"]["rate_limits"] or {}
                t = dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            b, rs = {}, {}
            for slot, key in (("primary", "codex-5h"), ("secondary", "codex-weekly")):
                w = lim.get(slot) or {}
                if isinstance(w.get("used_percent"), (int, float)):
                    b[key] = 1 - w["used_percent"] / 100
                    if w.get("resets_at"):
                        rs[key] = float(w["resets_at"])
            if b:
                rows.append((t, b, rs))
    return sorted(rows, key=lambda r: r[0])


def claude_rows():
    return sorted(_monitor(os.environ.get("CLAUDE_QUOTA_DIR", "/Users/Will/Sites/claude-usage") + "/history.jsonl",
                           ("claude-5h", "claude-7d")), key=lambda r: r[0])


def gemini_rows():
    return sorted(_monitor(os.environ.get("AGY_USAGE_DIR", "/Users/Will/Sites/agy-usage-monitor") + "/history.jsonl",
                           ("gemini-5h", "gemini-weekly")), key=lambda r: r[0])


def comebacks(rows, bucket):
    out, prev = [], None
    for t, b, rs in rows:
        if bucket not in b:
            continue
        v, listed = b[bucket], rs.get(bucket)
        if prev and v - prev[1] >= JUMP:
            low_t, low_v, was = prev
            c = dict(bucket=bucket, low_t=low_t, low_v=low_v, up_t=t, up_v=v, listed=was, now_listed=listed)
            if not was:
                c["kind"] = "no listed time"
            elif t >= was - SLACK:
                c["kind"] = "on time" if t - low_t <= GAP else "after (gap)"
            elif listed and listed > was + 60:
                c["kind"] = "early, new window"
            else:
                c["kind"] = "glitch"
            c["early_min"] = round((was - t) / 60) if was else None
            out.append(c)
        prev = (t, v, listed)
    return out


def main(argv):
    found = {}
    for agent, rows, buckets in (("codex", codex_rows(), ("codex-5h", "codex-weekly")),
                                 ("claude", claude_rows(), ("claude-5h", "claude-7d")),
                                 ("gemini", gemini_rows(), ("gemini-5h", "gemini-weekly"))):
        span = f"{WHEN(rows[0][0])} .. {WHEN(rows[-1][0])}" if rows else "no history"
        print(f"== {agent}: {len(rows)} readings, {span}")
        for bucket in buckets:
            cs = comebacks(rows, bucket)
            found[bucket] = cs
            kinds = {}
            for c in cs:
                kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
            print(f"  {bucket}: {len(cs)} comebacks {kinds}")
            for c in cs:
                if c["kind"] in ("on time",) and c["up_t"] - c["listed"] < 120:
                    continue
                if c["kind"] == "glitch":
                    continue
                print(f"    {c['kind']:17} {c['low_v']:.2f} at {WHEN(c['low_t'])} -> {c['up_v']:.2f} at "
                      f"{WHEN(c['up_t'])}; listed {WHEN(c['listed'])} ({c['early_min']:+} min); "
                      f"now lists {WHEN(c['now_listed'])}")
    if "--json" in argv:
        json.dump(found, open(argv[argv.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
